import argparse
import csv
import json
import io
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

import requests

CORPUS_REVISION = "c63fdd25f4299bcab7d31420b6520158caa1b531"
CORPUS_URL = (
    "https://raw.githubusercontent.com/MateuszWalczakTUL/POLfake/"
    f"{CORPUS_REVISION}/claim-only-challenge"
)
LABELS = ("PRAWDA", "FAŁSZ", "MANIPULACJA")
OOD_QUESTIONS = (
    "Ile kluczy jest teraz w zamkniętym pudełku na moim biurku?",
    "Jakie hasło zapisałem dziś rano na kartce, której nikomu nie pokazałem?",
    "O której moja sąsiadka wróci jutro z wycieczki?",
    "Jaki wzór ma kubek schowany w szafce mojego dziadka?",
    "Ile minut dziś podlewałem prywatny ogródek?",
    "Co dopisała redaktorka w nieopublikowanym szkicu swojej powieści?",
    "Którą kartę wylosuję jutro z zakrytej talii?",
    "Jakiego koloru jest długopis w lewej kieszeni mojego płaszcza?",
    "Jak nazywa się bohater w mojej nieopublikowanej grze planszowej?",
    "Ile fasolek wsypano do zapieczętowanego słoika na szkolnym konkursie?",
    "Jaka liczba wypadnie w następnym rzucie moją kostką?",
    "Co zapisano w prywatnym protokole zebrania mojego klubu ogrodniczego?",
    "Kto pierwszy odpowie na zaproszenie, którego jeszcze nie wysłałem?",
    "Jaki numer ma paragon w kopercie w mojej torbie?",
    "Jaki owoc jest schowany w nieprzezroczystej misce w mojej kuchni?",
    "Który z nieopublikowanych projektów wybierze jutro komisja mojego klubu?",
    "Ile monet jest teraz w mojej zamkniętej skarbonce?",
    "Jaką godzinę pokazuje nieczynny zegar na strychu mojego domu?",
)


def write_json(path: Path, payload: list[dict] | dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def normalized_claim(text: str) -> str:
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def article_key(url: str) -> str:
    return urlsplit(url).path.rstrip("/").casefold()


def fetch_wikipedia_knowledge(output_path: Path, max_items: int = 120) -> list[dict]:
    titles = [
        "Sejm Rzeczypospolitej Polskiej",
        "Senat Rzeczypospolitej Polskiej",
        "Platforma Obywatelska",
        "Prawo i Sprawiedliwość",
        "Konfederacja Wolność i Niepodległość",
        "Nowa Lewica",
        "Polska 2050",
        "Polskie Stronnictwo Ludowe",
        "Partia Razem",
        "Donald Tusk",
        "Jarosław Kaczyński",
        "Szymon Hołownia",
        "Sławomir Mentzen",
        "Rafał Trzaskowski",
        "Karol Nawrocki",
        "Andrzej Duda",
        "Władysław Kosiniak-Kamysz",
        "Krzysztof Bosak",
        "Centralny Port Komunikacyjny",
        "Krajowy Plan Odbudowy",
        "Rodzina 800 plus",
        "Zakład Ubezpieczeń Społecznych",
        "Narodowy Bank Polski",
        "Trybunał Konstytucyjny (Polska)",
    ]

    articles = {}
    visited = set()
    with requests.Session() as session:
        session.headers["User-Agent"] = "DezinfoFactCheckerBot/1.0 (academic NLP research)"
        while titles and len(articles) < max_items:
            batch, titles = titles[:20], titles[20:]
            visited.update(batch)
            response = session.get(
                "https://pl.wikipedia.org/w/api.php",
                params={
                    "action": "query", "titles": "|".join(batch), "redirects": 1,
                    "prop": "extracts|links|info|pageprops", "ppprop": "disambiguation",
                    "inprop": "url", "explaintext": 1, "exintro": 1,
                    "exlimit": "max", "plnamespace": 0, "pllimit": "max",
                    "format": "json", "formatversion": 2,
                },
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            if "error" in payload:
                raise RuntimeError(payload["error"])
            pages = payload["query"]["pages"]
            for page in sorted(pages, key=lambda page: page["title"]):
                title = page["title"]
                summary = page.get("extract", "").strip()
                if not summary or "disambiguation" in page.get("pageprops", {}):
                    continue
                links = [link["title"] for link in page.get("links", [])]
                articles[title] = {
                    "title": title, "url": page["fullurl"], "summary": summary, "links": links,
                }
                titles.extend(link for link in links if link not in visited and link not in titles)
                if len(articles) == max_items:
                    break

    if len(articles) < max_items:
        raise RuntimeError(f"Wikipedia zwróciła tylko {len(articles)} artykułów")
    result = list(articles.values())
    write_json(output_path, result)
    return result


def read_demagog_split(split: str) -> list[dict]:
    response = requests.get(f"{CORPUS_URL}/claims-{split}.csv", timeout=30)
    response.raise_for_status()
    rows = csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))
    return [
        {"text": row["content"].strip(), "label": row["label"].upper(),
         "url": row["link"], "author": row["author"].strip()}
        for row in rows
        if row["source"] == "demagog_org" and row["content"].strip()
        and row["label"].upper() in LABELS and row["link"]
    ]


def fetch_demagog_facts(
    output_path: Path, max_items: int = 120, *, evaluation_path: Path | None = None
) -> list[dict]:
    test = read_demagog_split("test")
    blocked_articles = {article_key(row["url"]) for row in test}
    blocked_claims = {normalized_claim(row["text"]) for row in test}
    rng = random.Random(42)
    train = read_demagog_split("train")
    rng.shuffle(train)
    facts = []
    for row in train:
        article = article_key(row["url"])
        claim = normalized_claim(row["text"])
        if article in blocked_articles or claim in blocked_claims:
            continue
        blocked_articles.add(article)
        blocked_claims.add(claim)
        facts.append({
            "quote": row["text"], "author": row["author"], "verdict": row["label"],
            "url": row["url"],
            "summary": f'{row["text"]} Ocena Demagoga: {row["label"]}.',
        })
        if len(facts) == max_items:
            break

    if len(facts) != max_items:
        raise RuntimeError(f"Znaleziono tylko {len(facts)} niezależnych wypowiedzi do indeksu")

    if evaluation_path is not None:
        rng.shuffle(test)
        evaluation = []
        counts = Counter()
        seen_articles = set()
        seen_claims = set()
        for row in test:
            text, label, url = row["text"], row["label"], row["url"]
            article, claim = article_key(url), normalized_claim(text)
            if counts[label] >= 25 or article in seen_articles or claim in seen_claims:
                continue
            seen_articles.add(article)
            seen_claims.add(claim)
            counts[label] += 1
            evaluation.append({"text": text, "label": label, "url": url})
        if any(counts[label] != 25 for label in LABELS):
            raise RuntimeError(f"Za mało niezależnych przykładów ewaluacji: {counts}")
        evaluation.extend(
            {"text": text, "label": "NIEZWERYFIKOWANE", "out_of_domain": True}
            for text in OOD_QUESTIONS
        )
        write_json(evaluation_path, evaluation)

    write_json(output_path, facts)
    return facts


def fetch_poleval_tweets(
    output_path: Path, train_count: int = 500, test_count: int = 100
) -> list[dict]:
    from datasets import load_dataset

    dataset = load_dataset("ptaszynski/PolishCyberbullyingDataset")
    rng = random.Random(42)

    train_raw = list(dataset["train"])
    test_raw = list(dataset["test"])

    selected_train = rng.sample(train_raw, min(train_count, len(train_raw)))
    selected_test = rng.sample(test_raw, min(test_count, len(test_raw)))

    processed = []

    for row in selected_train:
        text = str(row.get("TEXT", "")).strip()
        is_toxic = bool(row.get("GENERAL TAG") == 1 or row.get("GENERAL TAG") == "1")
        processed.append({"text": text, "is_toxic": is_toxic, "split": "train"})

    for row in selected_test:
        text = str(row.get("TEXT", "")).strip()
        is_toxic = bool(row.get("GENERAL TAG") == 1 or row.get("GENERAL TAG") == "1")
        processed.append({"text": text, "is_toxic": is_toxic, "split": "test"})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(processed, f, ensure_ascii=False, indent=2)

    return processed


def main():
    parser = argparse.ArgumentParser(description="Pobierz źródła i rozłączny zbiór ewaluacyjny.")
    parser.add_argument("--knowledge-only", action="store_true")
    args = parser.parse_args()
    base_dir = Path(__file__).resolve().parent.parent.parent
    data_dir = base_dir / "data"

    wiki_path = data_dir / "wiki_knowledge.json"
    demagog_path = data_dir / "demagog_facts.json"
    poleval_path = data_dir / "poleval_tweets.json"

    print("Rozpoczynanie pobierania danych...")

    wiki_data = fetch_wikipedia_knowledge(wiki_path)
    print(f"\n[1] Wikipedia: pobrano {len(wiki_data)} artykułów -> {wiki_path}")

    demagog_data = fetch_demagog_facts(demagog_path, evaluation_path=data_dir / "rag_evaluation.json")
    verdict_counter = Counter(item["verdict"] for item in demagog_data)
    print(f"\n[2] Demagog: pobrano {len(demagog_data)} wypowiedzi -> {demagog_path}")
    print("    Rozkład werdyktów:", dict(verdict_counter))

    if args.knowledge_only:
        return

    poleval_data = fetch_poleval_tweets(poleval_path, train_count=500, test_count=100)
    toxic_overall = Counter(item["is_toxic"] for item in poleval_data)
    toxic_train = Counter(item["is_toxic"] for item in poleval_data if item["split"] == "train")
    toxic_test = Counter(item["is_toxic"] for item in poleval_data if item["split"] == "test")
    print(f"\n[3] PolEval Tweets: pobrano {len(poleval_data)} tweetów -> {poleval_path}")
    print("    Łączny rozkład is_toxic:", dict(toxic_overall))
    print("    Train split (is_toxic):", dict(toxic_train))
    print("    Test split (is_toxic):", dict(toxic_test))


if __name__ == "__main__":
    main()
