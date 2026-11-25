"""Environment and raw dataset verification script (read-only)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings

REQUIRED_MODULES = [
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("pydantic", "pydantic"),
    ("pydantic_settings", "pydantic-settings"),
    ("pandas", "pandas"),
    ("numpy", "numpy"),
    ("pyarrow", "pyarrow"),
    ("sklearn", "scikit-learn"),
    ("joblib", "joblib"),
    ("openpyxl", "openpyxl"),
    ("matplotlib", "matplotlib"),
    ("pyogrio", "pyogrio"),
    ("shapely", "shapely"),
    ("pyproj", "pyproj"),
    ("pytest", "pytest"),
    ("httpx", "httpx"),
]

OPTIONAL_MODULES = [
    ("geopandas", "geopandas"),
]


def main() -> int:
    print(f"Python: {sys.version}")
    if sys.version_info < (3, 11):
        print("ERROR: Python 3.11+ is required.")
        return 1
    if sys.version_info[:2] not in ((3, 11), (3, 12)):
        print(
            f"WARNING: Prompt specifies Python 3.11 or 3.12; running on "
            f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}."
        )

    missing_libs: list[str] = []
    print("\nLibraries:")
    for mod_name, pkg_name in REQUIRED_MODULES:
        try:
            mod = importlib.import_module(mod_name)
            ver = getattr(mod, "__version__", "unknown")
            print(f"  [OK] {pkg_name}=={ver}")
        except Exception as exc:
            print(f"  [ERROR] {pkg_name}: {exc}")
            missing_libs.append(pkg_name)

    for mod_name, pkg_name in OPTIONAL_MODULES:
        try:
            mod = importlib.import_module(mod_name)
            ver = getattr(mod, "__version__", "unknown")
            print(f"  [OK] {pkg_name}=={ver} (optional)")
        except Exception as exc:
            print(f"  [WARN] {pkg_name} (optional): {exc}")

    settings = get_settings()
    data_dir, source = settings.data_dir_and_source
    print(f"\nData directory: {data_dir} (source: {source})")
    print(f"Raw directory exists: {settings.raw_dir.is_dir()}")

    expected_datasets = {
        "workload_node_dir": settings.workload_node_dir,
        "workload_single_machine_dir": settings.workload_single_machine_dir,
        "workload_zip_path": settings.workload_zip_path,
        "infrastructure_csv_path": settings.infrastructure_csv_path,
        "operator_pue_wue_xlsx_path": settings.operator_pue_wue_xlsx_path,
        "aware_native_xlsx_path": settings.aware_native_xlsx_path,
        "aware_subnational_xlsx_path": settings.aware_subnational_xlsx_path,
        "aware_gpkg_path": settings.aware_gpkg_path,
    }
    print("\nExpected raw datasets:")
    for label, resolved in expected_datasets.items():
        if resolved is not None and resolved.exists():
            print(f"  [FOUND] {label}: {resolved}")
        else:
            print(f"  [WARN/MISSING] {label}: not found under {settings.raw_dir}")

    if missing_libs:
        print(f"\nFAILED: Missing required libraries: {', '.join(missing_libs)}")
        return 1
    print("\nEnvironment verification PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
