"""Week 5: one trace per answer, i.e. which documents, relations, rules, tools and steps were used.

The trace is filled step by step by pipeline.py, then saved as JSON and printed for a human.
Each part comes from a teammate's agreed interface:
  documents  <- retrieved chunks + sources.source_ref (Hadil, W1)
  relations  <- graph_rag_compare.build_graph_context_with_trace()["relations_used"] (Malak, W3)
  rules      <- engine.apply_rules()["rules_applied", "versions_conflicts", "rule_refs"] (Rania, W5)
  tools      <- every tool call: name, arguments, result or error
  checker    <- citation_check.check_citations() (Hadil, W2)
"""
import json
import time
from pathlib import Path

PARTS = ("documents", "relations", "rules", "tools", "model", "checker")


class Trace:
    def __init__(self, question: str):
        self.data = {"question": question, "steps": [], "documents": [], "relations": [],
                     "rules": {}, "tools": [], "model": {}, "checker": {}, "format": {}, "question_date": {},
                     "answer": None}
        self._t0 = time.perf_counter()

    def step(self, name: str, status: str = "ok", **info):
        """Record one pipeline step in order (search, graph, rules, tools, llm, checker)."""
        self.data["steps"].append({"step": len(self.data["steps"]) + 1, "name": name, "status": status,
                                   "elapsed_s": round(time.perf_counter() - self._t0, 3), **info})

    def tool(self, name: str, arguments: dict, result=None, error: str | None = None):
        """A tool call is recorded even when it fails: the error is an observation, not a crash."""
        self.data["tools"].append({"name": name, "arguments": arguments, "result": result,
                                   "error": error, "status": "error" if error else "ok"})

    def set(self, part: str, value):
        if part not in self.data:
            raise KeyError(f"unknown trace part: {part}")
        self.data[part] = value

    def missing_parts(self) -> list[str]:
        """Parts that are still empty. A complete trace has none (out-of-scope answers skip retrieval)."""
        return [p for p in PARTS if not self.data[p]]

    def to_dict(self) -> dict:
        return {**self.data, "missing_parts": self.missing_parts()}

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    def to_text(self) -> str:
        d = self.data
        out = [f"QUESTION : {d['question']}", "", "ÉTAPES :"]
        out += [f"  {s['step']}. {s['name']} [{s['status']}]" for s in d["steps"]]
        out += ["", "DOCUMENTS :"]
        out += [f"  - {x.get('citation') or x.get('chunk_id')}" for x in d["documents"]] or ["  (aucun)"]
        out += ["", "RELATIONS DU GRAPHE :"]
        out += [f"  - {r['source_law']} art. {r['source_article']} --{r['relation']}--> "
                f"{r['target_law']} art. {r['target_articles']} (saut {r.get('hop')})"
                for r in d["relations"]] or ["  (aucune)"]
        rules = d["rules"] or {}
        out += ["", f"RÈGLES : {', '.join(rules.get('applied', [])) or '(aucune)'}"]
        for v in rules.get("versions_conflicts", []):
            line = f"  - {v['law']} art. {v['article']} : version {v.get('version')} ({v.get('date')}, {v.get('source')})"
            if v.get("conflict"):
                line += f" — CONFLIT : {v['conflict']} {v.get('values', '')}"
            out.append(line)
        out += ["", "OUTILS :"]
        out += [f"  - {t['name']}({t['arguments']}) -> {t['error'] or t['result']}" for t in d["tools"]] or ["  (aucun)"]
        c = d["checker"] or {}
        out += ["", f"VÉRIFICATION DES CITATIONS : valides {c.get('valid', 0)}, hors contexte {c.get('outside', 0)}, "
                    f"non résolues {c.get('unresolved', 0)}"]
        m = d["model"] or {}
        out += [f"MODÈLE : {m.get('name')} (fin : {m.get('finish_reason')})", "", "RÉPONSE :", d["answer"] or "(aucune)"]
        return "\n".join(out)
