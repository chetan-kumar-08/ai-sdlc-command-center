from __future__ import annotations

from pathlib import Path
from typing import Any

from git import Repo, InvalidGitRepositoryError

from app.config import get_settings
from app.tools.base import ToolResult


def get_repo_summary(source_path: str = "sample_project") -> ToolResult:
    settings = get_settings()
    root = Path(source_path)
    if not root.is_absolute():
        root = settings.root_dir / root

    files = [p for p in root.rglob("*") if p.is_file()]
    by_ext: dict[str, int] = {}
    for file in files:
        by_ext[file.suffix or "<none>"] = by_ext.get(file.suffix or "<none>", 0) + 1

    data: dict[str, Any] = {
        "file_count": len(files),
        "extensions": by_ext,
        "source_path": str(root),
    }
    return ToolResult("codebase.summary", data, f"Scanned {len(files)} files")


def get_git_diff(source_path: str = ".") -> ToolResult:
    settings = get_settings()
    root = Path(source_path)
    if not root.is_absolute():
        root = settings.root_dir / root
    try:
        repo = Repo(root, search_parent_directories=True)
        diff = repo.git.diff("--", ".")
        if not diff.strip():
            diff = (settings.root_dir / "app" / "data" / "git_diff_sample.txt").read_text(encoding="utf-8")
        return ToolResult("git.diff", {"diff": diff}, "Loaded git diff")
    except InvalidGitRepositoryError:
        diff = (settings.root_dir / "app" / "data" / "git_diff_sample.txt").read_text(encoding="utf-8")
        return ToolResult("git.diff", {"diff": diff}, "No git repo found; loaded sample diff")
