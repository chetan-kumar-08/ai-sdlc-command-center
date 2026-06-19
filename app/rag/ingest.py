from __future__ import annotations

import argparse
from pathlib import Path

from app.config import get_settings
from app.rag.chunker import build_chunks
from app.rag.embeddings import embed_texts
from app.rag.store import get_collection, reset_collection


def ingest_codebase(source_path: str = "sample_project", reset: bool = False) -> int:
    settings = get_settings()
    source_dir = Path(source_path)
    if not source_dir.is_absolute():
        source_dir = settings.root_dir / source_dir

    if not source_dir.exists():
        raise FileNotFoundError(f"Source path not found: {source_dir}")

    if reset:
        reset_collection()

    chunks = build_chunks(source_dir)
    if not chunks:
        return 0

    texts = [chunk.text for chunk in chunks]
    embeddings = embed_texts(texts)
    collection = get_collection()

    collection.upsert(
        ids=[chunk.chunk_id for chunk in chunks],
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {
                "file_path": chunk.file_path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
            }
            for chunk in chunks
        ],
    )
    return len(chunks)


def main() -> None:
    parser = argparse.ArgumentParser(description="Index local codebase into ChromaDB")
    parser.add_argument("--source", default="sample_project")
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    count = ingest_codebase(args.source, args.reset)
    print(f"Indexed {count} chunks from {args.source}")


if __name__ == "__main__":
    main()
