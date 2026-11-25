"""Phase 0 tests: configuration resolution order and repository hygiene."""

from __future__ import annotations

import subprocess
from pathlib import Path

from app.config import PROJECT_ROOT, resolve_data_dir


def test_resolve_data_dir_priority(tmp_path: Path, monkeypatch) -> None:
    env_dir = tmp_path / "from_env"
    dotenv_dir = tmp_path / "from_dotenv"
    (tmp_path / ".env").write_text(f"AQUACOMPUTE_DATA_DIR={dotenv_dir}\n", encoding="utf-8")

    # 1. Real env var overrides .env and default
    monkeypatch.setenv("AQUACOMPUTE_DATA_DIR", str(env_dir))
    resolved, source = resolve_data_dir(tmp_path)
    assert resolved == env_dir.resolve()
    assert source == "env"

    # 2. .env overrides default when env var unset
    monkeypatch.delenv("AQUACOMPUTE_DATA_DIR", raising=False)
    resolved, source = resolve_data_dir(tmp_path)
    assert resolved == dotenv_dir.resolve()
    assert source == "dotenv"

    # 3. Default .data when neither env var nor .env is set
    (tmp_path / ".env").unlink()
    resolved, source = resolve_data_dir(tmp_path)
    assert resolved == (tmp_path / ".data").resolve()
    assert source == "default_dotdata"


def test_repo_hygiene_git_ls_files() -> None:
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    forbidden_exts = {".parquet", ".gpkg", ".zip", ".joblib", ".xlsx", ".docx"}
    for rel in tracked:
        assert rel != ".env", "Tracked .env file is forbidden"
        p = PROJECT_ROOT / rel
        assert p.suffix.lower() not in forbidden_exts, f"Forbidden tracked extension: {rel}"
        if p.exists():
            assert p.stat().st_size <= 50 * 1024 * 1024, f"Tracked file > 50 MB: {rel}"
