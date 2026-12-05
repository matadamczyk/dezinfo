import argparse

from .graph_rag import load_knowledge_index


def main():
    parser = argparse.ArgumentParser(description="Wczytaj albo odśwież lokalny indeks wiedzy.")
    parser.add_argument("--rebuild", action="store_true", help="Przelicz indeks także bez zmian danych.")
    args = parser.parse_args()
    graph, collection, _, _ = load_knowledge_index(rebuild=args.rebuild)
    print(f"Dokumenty: {collection.count()}, węzły grafu: {graph.number_of_nodes()}")


if __name__ == "__main__":
    main()
