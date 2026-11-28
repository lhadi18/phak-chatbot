import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.ingestion import index_documents


def main():
    parser = argparse.ArgumentParser(description="Index extracted FAA PHAK text into local ChromaDB and SQLite.")
    parser.add_argument("--force", action="store_true", help="Recompute embeddings for all source documents.")
    parser.add_argument("--source", type=Path, default=None)
    args = parser.parse_args()
    count = index_documents(args.source, force=args.force)
    print(f"Indexed {count} chunks." if count else "No .md or .txt handbook files found; index remains unchanged.")


if __name__ == "__main__":
    main()
