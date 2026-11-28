"""AWARE 2.0 water-scarcity lookup and characterization service."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyogrio
from pyproj import CRS, Transformer
from shapely import STRtree
from shapely.geometry import Point

from app.errors import ModuleUnavailableError, ValidationDomainError

logger = logging.getLogger("aquacompute.aware_service")

MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ALLOWED_WATER_BASES = ("confirmed_consumption", "illustrative_demo")
ALLOWED_RESOLUTIONS = ("basin", "subnational_fallback")
DEMO_LAT = 20.296
DEMO_LON = 85.825


@dataclass
class LoadedAwareData:
    """In-memory AWARE spatial layer, native CF lookup, and subnational fallback."""

    available: bool
    gdf: Any | None = None
    tree: STRtree | None = None
    basin_ids: np.ndarray | None = None
    layer_crs: str | None = None
    transformer: Transformer | None = None
    native_cf_by_basin: dict[int, dict[str, Any]] | None = None
    subnational_cf_by_key: dict[tuple[str, str], dict[str, Any]] | None = None
    error_reason: str | None = None


def _to_float_or_none(val: Any) -> float | None:
    if val is None or (isinstance(val, str) and val.strip() in ("", "NotDefined")):
        return None
    try:
        if pd.isna(val):
            return None
        f = float(val)
        return f if math.isfinite(f) else None
    except Exception:
        return None


def _to_non_negative_cf(val: Any, context: str) -> float | None:
    """Parse an AWARE characterization factor and reject negative values."""
    f = _to_float_or_none(val)
    if f is not None and f < 0.0:
        raise ValueError(f"Negative AWARE characterization factor ({f}) is invalid in {context}.")
    return f


def _parse_bool_flag(val: Any) -> bool:
    """Parse boolean flag robustly across Python bools, strings ('True'/'False'), and NaN/blank."""
    if val is None:
        return False
    try:
        if pd.isna(val):
            return False
    except Exception:
        pass
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, float, np.integer, np.floating)):
        if val in (0, 1):
            return bool(int(val))
        raise ValueError(f"Invalid numeric boolean flag value: {val!r}")
    if isinstance(val, str):
        norm = val.strip().lower()
        if norm in ("true", "1", "yes"):
            return True
        if norm in ("false", "0", "no", ""):
            return False
        raise ValueError(f"Invalid string boolean flag value: {val!r}")
    raise ValueError(f"Unsupported boolean flag type {type(val).__name__}: {val!r}")


def _select_gpkg_layer(gpkg_path: Path) -> str:
    layers = pyogrio.list_layers(gpkg_path)
    for name, geom_type in layers:
        if geom_type is not None and "polygon" in str(geom_type).lower():
            return str(name)
    return str(layers[0][0])


def load_aware_data(
    gpkg_path: Path | None,
    native_xlsx_path: Path | None = None,
    subnational_xlsx_path: Path | None = None,
) -> LoadedAwareData:
    """Load AWARE GeoPackage and workbooks once at startup."""
    if gpkg_path is None or not gpkg_path.is_file():
        reason = f"AWARE GeoPackage not found: {gpkg_path}"
        logger.warning("AWARE module unavailable: %s", reason)
        return LoadedAwareData(available=False, error_reason=reason)

    try:
        layer_name = _select_gpkg_layer(gpkg_path)
        info = pyogrio.read_info(gpkg_path, layer=layer_name)
        crs_str = str(info.get("crs") or "")
        if not crs_str:
            return LoadedAwareData(
                available=False, error_reason=f"GeoPackage layer '{layer_name}' has no CRS."
            )
        gdf = pyogrio.read_dataframe(gpkg_path, layer=layer_name, fid_as_index=True)
        if "Basin_ID" in gdf.columns:
            basin_ids = gdf["Basin_ID"].to_numpy(dtype=np.int64)
        else:
            basin_ids = gdf.index.to_numpy(dtype=np.int64)

        layer_crs_obj = CRS.from_user_input(crs_str)
        transformer = Transformer.from_crs(
            CRS.from_epsg(4326), layer_crs_obj, always_xy=True
        )
        tree = STRtree(gdf.geometry.values)
    except Exception as exc:
        reason = f"Failed to load AWARE GeoPackage: {exc}"
        logger.error("AWARE module unavailable: %s", reason)
        return LoadedAwareData(available=False, error_reason=reason)

    # Load Native workbook if provided (canonical CF values + arithm mean flags)
    native_cf_by_basin: dict[int, dict[str, Any]] = {}
    if native_xlsx_path is not None:
        if not native_xlsx_path.is_file():
            reason = f"AWARE Native workbook not found: {native_xlsx_path}"
            logger.warning("AWARE module unavailable: %s", reason)
            return LoadedAwareData(available=False, error_reason=reason)
        try:
            with pd.ExcelFile(native_xlsx_path) as xl:
                sheet_name = "native_CFs" if "native_CFs" in xl.sheet_names else [
                    s for s in xl.sheet_names if s.lower() != "readme"
                ][0]
                ndf = pd.read_excel(xl, sheet_name=sheet_name)
            for _, row in ndf.iterrows():
                bid = int(row["Basin_ID"])
                rec: dict[str, Any] = {
                    "annual_unspecified": _to_non_negative_cf(
                        row.get("annual_unspecified"), f"native basin {bid} annual_unspecified"
                    ),
                    "annual_unspecified_is_arithm_mean": _parse_bool_flag(
                        row.get("annual_unspecified_is_arithm_mean", False)
                    ),
                }
                for mname in MONTH_NAMES:
                    rec[mname] = _to_non_negative_cf(row.get(mname), f"native basin {bid} {mname}")
                native_cf_by_basin[bid] = rec
        except Exception as exc:
            reason = f"Failed to load AWARE Native workbook: {exc}"
            logger.error("AWARE module unavailable: %s", reason)
            return LoadedAwareData(available=False, error_reason=reason)
    else:
        # Synthetic GeoPackage-only test mode: extract CF_* attributes directly from GPKG
        try:
            for idx_pos, bid in enumerate(basin_ids):
                row = gdf.iloc[idx_pos]
                rec = {
                    "annual_unspecified": _to_non_negative_cf(
                        row.get("CF_annual_unspecified"), f"gpkg basin {int(bid)} CF_annual_unspecified"
                    ),
                    "annual_unspecified_is_arithm_mean": _parse_bool_flag(
                        row.get("annual_unspecified_is_arithm_mean", False)
                    ),
                }
                for mname in MONTH_NAMES:
                    rec[mname] = _to_non_negative_cf(
                        row.get(f"CF_{mname}"), f"gpkg basin {int(bid)} CF_{mname}"
                    )
                native_cf_by_basin[int(bid)] = rec
        except Exception as exc:
            reason = f"Failed to parse AWARE GeoPackage CF attributes: {exc}"
            logger.error("AWARE module unavailable: %s", reason)
            return LoadedAwareData(available=False, error_reason=reason)

    # Load Subnational workbook (optional fallback table)
    subnational_cf_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    if subnational_xlsx_path is not None and subnational_xlsx_path.is_file():
        try:
            with pd.ExcelFile(subnational_xlsx_path) as sxl:
                ssheet = "CFs_unspecified" if "CFs_unspecified" in sxl.sheet_names else [
                    s for s in sxl.sheet_names if s.lower() != "readme"
                ][0]
                sdf = pd.read_excel(sxl, sheet_name=ssheet, na_values=["NotDefined"])
            for _, row in sdf.iterrows():
                country = str(row["country"]).strip()
                region = str(row["1st_order_admin_region"]).strip()
                rec = {
                    "Annual": _to_non_negative_cf(
                        row.get("Annual"), f"subnational ({country}, {region}) Annual"
                    )
                }
                for mname in MONTH_NAMES:
                    rec[mname] = _to_non_negative_cf(
                        row.get(mname), f"subnational ({country}, {region}) {mname}"
                    )
                subnational_cf_by_key[(country, region)] = rec
        except Exception as exc:
            reason = f"Failed to load AWARE Subnational workbook: {exc}"
            logger.error("AWARE module unavailable: %s", reason)
            return LoadedAwareData(available=False, error_reason=reason)

    logger.info(
        "Loaded AWARE data: %d polygons (CRS=%s), %d native basins, %d subnational regions",
        len(gdf),
        crs_str,
        len(native_cf_by_basin),
        len(subnational_cf_by_key),
    )
    return LoadedAwareData(
        available=True,
        gdf=gdf,
        tree=tree,
        basin_ids=basin_ids,
        layer_crs=crs_str,
        transformer=transformer,
        native_cf_by_basin=native_cf_by_basin,
        subnational_cf_by_key=subnational_cf_by_key,
    )


class AwareService:
    """Spatial AWARE CF lookup and water-scarcity footprint characterization."""

    def __init__(self, data: LoadedAwareData) -> None:
        self.data = data

    @property
    def is_ready(self) -> bool:
        return bool(self.data.available)

    def _require_ready(self) -> LoadedAwareData:
        if not self.is_ready:
            raise ModuleUnavailableError("aware", self.data.error_reason or "AWARE data not loaded.")
        return self.data

    def lookup(
        self,
        latitude: float,
        longitude: float,
        month: int | None = None,
        resolution: str = "basin",
        country: str | None = None,
        region: str | None = None,
    ) -> dict[str, Any]:
        data = self._require_ready()

        if isinstance(latitude, bool) or not isinstance(latitude, (int, float)) or not math.isfinite(latitude):
            raise ValidationDomainError("VALIDATION_ERROR", "latitude must be a finite number.")
        if isinstance(longitude, bool) or not isinstance(longitude, (int, float)) or not math.isfinite(longitude):
            raise ValidationDomainError("VALIDATION_ERROR", "longitude must be a finite number.")
        lat = float(latitude)
        lon = float(longitude)
        if lat < -90.0 or lat > 90.0 or lon < -180.0 or lon > 180.0:
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                "latitude must be in [-90, 90] and longitude in [-180, 180].",
                {"latitude": lat, "longitude": lon},
            )

        if month is not None:
            if isinstance(month, bool) or not isinstance(month, int) or month < 1 or month > 12:
                raise ValidationDomainError(
                    "VALIDATION_ERROR",
                    "month must be an integer between 1 and 12.",
                    {"month": month},
                )

        if resolution not in ALLOWED_RESOLUTIONS:
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                f"resolution must be one of {list(ALLOWED_RESOLUTIONS)}.",
                {"resolution": resolution},
            )

        warnings: list[str] = []
        is_demo_pt = math.isclose(lat, DEMO_LAT, abs_tol=1e-3) and math.isclose(lon, DEMO_LON, abs_tol=1e-3)
        if is_demo_pt:
            warnings.append("Approximate demonstration point, not a facility location.")

        loc_block = {
            "input_crs": "EPSG:4326",
            "layer_crs": data.layer_crs,
            "is_demonstration_point": is_demo_pt,
        }

        if resolution == "subnational_fallback":
            if not country or not region or not str(country).strip() or not str(region).strip():
                raise ValidationDomainError(
                    "VALIDATION_ERROR",
                    "country and region are required when resolution is 'subnational_fallback'.",
                )
            key = (str(country).strip(), str(region).strip())
            warnings.append(
                "Subnational fallback resolution used; subnational factors are never mixed or blended with native watershed basin values."
            )
            sub_map = data.subnational_cf_by_key or {}
            rec = sub_map.get(key)
            if rec is None:
                return {
                    "status": "unavailable",
                    "resolution": "subnational_fallback",
                    "basin_id": None,
                    "cf": None,
                    "location": loc_block,
                    "reason": f"NO_SUBNATIONAL_MATCH: No exact match for ({key[0]}, {key[1]}).",
                    "warnings": warnings,
                }
            if month is None:
                cf_val = rec.get("Annual")
                period = "annual"
            else:
                cf_val = rec.get(MONTH_NAMES[month - 1])
                period = f"month_{month}"
            if cf_val is None:
                return {
                    "status": "unavailable",
                    "resolution": "subnational_fallback",
                    "basin_id": None,
                    "cf": None,
                    "location": loc_block,
                    "reason": f"NOT_DEFINED_CF: AWARE factor is NotDefined for ({key[0]}, {key[1]}, {period}).",
                    "warnings": warnings,
                }
            if float(cf_val) < 0.0:
                raise ValidationDomainError(
                    "VALIDATION_ERROR",
                    f"Negative AWARE CF ({cf_val}) is invalid for ({key[0]}, {key[1]}, {period}).",
                )
            return {
                "status": "matched",
                "resolution": "subnational_fallback",
                "basin_id": None,
                "cf": {
                    "value": float(cf_val),
                    "unit": "m3 world-equivalent per m3",
                    "period": period,
                    "sector": "unspecified",
                },
                "location": loc_block,
                "reason": None,
                "warnings": warnings,
            }

        # Native watershed basin lookup with explicit CRS transformation & boundary-inclusive covers()
        assert data.transformer is not None and data.tree is not None and data.gdf is not None and data.basin_ids is not None
        x_proj, y_proj = data.transformer.transform(lon, lat)
        pt = Point(x_proj, y_proj)

        cand_items = data.tree.query(pt)
        geoms = data.gdf.geometry.values
        matched_basins: list[int] = []
        for item in cand_items:
            # Shapely >= 2.0 returns integer indices; support geometry-object fallback defensively.
            if isinstance(item, (int, np.integer)):
                idx = int(item)
                geom = geoms[idx]
            else:
                matches_idx = [i for i, g in enumerate(geoms) if g is item or g.equals(item)]
                if not matches_idx:
                    continue
                idx = matches_idx[0]
                geom = item
            if geom.covers(pt):
                matched_basins.append(int(data.basin_ids[idx]))

        distinct_basins = sorted(set(matched_basins))
        if len(distinct_basins) == 0:
            return {
                "status": "unavailable",
                "resolution": "basin",
                "basin_id": None,
                "cf": None,
                "location": loc_block,
                "reason": "NO_BASIN_MATCH",
                "warnings": warnings,
            }
        if len(distinct_basins) > 1:
            return {
                "status": "unavailable",
                "resolution": "basin",
                "basin_id": None,
                "cf": None,
                "location": loc_block,
                "reason": f"AMBIGUOUS_MATCH: Point covers multiple Basin_IDs {distinct_basins}.",
                "warnings": warnings,
            }

        basin_id = distinct_basins[0]
        rec = (data.native_cf_by_basin or {}).get(basin_id)
        if rec is None:
            return {
                "status": "unavailable",
                "resolution": "basin",
                "basin_id": basin_id,
                "cf": None,
                "location": loc_block,
                "reason": "NULL_CF_POLYGON",
                "warnings": warnings,
            }

        if month is None:
            cf_val = rec.get("annual_unspecified")
            period = "annual"
            if cf_val is not None and rec.get("annual_unspecified_is_arithm_mean"):
                warnings.append(
                    "Annual CF uses an arithmetic average because no 2019 water-demand weights existed for this basin."
                )
        else:
            cf_val = rec.get(MONTH_NAMES[month - 1])
            period = f"month_{month}"

        if cf_val is None:
            return {
                "status": "unavailable",
                "resolution": "basin",
                "basin_id": basin_id,
                "cf": None,
                "location": loc_block,
                "reason": "NULL_CF_POLYGON",
                "warnings": warnings,
            }

        if float(cf_val) < 0.0:
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                f"Negative AWARE CF ({cf_val}) is invalid for basin_id={basin_id} ({period}).",
            )

        return {
            "status": "matched",
            "resolution": "basin",
            "basin_id": basin_id,
            "cf": {
                "value": float(cf_val),
                "unit": "m3 world-equivalent per m3",
                "period": period,
                "sector": "unspecified",
            },
            "location": loc_block,
            "reason": None,
            "warnings": warnings,
        }

    def characterize(
        self,
        water_consumed_litres: float,
        water_basis: str,
        location: dict[str, Any],
    ) -> dict[str, Any]:
        self._require_ready()

        if water_basis not in ALLOWED_WATER_BASES:
            raise ValidationDomainError(
                "NOT_CONSUMPTION_BASIS",
                f"water_basis must be one of {list(ALLOWED_WATER_BASES)}; got '{water_basis}'. "
                "AWARE characterization requires confirmed water consumption or explicitly illustrative demo water.",
                {"water_basis": water_basis, "allowed": list(ALLOWED_WATER_BASES)},
            )

        if (
            isinstance(water_consumed_litres, bool)
            or not isinstance(water_consumed_litres, (int, float))
            or not math.isfinite(water_consumed_litres)
            or float(water_consumed_litres) < 0.0
        ):
            raise ValidationDomainError(
                "VALIDATION_ERROR",
                "water_consumed_litres must be a finite number >= 0.",
                {"water_consumed_litres": water_consumed_litres},
            )

        litres = float(water_consumed_litres)
        lookup_res = self.lookup(
            latitude=location["latitude"],
            longitude=location["longitude"],
            month=location.get("month"),
            resolution=location.get("resolution", "basin"),
            country=location.get("country"),
            region=location.get("region"),
        )

        warnings = list(lookup_res["warnings"])
        if water_basis == "illustrative_demo":
            warnings.append("Scarcity footprint uses illustrative demo water consumption, not measured consumption.")

        if lookup_res["status"] != "matched" or lookup_res["cf"] is None:
            return {
                "status": "unavailable",
                "scarcity_footprint": None,
                "cf": None,
                "resolution": lookup_res["resolution"],
                "basin_id": lookup_res["basin_id"],
                "location": lookup_res["location"],
                "reason": lookup_res["reason"],
                "warnings": warnings,
            }

        cf_val = float(lookup_res["cf"]["value"])
        footprint_m3_eq = (litres / 1000.0) * cf_val
        out_status = "illustrative" if water_basis == "illustrative_demo" else "computed"

        return {
            "status": out_status,
            "scarcity_footprint": {
                "value_m3_world_eq": round(footprint_m3_eq, 6),
                "formula": "(litres / 1000) x CF",
            },
            "cf": lookup_res["cf"],
            "resolution": lookup_res["resolution"],
            "basin_id": lookup_res["basin_id"],
            "location": lookup_res["location"],
            "reason": None,
            "warnings": warnings,
        }
