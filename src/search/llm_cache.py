"""Week 6, step 2: a JSONL cache of LLM responses.

One line per stored call, keyed by a hash of what is actually sent to the
model (model, messages, temperature, max_tokens). The file is committed so the
30-question test set can be re-run without any API key: mode "only" raises
CacheMiss instead of calling the model, mode "refresh" re-calls and appends.

The stored messages make a line auditable: a teacher can see the passages,
the graph and the rules prompt that produced an answer. The file only holds
public law texts and answers; the API key never reaches it.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

try:  # imported as src.search.llm_cache (pipeline, tests)
    from src.search import answer_format
    from src.search.graph_rag_compare import MAX_COMPLETION_TOKENS
except ImportError:  # imported as a plain module from src/search
    import answer_format
    from graph_rag_compare import MAX_COMPLETION_TOKENS

DEFAULT_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "llm_cache" / "responses.jsonl"
)

TEMPERATURE = 0.1

MODES = ("use", "refresh", "only")


class CacheMiss(LookupError):
    """Mode "only" and this key was never stored: the offline re-run cannot go on."""

    def __init__(self, key: str, path: Path):
        super().__init__(f"no cached response for key {key} in {path}")
        self.key = key
        self.path = path


def cache_key(model: str, messages: list[dict]) -> str:
    """sha256 of everything that changes the answer (passages, graph, rules, prompt)."""
    payload = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": TEMPERATURE,
            "max_tokens": MAX_COMPLETION_TOKENS,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _first_user_line(messages: list[dict]) -> str:
    """First line of the first non-empty user message, for readability only."""
    for message in messages:
        if message.get("role") != "user":
            continue
        content = (message.get("content") or "").strip()
        if content:
            return content.splitlines()[0][:200]
    return ""


class LLMCache:

    def __init__(self, path=None, mode: str = "use"):
        if mode not in MODES:
            raise ValueError(
                f"unknown cache mode {mode!r}; expected one of {', '.join(MODES)}"
            )
        self.path = Path(path) if path is not None else DEFAULT_PATH
        self.mode = mode
        self.hits = 0
        self.api_calls = 0
        self._entries = self._load()

    def _load(self) -> dict:
        """Read the JSONL once; when a key repeats, the last line wins."""
        entries: dict = {}
        if not self.path.exists():
            return entries

        with self.path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue  # a truncated line must not lose the whole cache
                key = entry.get("key")
                if key:
                    entries[key] = entry

        return entries

    def get(self, messages: list[dict], model: str) -> dict | None:
        return self._entries.get(cache_key(model, messages))

    def call(self, messages: list[dict], model: str, call_fn) -> tuple[str, str, bool]:
        """Return (answer, finish_reason, hit) for this (model, messages) pair.

        "use": a stored answer is returned, a miss calls the model and appends.
        "refresh": the model is always called and the new line wins on reload.
        "only": the model is never called; a miss raises CacheMiss.
        """
        key = cache_key(model, messages)
        entry = self._entries.get(key)

        if self.mode != "refresh" and entry is not None:
            self.hits += 1
            return entry.get("answer", ""), entry.get("finish_reason"), True

        if self.mode == "only":
            raise CacheMiss(key, self.path)

        self.api_calls += 1
        answer, finish_reason = call_fn(messages=messages, model=model)

        stored = {
            "key": key,
            "model": model,
            "prompt_version": answer_format.PROMPT_VERSION,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "finish_reason": finish_reason,
            "answer": answer,
            "prompt_chars": sum(len(m.get("content") or "") for m in messages),
            "question": _first_user_line(messages),
            "messages": messages,
        }
        self._append(stored)
        self._entries[key] = stored
        return answer, finish_reason, False

    def _append(self, entry: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
            handle.flush()

    def stats(self) -> dict:
        return {"mode": self.mode, "hits": self.hits, "api_calls": self.api_calls}
