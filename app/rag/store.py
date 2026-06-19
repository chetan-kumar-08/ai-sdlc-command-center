from __future__ import annotations

from pathlib import Path
import chromadb

from app.config import get_settings


def get_chroma_client() -> chromadb.PersistentClient:
    settings = get_settings()
    path = Path(settings.chroma_path)
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


def get_collection():
    settings = get_settings()
    client = get_chroma_client()
    return client.get_or_create_collection(name=settings.collection_name, metadata={"hnsw:space": "cosine"})


def reset_collection() -> None:
    settings = get_settings()
    client = get_chroma_client()
    try:
        client.delete_collection(settings.collection_name)
    except Exception:
        pass
    client.get_or_create_collection(name=settings.collection_name, metadata={"hnsw:space": "cosine"})
