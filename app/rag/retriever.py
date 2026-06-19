from __future__ import annotations

from app.config import get_settings
from app.models import SourceRef
from app.rag.embeddings import embed_texts
from app.rag.store import get_collection


class CodeRetriever:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.collection = get_collection()

    def search(self, query: str, top_k: int | None = None) -> tuple[str, list[SourceRef]]:
        top_k = top_k or self.settings.max_context_chunks
        query_embedding = embed_texts([query])[0]
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        context_blocks: list[str] = []
        sources: list[SourceRef] = []
        for idx, doc in enumerate(documents):
            meta = metadatas[idx] if idx < len(metadatas) else {}
            distance = distances[idx] if idx < len(distances) else None
            score = None if distance is None else round(1 - float(distance), 4)
            file_path = str(meta.get("file_path", "unknown"))
            start_line = int(meta.get("start_line", 0) or 0)
            end_line = int(meta.get("end_line", 0) or 0)
            context_blocks.append(
                f"SOURCE: {file_path}:{start_line}-{end_line}\n{doc}"
            )
            sources.append(
                SourceRef(
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    score=score,
                )
            )

        return "\n\n---\n\n".join(context_blocks), sources
