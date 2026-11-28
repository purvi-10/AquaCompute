"""Read-only access to raw workload CSVs from extracted dirs or FigShare zip.

Never modifies, moves, renames, or deletes anything under AQUACOMPUTE_DATA_DIR/raw.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterator

from app.config import Settings

ZIP_ROOT_PREFIX = "High-resolution-AI-Data-Center-Training-Workloads-Dataset_FigShare/"


@dataclass(frozen=True)
class WorkloadEntry:
    """Descriptor for a raw workload CSV file."""

    relative_path: str  # Normalized forward-slash path starting with Node_Dataset/ or Single_Machine_Dataset/
    dataset_group: str  # "Node_Dataset" or "Single_Machine_Dataset"
    size_bytes: int
    source_kind: str  # "dir" or "zip"
    full_path_or_member: str


def _normalize_rel_path(raw_rel: str) -> str:
    rel = raw_rel.replace("\\", "/")
    if rel.startswith(ZIP_ROOT_PREFIX):
        rel = rel[len(ZIP_ROOT_PREFIX) :]
    return rel


def _classify_group(rel_path: str) -> str:
    if rel_path.startswith("Node_Dataset/"):
        return "Node_Dataset"
    if rel_path.startswith("Single_Machine_Dataset/"):
        return "Single_Machine_Dataset"
    return "Other"


def list_workload_entries(settings: Settings) -> list[WorkloadEntry]:
    """List all raw workload CSV entries sorted lexicographically by relative_path.

    Prefers extracted directories if both Node_Dataset and Single_Machine_Dataset
    exist; otherwise reads directly from the FigShare zip archive without writing
    anything to raw/.
    """
    entries: list[WorkloadEntry] = []
    node_dir = settings.workload_node_dir
    sm_dir = settings.workload_single_machine_dir

    if node_dir is not None and sm_dir is not None:
        base_parent = node_dir.parent
        for root_dir in (node_dir, sm_dir):
            for file_path in root_dir.rglob("*"):
                if file_path.is_file() and file_path.suffix.lower() == ".csv":
                    rel = file_path.relative_to(base_parent).as_posix()
                    entries.append(
                        WorkloadEntry(
                            relative_path=rel,
                            dataset_group=_classify_group(rel),
                            size_bytes=file_path.stat().st_size,
                            source_kind="dir",
                            full_path_or_member=str(file_path),
                        )
                    )
    elif settings.workload_zip_path is not None:
        with zipfile.ZipFile(settings.workload_zip_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir() or not info.filename.lower().endswith(".csv"):
                    continue
                rel = _normalize_rel_path(info.filename)
                grp = _classify_group(rel)
                if grp in ("Node_Dataset", "Single_Machine_Dataset"):
                    entries.append(
                        WorkloadEntry(
                            relative_path=rel,
                            dataset_group=grp,
                            size_bytes=info.file_size,
                            source_kind="zip",
                            full_path_or_member=info.filename,
                        )
                    )

    entries.sort(key=lambda e: e.relative_path)
    return entries


def open_workload_stream(entry: WorkloadEntry, settings: Settings) -> BinaryIO:
    """Open a read-only binary stream for a workload entry."""
    if entry.source_kind == "dir":
        return open(entry.full_path_or_member, "rb")
    if settings.workload_zip_path is None:
        raise FileNotFoundError("Workload zip path is not configured or missing.")
    zf = zipfile.ZipFile(settings.workload_zip_path, "r")
    member_stream = zf.open(entry.full_path_or_member, "r")
    # Wrap so closing the returned stream also closes the ZipFile handle.
    raw_bytes = member_stream.read()
    member_stream.close()
    zf.close()
    return io.BytesIO(raw_bytes)


def stream_sha256_for_entry(entry: WorkloadEntry, settings: Settings, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest in streaming chunks."""
    digest = hashlib.sha256()
    if entry.source_kind == "dir":
        with open(entry.full_path_or_member, "rb") as f:
            while chunk := f.read(chunk_size):
                digest.update(chunk)
        return digest.hexdigest()

    if settings.workload_zip_path is None:
        raise FileNotFoundError("Workload zip path missing.")
    with zipfile.ZipFile(settings.workload_zip_path, "r") as zf:
        with zf.open(entry.full_path_or_member, "r") as f:
            while chunk := f.read(chunk_size):
                digest.update(chunk)
    return digest.hexdigest()


def stream_sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of an on-disk file in streaming chunks."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()
