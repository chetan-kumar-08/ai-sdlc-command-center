from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {
    ".py", ".java", ".js", ".ts", ".tsx", ".jsx", ".md", ".txt", ".yaml", ".yml", ".json",
}

IGNORE_DIRS = {".git", ".venv", "venv", "node_modules", "target", "build", "dist", "__pycache__", ".chroma"}


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    file_path: str
    start_line: int
    end_line: int


def iter_files(source_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in source_dir.rglob("*"):
        if path.is_dir():
            continue
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(path)
    return sorted(files)


def chunk_file(path: Path, base_dir: Path, max_lines: int = 80, overlap: int = 12) -> list[Chunk]:
    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return []

    lines = raw.splitlines()
    chunks: list[Chunk] = []
    start = 0
    relative = str(path.relative_to(base_dir)).replace("\\", "/")

    while start < len(lines):
        end = min(start + max_lines, len(lines))
        text = "\n".join(lines[start:end]).strip()
        if text:
            chunk_id = f"{relative}:{start + 1}-{end}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=text,
                    file_path=relative,
                    start_line=start + 1,
                    end_line=end,
                )
            )
        if end == len(lines):
            break
        start = max(0, end - overlap)
    return chunks


def build_chunks(source_dir: Path) -> list[Chunk]:
    source_dir = source_dir.resolve()
    all_chunks: list[Chunk] = []
    for path in iter_files(source_dir):
        all_chunks.extend(chunk_file(path, source_dir))
    return all_chunks
