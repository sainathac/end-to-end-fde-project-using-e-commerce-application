"""RAGAS evaluation of the product RAG.

Run:  python evaluate_ragas.py --micro   (2-row trap check, generates + scores)
      python evaluate_ragas.py           (full run; reuses ragas_rows.json if present)
"""

import argparse
import asyncio
import json
from pathlib import Path

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from llm import stream_llm
from rag import retrieve_sync

HERE = Path(__file__).parent
GT_PATH = HERE / "ground_truth.json"
ROWS_PATH = HERE / "ragas_rows.json"
MICRO_ROWS_PATH = HERE / "ragas_rows.micro.json"


async def generate_answer(question: str, contexts: list[str]) -> str:
    system = (
        "You are the product assistant of the OWASP Juice Shop store. "
        "Answer the customer ONLY from the product details below. "
        "If the details do not contain the answer, say so honestly.\n\n"
        + "\n---\n".join(contexts)
    )
    parts = []
    async for delta in stream_llm(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": question},
        ]
    ):
        parts.append(delta)
    return "".join(parts)


async def build_rows(pairs: list[dict]) -> list[dict]:
    rows = []
    for pair in pairs:
        question = pair["question"]
        contexts = retrieve_sync(question)
        answer = await generate_answer(question, contexts)
        rows.append(
            {
                "question": question,
                "answer": answer,
                "contexts": contexts,
                "reference": pair["reference"],
            }
        )
        print(f"generated: {question!r} ({len(contexts)} contexts, {len(answer)} chars)")
    return rows


class MiniLMEmbeddings:
    """Same ONNX MiniLM the retriever uses — langchain Embeddings protocol."""

    def __init__(self):
        from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import (
            ONNXMiniLM_L6_V2,
        )

        self._ef = ONNXMiniLM_L6_V2()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._ef(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._ef([text])[0]


def score(rows: list[dict]) -> None:
    from datasets import Dataset
    from langchain_openai import ChatOpenAI
    from ragas import evaluate
    from ragas.embeddings.base import LangchainEmbeddingsWrapper
    from ragas.llms.base import LangchainLLMWrapper
    from ragas.metrics import (
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )

    judge = LangchainLLMWrapper(
        ChatOpenAI(
            model=LLM_MODEL,
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            temperature=0,
            max_tokens=4096,
        ),
        is_finished_parser=lambda result: True,
    )
    embeddings = LangchainEmbeddingsWrapper(embeddings=MiniLMEmbeddings())

    result = evaluate(
        Dataset.from_list(rows),
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=judge,
        embeddings=embeddings,
    )
    print("\n=== RAGAS results ===")
    print(result)
    df = result.to_pandas()
    cols = [c for c in ["faithfulness", "answer_relevancy", "context_precision", "context_recall"] if c in df.columns]
    show = [c for c in ["question", *cols] if c in df.columns]
    print("\nper-question:")
    print(df[show].to_string(index=False))
    print("\nmeans:")
    print(df[cols].mean().to_string())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--micro", action="store_true", help="2-row trap check")
    args = parser.parse_args()

    ground_truth = json.loads(GT_PATH.read_text())
    rows_path = MICRO_ROWS_PATH if args.micro else ROWS_PATH

    if rows_path.exists():
        rows = json.loads(rows_path.read_text())
        print(f"loaded {len(rows)} cached rows from {rows_path.name}")
    else:
        pairs = ground_truth[:2] if args.micro else ground_truth
        rows = asyncio.run(build_rows(pairs))
        rows_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False))
        print(f"cached {len(rows)} rows to {rows_path.name} (before scoring)")

    score(rows)


if __name__ == "__main__":
    main()
