"""
Jurideazor - Executable Legal RAG Pipeline.

Pipeline:
    Question
      -> E5 search (semantic)
      -> Legal Rules Engine (engine.py)
      -> Groq LLM
      -> Final legal answer

Usage (from the project root):
    python src/search/pipeline.py "Quelles sont les causes de licenciement disciplinaire ?"
    python src/search/pipeline.py "question" --no-llm     # skip the LLM call
    python src/search/pipeline.py                         # interactive mode

IMPORTANT:
    Uses src/search/engine.py ONLY.
    Does NOT use engine_v2.py.
"""

import os
import sys
from pathlib import Path
from typing import Any

# Make "from src.search import ..." work when this file is run directly
# (python src/search/pipeline.py), not only from a notebook.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Accents and Arabic must not crash on a non-UTF-8 console.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

from src.search import search_compare
from src.search import graph_rag_compare
from src.search import engine as rules_engine


class LegalRAGPipeline:

    def __init__(
        self,
        top_k: int = 5,
        model_name: str | None = None,
    ):
        self.top_k = top_k

        self.model_name = (
            model_name or graph_rag_compare.DEFAULT_MODEL
        )

        print("Loading chunks...")
        self.chunks = search_compare.load_chunks()

        print("Loading FAISS index and E5 model...")
        self.index, self.e5_model = (
            search_compare.load_e5_index()
        )

        print("Checking chunk/index alignment...")
        self.faiss_ids = search_compare.load_ids()

        chunk_ids = [
            chunk.get("chunk_id")
            for chunk in self.chunks
        ]

        if chunk_ids != self.faiss_ids:
            raise ValueError(
                "Chunk/index mismatch: chunks.json and "
                "faiss_ids.json are not identically ordered."
            )

        if self.index.ntotal != len(self.chunks):
            raise ValueError(
                "FAISS index size does not match chunks count."
            )

        print("Loading legal data for engine.py...")
        self.legal_data = rules_engine.load_data()

        print("Pipeline initialized successfully.")

    def retrieve(self, question: str) -> list[dict]:

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        # E5 alone (week 5): best article-level Hit@5 and MRR on the test and
        # held-out questions; the hybrid with auto_alpha was the weakest (19/26).
        results = search_compare.search_e5(
            query=question,
            model=self.e5_model,
            index=self.index,
            k=self.top_k,
        )

        retrieved_chunks = []

        for rank, (idx, score) in enumerate(results, start=1):

            if idx < 0 or idx >= len(self.chunks):
                continue

            chunk = dict(self.chunks[idx])

            chunk["retrieval_score"] = float(score)
            chunk["retrieval_rank"] = rank

            retrieved_chunks.append(chunk)

        return retrieved_chunks

    def apply_legal_rules(
        self,
        question: str,
        retrieved_chunks: list[dict],
    ) -> dict[str, Any]:

        result = rules_engine.apply_rules(
            question=question,
            articles=retrieved_chunks,
            article_versions=self.legal_data["article_versions"],
            relations=self.legal_data["relations"],
            rules_config=self.legal_data["rules"],
        )

        return result

    def generate_answer(
        self,
        question: str,
        retrieved_chunks: list[dict],
        rules_result: dict,
    ) -> tuple[str, str | None]:

        if not os.getenv("GROQ_API_KEY"):
            raise EnvironmentError(
                "GROQ_API_KEY is missing. "
                "Configure it in your environment or Colab Secrets."
            )

        # Build the original RAG messages.
        messages = graph_rag_compare.build_rag_messages(
            question,
            retrieved_chunks,
        )

        # Add the legal Rules Engine context.
        rules_context = rules_result.get(
            "enriched_context", ""
        )

        messages[0]["content"] += (
            "\n\nConsignes supplémentaires :\n"
            "Utilise également le contexte enrichi fourni "
            "par le moteur juridique engine.py.\n"
            "Respecte les versions et relations juridiques "
            "indiquées par ce moteur.\n"
            "Si le moteur a effectué un calcul, utilise ce résultat "
            "tel quel et explique-le ; ne refais pas le calcul.\n"
            "Ne réponds jamais à partir d'un article marqué "
            "ABROGÉ ; appuie-toi sur le texte de la loi "
            "abrogeante indiquée par le moteur.\n"
            "Ne présente pas une information absente des "
            "sources comme un fait certain.\n"
            "Si les passages ne permettent pas de répondre, "
            "signale clairement cette limite."
        )

        messages[1]["content"] += (
            "\n\nContexte juridique enrichi "
            "(Rules Engine) :\n"
            + rules_context
        )

        answer, finish_reason = graph_rag_compare.call_llm(
            messages=messages,
            model=self.model_name,
        )

        return answer, finish_reason

    def run(
        self,
        question: str,
        generate: bool = True,
    ) -> dict[str, Any]:

        print("\n" + "=" * 60)
        print("QUESTION:", question)
        print("=" * 60)

        # STEP 1: E5 search
        print("\n[1/4] E5 search...")
        retrieved_chunks = self.retrieve(question)

        print(
            "Retrieved chunks:",
            len(retrieved_chunks),
        )

        if not retrieved_chunks:
            return {
                "question": question,
                "answer": (
                    "Information non disponible dans "
                    "les passages fournis."
                ),
                "finish_reason": None,
                "chunks_found": 0,
                "retrieved_chunks": [],
                "rules_applied": [],
                "articles_processed": [],
                "notes": [],
                "enriched_context": "",
            }

        # STEP 2: Legal Rules Engine
        print("\n[2/4] Applying engine.py...")
        rules_result = self.apply_legal_rules(
            question,
            retrieved_chunks,
        )

        print(
            "Rules applied:",
            rules_result["rules_applied"],
        )

        print(
            "Processed articles:",
            rules_result["articles_processed"],
        )

        # STEP 3: Groq LLM
        answer = None
        finish_reason = None

        if generate:
            print("\n[3/4] Generating answer with Groq...")

            answer, finish_reason = self.generate_answer(
                question,
                retrieved_chunks,
                rules_result,
            )
        else:
            print("\n[3/4] LLM generation skipped.")

        # STEP 4: Final result
        print("\n[4/4] Pipeline completed.")

        return {
            "question": question,
            "answer": answer,
            "finish_reason": finish_reason,
            "chunks_found": len(retrieved_chunks),
            "retrieved_chunks": retrieved_chunks,
            "rules_applied": rules_result["rules_applied"],
            "articles_processed": rules_result[
                "articles_processed"
            ],
            "notes": rules_result["notes"],
            "enriched_context": rules_result[
                "enriched_context"
            ],
        }


def print_result(result: dict[str, Any]) -> None:
    """Print chunks, applied rules and the final answer."""

    print("\n" + "=" * 60)
    print("Chunks:", result["chunks_found"])
    print("Rules:", result["rules_applied"])

    print("\nRetrieved sources:")
    for chunk in result["retrieved_chunks"]:
        print(
            f"  - {chunk.get('source_file', '?')} "
            f"| Art. {chunk.get('article', '?')}"
        )

    print("\n" + "=" * 60)
    print("FINAL LEGAL ANSWER")
    print("=" * 60)
    print(result["answer"] or "(LLM generation skipped)")


def main():

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    generate = "--no-llm" not in sys.argv[1:]

    pipeline = LegalRAGPipeline()

    # One-shot mode: python src/search/pipeline.py "question"
    if args:
        try:
            result = pipeline.run(" ".join(args), generate=generate)
        except Exception as error:
            print("\nPipeline error:", str(error))
            sys.exit(1)

        print_result(result)
        return

    # Interactive mode.
    print("\nJurideazor Legal RAG Pipeline")
    print("Type 'exit' to stop.")

    while True:

        question = input("\nEnter your legal question: ").strip()

        if question.lower() in ("exit", "quit"):
            print("Pipeline stopped.")
            break

        if not question:
            continue

        try:
            result = pipeline.run(question, generate=generate)
            print_result(result)

        except Exception as error:
            print("\nPipeline error:", str(error))


if __name__ == "__main__":
    main()