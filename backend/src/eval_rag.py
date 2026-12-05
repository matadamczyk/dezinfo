import argparse
import json
import os
from collections import Counter
from hashlib import sha256
from pathlib import Path

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from .fetch_data import LABELS, article_key, normalized_claim, write_json
from .graph_rag import call_slm, extract_subgraph, get_knowledge_base, load_raw_data, retrieve_context

UNKNOWN = "NIEZWERYFIKOWANE"
CLASSES = (*LABELS, UNKNOWN)
VARIANTS = ("zero_shot", "vector_rag", "hybrid_graphrag")
ROOT = Path(__file__).resolve().parents[2]


def validate_examples(examples: list[dict], wiki: list[dict], facts: list[dict]) -> None:
    indexed_urls = {article_key(row["url"]) for row in facts if row.get("url")}
    indexed_text = [
        normalized_claim(row.get(field, ""))
        for row in (*wiki, *facts)
        for field in ("quote", "summary")
    ]
    seen = set()
    for example in examples:
        text = normalized_claim(example["text"])
        url = example.get("url")
        if not text or text in seen or example["label"] not in CLASSES:
            raise ValueError(f"Niepoprawny lub powielony przykład: {example}")
        if (url and article_key(url) in indexed_urls) or any(
            f" {text} " in f" {document} " for document in indexed_text
        ):
            raise ValueError(f"Przykład ewaluacyjny znajduje się w indeksie: {url or text}")
        seen.add(text)

    ood = [example for example in examples if example.get("out_of_domain")]
    counts = Counter(example["label"] for example in examples)
    if (
        not 50 <= sum(counts[label] for label in LABELS) <= 100
        or not 15 <= len(ood) <= 20
        or counts[UNKNOWN] != len(ood)
        or any(example["label"] != UNKNOWN for example in ood)
        or any(counts[label] == 0 for label in LABELS)
    ):
        raise ValueError("Oczekiwano 50–100 wypowiedzi z trzema etykietami i 15–20 pytań spoza domeny")


def calculate_metrics(examples: list[dict], predictions: list[str]) -> dict:
    expected = [row["label"] for row in examples]
    ood_predictions = [
        predicted for row, predicted in zip(examples, predictions, strict=True)
        if row.get("out_of_domain")
    ]
    return {
        "accuracy": accuracy_score(expected, predictions),
        "macro_f1": f1_score(expected, predictions, labels=CLASSES, average="macro", zero_division=0),
        "confusion_matrix": confusion_matrix(expected, predictions, labels=CLASSES).tolist(),
        "ood_hallucination_rate": sum(predicted != UNKNOWN for predicted in ood_predictions) / len(ood_predictions),
    }


def evaluate(examples: list[dict], model: str) -> dict:
    validate_examples(examples, *load_raw_data())
    graph, collection, embedder, wiki, facts = get_knowledge_base()
    validate_examples(examples, wiki, facts)

    predictions = {variant: [] for variant in VARIANTS}
    for number, row in enumerate(examples, 1):
        text = row["text"]
        docs, metas, distances = retrieve_context(text, collection, embedder)
        edges = extract_subgraph(graph, text, metas, distances)
        contexts = (([], []), (docs, []), (docs, edges))
        for variant, (context, subgraph) in zip(VARIANTS, contexts, strict=True):
            result = call_slm(
                text, context, subgraph, model=model, temperature=0, seed=42, verdict_only=True
            )
            if result is None:
                raise RuntimeError(f"Brak poprawnego werdyktu z modelu {model}: {variant}, przykład {number}")
            predictions[variant].append(result["verdict"])
        print(f"Ewaluacja: {number}/{len(examples)}", flush=True)

    return {
        "model": model,
        "temperature": 0,
        "seed": 42,
        "examples": len(examples),
        "labels": CLASSES,
        "dataset_sha256": sha256(json.dumps(examples, sort_keys=True).encode()).hexdigest(),
        "index_version": graph.graph["index_version"],
        "variants": {
            variant: calculate_metrics(examples, predicted)
            for variant, predicted in predictions.items()
        },
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description="Porównaj trzy warianty fact-checkingu na wspólnym zbiorze.")
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/rag_evaluation.json")
    parser.add_argument("--output", type=Path, default=ROOT / "backend/models/rag_metrics.json")
    parser.add_argument("--model", default=os.getenv("LLM_MODEL") or "qwen/qwen3.8-27b")
    args = parser.parse_args()
    if not (os.getenv("API_KEY") or os.getenv("OPENAI_API_KEY")):
        parser.error("Ustaw API_KEY lub OPENAI_API_KEY dla dostawcy modelu")
    examples = json.loads(args.dataset.read_text(encoding="utf-8"))
    write_json(args.output, evaluate(examples, args.model))
    print(f"Metryki zapisano do {args.output}")


if __name__ == "__main__":
    main()
