"""Phase 6 tests: CRS transformation, spatial matching edge cases, and real AWARE checks."""

from __future__ import annotations

import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
import pytest
from pyproj import Transformer
from shapely.geometry import Polygon

from app.config import get_settings
from app.errors import ValidationDomainError
from app.services.aware_service import AwareService, load_aware_data


def _build_synthetic_3857_gpkg(tmp_path: Path) -> Path:
    """Create a synthetic GeoPackage in EPSG:3857 covering two 4326 boxes."""
    tr = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)

    def box_3857(lon1, lat1, lon2, lat2):
        pts = [tr.transform(x, y) for x, y in [(lon1, lat1), (lon2, lat1), (lon2, lat2), (lon1, lat2), (lon1, lat1)]]
        return Polygon(pts)

    # Polygon 1 (Basin 101): [0..10, 0..10] with CF_annual=4.0, CF_Jan=10.0
    # Polygon 2 (Basin 102): [20..30, 0..10] with NULL CF
    # Polygon 3 (Basin 103): [8..15, 0..10] overlaps Basin 101 on [8..10, 0..10] -> AMBIGUOUS_MATCH
    gdf = gpd.GeoDataFrame(
        {
            "Basin_ID": [101, 102, 103],
            "CF_annual_unspecified": [4.0, None, 2.0],
            "CF_Jan": [10.0, None, 3.0],
        },
        geometry=[
            box_3857(0, 0, 10, 10),
            box_3857(20, 0, 30, 10),
            box_3857(8, 0, 15, 10),
        ],
        crs="EPSG:3857",
    )
    gpkg_path = tmp_path / "synthetic_3857.gpkg"
    gdf.to_file(gpkg_path, layer="synthetic", driver="GPKG")
    return gpkg_path


def test_crs_transform_boundary_and_spatial_edge_cases(tmp_path: Path) -> None:
    gpkg_path = _build_synthetic_3857_gpkg(tmp_path)
    svc = AwareService(load_aware_data(gpkg_path))

    # 1. Valid EPSG:4326 point inside Basin 101 (proves EPSG:4326 -> EPSG:3857 transform)
    m = svc.lookup(latitude=5.0, longitude=5.0)
    assert m["status"] == "matched"
    assert m["basin_id"] == 101
    assert m["cf"]["value"] == 4.0
    assert m["cf"]["period"] == "annual"
    assert m["location"]["input_crs"] == "EPSG:4326"

    # 2. Boundary-inclusive match on edge of Basin 101 (lon=0.0, lat=5.0)
    b = svc.lookup(latitude=5.0, longitude=0.0)
    assert b["status"] == "matched"
    assert b["basin_id"] == 101

    # 3. Monthly vs annual never mixed
    m_jan = svc.lookup(latitude=5.0, longitude=5.0, month=1)
    assert m_jan["status"] == "matched"
    assert m_jan["cf"]["value"] == 10.0
    assert m_jan["cf"]["period"] == "month_1"

    # 4. Null-CF polygon (Basin 102)
    null_res = svc.lookup(latitude=5.0, longitude=25.0)
    assert null_res["status"] == "unavailable"
    assert null_res["reason"] == "NULL_CF_POLYGON"

    # 5. Point outside all polygons
    out_res = svc.lookup(latitude=50.0, longitude=50.0)
    assert out_res["status"] == "unavailable"
    assert out_res["reason"] == "NO_BASIN_MATCH"

    # 6. Ambiguous overlap between Basin 101 and Basin 103
    amb_res = svc.lookup(latitude=5.0, longitude=9.0)
    assert amb_res["status"] == "unavailable"
    assert "AMBIGUOUS_MATCH" in amb_res["reason"]


def test_characterization_math_and_basis_enforcement(tmp_path: Path) -> None:
    gpkg_path = _build_synthetic_3857_gpkg(tmp_path)
    svc = AwareService(load_aware_data(gpkg_path))

    # 35.0 L with CF 4.0 -> 0.14 m3 world-eq
    res = svc.characterize(
        water_consumed_litres=35.0,
        water_basis="confirmed_consumption",
        location={"latitude": 5.0, "longitude": 5.0},
    )
    assert res["status"] == "computed"
    assert math.isclose(res["scarcity_footprint"]["value_m3_world_eq"], 0.14, rel_tol=1e-9)

    # Illustrative input yields illustrative status
    res_ill = svc.characterize(
        water_consumed_litres=35.0,
        water_basis="illustrative_demo",
        location={"latitude": 5.0, "longitude": 5.0},
    )
    assert res_ill["status"] == "illustrative"

    # Refusal of unconfirmed or withdrawal water
    for bad_basis in ("unconfirmed", "withdrawal", "unconfirmed_basis"):
        with pytest.raises(ValidationDomainError) as exc:
            svc.characterize(
                water_consumed_litres=35.0,
                water_basis=bad_basis,
                location={"latitude": 5.0, "longitude": 5.0},
            )
        assert exc.value.code == "NOT_CONSUMPTION_BASIS"


def test_real_aware_bhubaneswar_and_subnational_fallback() -> None:
    settings = get_settings()
    if (
        settings.aware_gpkg_path is None
        or settings.aware_native_xlsx_path is None
        or settings.aware_subnational_xlsx_path is None
    ):
        pytest.skip("Real AWARE files not present under AQUACOMPUTE_DATA_DIR/raw.")

    data = load_aware_data(
        settings.aware_gpkg_path,
        settings.aware_native_xlsx_path,
        settings.aware_subnational_xlsx_path,
    )
    assert data.available
    svc = AwareService(data)

    # 1. Bhubaneswar demonstration point
    bhub = svc.lookup(latitude=20.296, longitude=85.825)
    assert bhub["status"] == "matched"
    assert bhub["resolution"] == "basin"
    assert bhub["basin_id"] == 45858
    assert math.isclose(bhub["cf"]["value"], 5.66, rel_tol=1e-6)
    assert bhub["location"]["is_demonstration_point"] is True
    assert any("Approximate demonstration point" in w for w in bhub["warnings"])

    # 2. Basin_ID agreement between workbook and GeoPackage
    assert set(data.native_cf_by_basin.keys()).issubset(set(int(x) for x in data.basin_ids))

    # 3. NotDefined rows converted to null in subnational (verified globally/India)
    sub_df = pd.read_excel(settings.aware_subnational_xlsx_path, sheet_name="CFs_unspecified")
    nd_rows = sub_df[sub_df["Annual"].astype(str) == "NotDefined"]
    if len(nd_rows) > 0:
        sample = nd_rows.iloc[0]
        c_name = str(sample["country"]).strip()
        r_name = str(sample["1st_order_admin_region"]).strip()
        assert data.subnational_cf_by_key[(c_name, r_name)]["Annual"] is None

    # 4. Odisha subnational fallback is separate from basin resolution
    odisha = svc.lookup(
        latitude=20.296,
        longitude=85.825,
        resolution="subnational_fallback",
        country="India",
        region="Odisha",
    )
    assert odisha["status"] == "matched"
    assert odisha["resolution"] == "subnational_fallback"
    assert odisha["basin_id"] is None
    assert math.isclose(odisha["cf"]["value"], 25.13637, rel_tol=1e-4)
