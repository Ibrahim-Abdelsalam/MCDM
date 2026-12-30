"""Synthetic Data Generator & Full Workbook Preview router.

Exposes endpoints to generate the deterministic MCDM platform workbook,
preview and filter every sheet, export the workbook as Excel (.xlsx) or CSV,
and load a generated year/entity scenario into the active MCDM pipeline.
"""

from __future__ import annotations

import io
import tempfile
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.company_manager import CompanyManager
from app.core.data_generator import (
    AHP_ORDER,
    ALL_INDUSTRIES,
    DEFAULT_BUYERS,
    DEFAULT_INDUSTRY,
    DEFAULT_SUPPLIERS,
    DEFAULT_TFN_DELTA,
    EXPERT_INDUSTRIES,
    MAX_BUYERS,
    MAX_SUPPLIERS,
    MIN_ENTITIES,
    SHEET_ORDER,
    YEARS,
    generate_sheets,
    workbook_filename,
    write_workbook,
)
from app.core.fuzzy_ahp import average_expert_weights
from app.core.workbook_inputs import expert_matrix, with_judgments
from backend.schemas import JUDGMENT_EDITS_FIELD, GeneratedScenario, JudgmentEdit

router = APIRouter(prefix="/api/generator", tags=["Generator"])

# In-memory cache of generated workbooks keyed by (seed, tfn_delta, n_suppliers, n_buyers, market_industry)
_WORKBOOK_CACHE: dict[tuple[int, float, int, int, str], dict[str, pd.DataFrame]] = {}
_MAX_CACHE_SIZE = 6

SHEET_METADATA: dict[str, dict[str, str]] = {
    "Criteria": {
        "category": "Entities & Criteria",
        "description": "Canonical evaluation criteria for Suppliers (9) and Buyers (9), optimization direction, and qualification gates (< 4.0).",
    },
    "Suppliers": {
        "category": "Entities & Criteria",
        "description": "Master directory of {suppliers} industrial supplier entities with industry, country, company size, and lifecycle status.",
    },
    "Buyers": {
        "category": "Entities & Criteria",
        "description": "Master directory of {buyers} enterprise buyer entities with industry, country, company size, and lifecycle status.",
    },
    "Supplier_Ratings": {
        "category": "Ratings & Qualification",
        "description": "Multi-year (2018–2023) raw criterion scores (1.0–10.0) and qualification gate evaluations across all {suppliers} suppliers.",
    },
    "Buyer_Ratings": {
        "category": "Ratings & Qualification",
        "description": "Multi-year (2018–2023) raw criterion scores (1.0–10.0) and qualification gate evaluations across all {buyers} buyers.",
    },
    "Qualification": {
        "category": "Ratings & Qualification",
        "description": "Annual qualification gate summary (is_qualified) per entity across 2018–2023 based on mandatory gate thresholds.",
    },
    "Events_Log": {
        "category": "Ratings & Qualification",
        "description": "Exogenous positive and negative shock events (2018–2023) with impact magnitudes and affected criteria.",
    },
    "Experts": {
        "category": "Expert Panel & AHP",
        "description": "Panel of {experts} experts, 5 per company. A buyer's experts judge the suppliers and a supplier's experts judge the buyers.",
    },
    "AHP_Pairwise": {
        "category": "Expert Panel & AHP",
        "description": "Crisp Saaty scale (1/9 to 9) pairwise criterion judgments for every expert and evaluation year.",
    },
    "AHP_Pairwise_Fuzzy": {
        "category": "Expert Panel & AHP",
        "description": "Triangular Fuzzy Number (l, m, u) pairwise criterion judgments derived from AHP_Pairwise and Config!tfn_delta.",
    },
    "AHP_Weights": {
        "category": "Expert Panel & AHP",
        "description": "Principal eigenvector criterion weights computed per expert and evaluation year.",
    },
    "AHP_Weights_Avg": {
        "category": "Expert Panel & AHP",
        "description": "Each company's own criterion weights per year: the average of its 5 experts' AHP weights.",
    },
    "AHP_Consistency": {
        "category": "Expert Panel & AHP",
        "description": "Eigenvalue consistency metrics (lambda_max, CI, RI, CR <= 0.10) for each expert's pairwise matrix.",
    },
    "Config": {
        "category": "Configuration",
        "description": "Reproducibility settings embedded in the workbook: tfn_delta, seed, company numbers and industry.",
    },
    "DEMATEL_Direct": {
        "category": "DEMATEL & Fuzzy TOPSIS",
        "description": "Direct-influence ratings (0–4: No influence to Very high) between criteria pairs across experts and years.",
    },
    "Fuzzy_TOPSIS_Scale": {
        "category": "DEMATEL & Fuzzy TOPSIS",
        "description": "5-level linguistic Triangular Fuzzy Number rating scale (Very Low to Very High) for alternative evaluations.",
    },
    "Fuzzy_TOPSIS_Ratings": {
        "category": "DEMATEL & Fuzzy TOPSIS",
        "description": "Linguistic and Triangular Fuzzy Number (l, m, u) ratings that each company's own experts give every qualified company on the other side.",
    },
    "Terminated_Pairs": {
        "category": "Ratings & Qualification",
        "description": "Buyer-supplier pairs whose relationship ended, with the year it ended. They are not matched again from that year on.",
    },
}

FILTERABLE_CANDIDATES = (
    "company_id",
    "entity_type",
    "year",
    "industry",
    "country",
    "company_size",
    "active_status",
    "gate_status",
    "is_qualified",
    "event_type",
    "expert_id",
    "entity_id",
    "criterion",
    "criterion_i",
    "criterion_j",
    "linguistic_rating",
)


def _get_cached_sheets(
    seed: int = 42,
    tfn_delta: float = DEFAULT_TFN_DELTA,
    n_suppliers: int = DEFAULT_SUPPLIERS,
    n_buyers: int = DEFAULT_BUYERS,
    market_industry: str = DEFAULT_INDUSTRY,
) -> dict[str, pd.DataFrame]:
    """Return cached generated sheets for these settings, generating if needed. Settings the generator refuses give a 422."""
    norm_delta = int(tfn_delta) if float(tfn_delta).is_integer() else float(tfn_delta)
    key = (int(seed), float(norm_delta), int(n_suppliers), int(n_buyers), market_industry)
    if key not in _WORKBOOK_CACHE:
        try:
            sheets = generate_sheets(
                seed=int(seed), tfn_delta=norm_delta, n_suppliers=int(n_suppliers), n_buyers=int(n_buyers), industry=market_industry
            )
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        if len(_WORKBOOK_CACHE) >= _MAX_CACHE_SIZE:
            oldest_key = next(iter(_WORKBOOK_CACHE))
            del _WORKBOOK_CACHE[oldest_key]
        _WORKBOOK_CACHE[key] = sheets
    return _WORKBOOK_CACHE[key]


def _sheet_meta(sheet_name: str, sheets: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Category and description of a sheet, with the company and relationship numbers of this workbook."""
    meta = SHEET_METADATA.get(sheet_name, {"category": "Data", "description": sheet_name})
    numbers = {"suppliers": len(sheets["Suppliers"]), "buyers": len(sheets["Buyers"]), "experts": len(sheets["Experts"])}
    return {"category": meta["category"], "description": meta["description"].format(**numbers)}


def scenario_industries(sheets: dict[str, pd.DataFrame]) -> list[str]:
    """Industries with both suppliers and buyers: only there does each side have experts who judge the other."""
    present = set(sheets["Suppliers"]["industry"]) & set(sheets["Buyers"]["industry"])
    return [name for name in EXPERT_INDUSTRIES if name in present]


def scenario_ratings(scenario: GeneratedScenario | None, scores_df: pd.DataFrame, criteria: list[str]) -> pd.DataFrame | None:
    """The workbook's expert ratings of the companies in scores_df, or None when the matrix is not from a workbook.

    The matrix must still hold the workbook's scores: ratings of other scores would not belong to it.
    """
    if scenario is None:
        return None
    sheets = _get_cached_sheets(**scenario.workbook())
    given = scores_df.set_index("ID")[criteria]
    ratings = sheets["Supplier_Ratings" if scenario.entity_type == "supplier" else "Buyer_Ratings"]
    raw = ratings[(ratings["year"] == scenario.year) & ratings["entity_id"].isin(given.index)]
    raw = raw.pivot(index="entity_id", columns="criterion", values="raw_value").reindex(index=given.index, columns=criteria)
    if not np.allclose(raw.to_numpy(dtype=float), given.to_numpy(dtype=float), atol=1e-9):
        raise HTTPException(status_code=422, detail="The decision matrix differs from the generated scenario it names, so its expert ratings do not apply.")
    rows = expert_ratings(sheets, set(given.index), scenario.year)
    if scenario.judge_company_id is not None:
        rows = rows[rows["company_id"] == scenario.judge_company_id]
        if rows.empty:
            raise HTTPException(status_code=422, detail=f"{scenario.judge_company_id} did not rate these companies in {scenario.year}.")
    return rows


def edited_sheets(sheets: dict[str, pd.DataFrame], edits: list[JudgmentEdit]) -> dict[str, pd.DataFrame]:
    """The sheets with the edited judgments; an edit that does not fit gives a 422."""
    try:
        return with_judgments(sheets, {(e.expert_id, e.year): np.array(e.matrix, dtype=float) for e in edits})
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def expert_ratings(sheets: dict[str, pd.DataFrame], ids: set[str], year: int) -> pd.DataFrame:
    """Rows of Fuzzy_TOPSIS_Ratings for these companies and year, with each expert's company and role."""
    rows = sheets["Fuzzy_TOPSIS_Ratings"]
    rows = rows[(rows["year"] == year) & rows["entity_id"].isin(ids)]
    return rows.merge(sheets["Experts"][["expert_id", "company_id", "role"]], on="expert_id")


def _clean_val(val: Any) -> Any:
    """Convert numpy/pandas scalars and NaNs into plain JSON-serializable values."""
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        if np.isnan(val) or np.isinf(val):
            return None
        return float(val)
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if pd.isna(val):
        return None
    return val


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert DataFrame rows into clean JSON-serializable dicts."""
    records: list[dict[str, Any]] = []
    cols = list(df.columns)
    for row in df.itertuples(index=False, name=None):
        records.append({cols[i]: _clean_val(v) for i, v in enumerate(row)})
    return records


def _compute_column_stats(df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Compute lightweight summary stats per column for the sheet preview header."""
    stats: dict[str, dict[str, Any]] = {}
    for col in df.columns:
        series = df[col]
        non_null = int(series.notna().sum())
        if pd.api.types.is_bool_dtype(series):
            true_cnt = int(series.sum())
            stats[col] = {
                "type": "boolean",
                "non_null": non_null,
                "true_count": true_cnt,
                "false_count": non_null - true_cnt,
            }
        elif pd.api.types.is_numeric_dtype(series) and col != "year":
            clean = series.dropna()
            stats[col] = {
                "type": "numeric",
                "non_null": non_null,
                "min": round(float(clean.min()), 4) if len(clean) > 0 else None,
                "max": round(float(clean.max()), 4) if len(clean) > 0 else None,
                "mean": round(float(clean.mean()), 4) if len(clean) > 0 else None,
            }
        else:
            distinct = int(series.nunique(dropna=True))
            stats[col] = {
                "type": "categorical",
                "non_null": non_null,
                "distinct": distinct,
            }
    return stats


def _extract_filter_options(df: pd.DataFrame) -> dict[str, list[Any]]:
    """Return distinct values for filterable columns with reasonable cardinality."""
    options: dict[str, list[Any]] = {}
    for col in FILTERABLE_CANDIDATES:
        if col in df.columns:
            unique_vals = df[col].dropna().unique().tolist()
            if 1 < len(unique_vals) <= 120:
                cleaned = [_clean_val(v) for v in unique_vals]
                try:
                    cleaned = sorted(cleaned)
                except TypeError:
                    pass
                options[col] = cleaned
    return options


class GenerateWorkbookRequest(BaseModel):
    seed: int = Field(42, ge=0, description="Deterministic random seed")
    tfn_delta: float = Field(DEFAULT_TFN_DELTA, ge=0.0, le=8.0, description="TFN spread parameter written to Config")
    n_suppliers: int = Field(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS, description="Number of suppliers to generate")
    n_buyers: int = Field(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS, description="Number of buyers to generate")
    market_industry: str = Field(DEFAULT_INDUSTRY, description="Industry of every company, or 'All industries'")
    initial_sheet: str = Field("Criteria", description="Initial sheet to include rows for")
    page_size: int = Field(100, ge=10, le=5000, description="Initial page size")


class LoadIntoPipelineRequest(BaseModel):
    seed: int = Field(42, ge=0, description="Deterministic random seed")
    tfn_delta: float = Field(DEFAULT_TFN_DELTA, ge=0.0, le=8.0, description="TFN spread parameter")
    n_suppliers: int = Field(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS, description="Number of suppliers in the workbook")
    n_buyers: int = Field(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS, description="Number of buyers in the workbook")
    market_industry: str = Field(DEFAULT_INDUSTRY, description="Industry of every company in the workbook, or 'All industries'")
    entity_type: Literal["supplier", "buyer"] = Field("supplier", description="Target entity pool")
    year: int = Field(2023, ge=2018, le=2023, description="Evaluation year (2018-2023)")
    industry: str | None = Field(
        None, description="Industry to rank, judged by the experts of its companies on the other side; the first industry when omitted"
    )
    count: int | None = Field(None, ge=2, le=MAX_SUPPLIERS, description="Load only the first entities by ID; all of them when omitted")
    qualified_only: bool = Field(True, description="Filter out entities that failed a mandatory qualification gate in the selected year")
    persist_companies: bool = Field(False, description="Persist loaded entities to the disk repository")
    judge_company_id: str | None = Field(
        None, description="Use only this company's own five experts; the experts of every company on the other side when omitted"
    )
    judgment_edits: list[JudgmentEdit] = JUDGMENT_EDITS_FIELD


@router.get("/workbook")
def get_generated_workbook_overview(
    seed: int = Query(42, ge=0, description="Random seed"),
    tfn_delta: float = Query(DEFAULT_TFN_DELTA, ge=0.0, le=8.0, description="TFN spread delta"),
    initial_sheet: str = Query("Criteria", description="Initial sheet to preview"),
    page_size: int = Query(100, ge=10, le=5000, description="Rows per page"),
    n_suppliers: int = Query(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS, description="Number of suppliers"),
    n_buyers: int = Query(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS, description="Number of buyers"),
    market_industry: str = Query(DEFAULT_INDUSTRY, description="Industry of every company, or 'All industries'"),
) -> dict[str, Any]:
    """Generate (or fetch from cache) the full workbook and return metadata + initial sheet preview."""
    sheets = _get_cached_sheets(seed=seed, tfn_delta=tfn_delta, n_suppliers=n_suppliers, n_buyers=n_buyers, market_industry=market_industry)

    sheet_summaries: list[dict[str, Any]] = []
    total_rows = 0
    for name in SHEET_ORDER:
        df = sheets[name]
        rows_cnt = len(df)
        total_rows += rows_cnt
        meta = _sheet_meta(name, sheets)
        sheet_summaries.append(
            {
                "name": name,
                "category": meta["category"],
                "description": meta["description"],
                "row_count": rows_cnt,
                "col_count": len(df.columns),
                "columns": list(df.columns),
            }
        )

    qual = sheets["Qualification"]
    qual_2023 = qual[qual["year"] == 2023]
    sup_qual_2023 = qual_2023[qual_2023["entity_id"].str.startswith("SUP")]
    buy_qual_2023 = qual_2023[qual_2023["entity_id"].str.startswith("BUY")]
    consistency = sheets["AHP_Consistency"]

    overview = {
        "seed": int(seed),
        "tfn_delta": int(tfn_delta) if float(tfn_delta).is_integer() else float(tfn_delta),
        "total_sheets": len(SHEET_ORDER),
        "total_rows": total_rows,
        "years": YEARS,
        "supplier_count": len(sheets["Suppliers"]),
        "buyer_count": len(sheets["Buyers"]),
        "size_limits": {
            "min": MIN_ENTITIES,
            "max_suppliers": MAX_SUPPLIERS,
            "max_buyers": MAX_BUYERS,
            "default_suppliers": DEFAULT_SUPPLIERS,
            "default_buyers": DEFAULT_BUYERS,
            "default_industry": DEFAULT_INDUSTRY,
        },
        "market_industry": market_industry,
        "market_industries": [*EXPERT_INDUSTRIES, ALL_INDUSTRIES],
        "expert_count": len(sheets["Experts"]),
        "event_count": len(sheets["Events_Log"]),
        "mean_expert_cr": round(float(consistency["CR"].mean()), 4),
        "max_expert_cr": round(float(consistency["CR"].max()), 4),
        "qualified_suppliers_2023": int(sup_qual_2023["is_qualified"].sum()),
        "total_active_suppliers_2023": len(sup_qual_2023),
        "qualified_buyers_2023": int(buy_qual_2023["is_qualified"].sum()),
        "total_active_buyers_2023": len(buy_qual_2023),
        "expert_industries": scenario_industries(sheets),
    }

    target_sheet = initial_sheet if initial_sheet in sheets else SHEET_ORDER[0]
    initial_preview = get_sheet_preview(
        sheet_name=target_sheet,
        seed=seed,
        tfn_delta=tfn_delta,
        n_suppliers=n_suppliers,
        n_buyers=n_buyers,
        market_industry=market_industry,
        page=1,
        page_size=page_size,
        search="",
        sort_by=None,
        sort_dir="asc",
        year=None,
        entity_type=None,
        expert_id=None,
        entity_id=None,
        criterion=None,
    )

    return {
        "overview": overview,
        "sheets": sheet_summaries,
        "initial_preview": initial_preview,
    }


@router.post("/generate")
def generate_workbook_endpoint(payload: GenerateWorkbookRequest) -> dict[str, Any]:
    """Generate the full workbook for a given seed and tfn_delta."""
    return get_generated_workbook_overview(
        seed=payload.seed,
        tfn_delta=payload.tfn_delta,
        initial_sheet=payload.initial_sheet,
        page_size=payload.page_size,
        n_suppliers=payload.n_suppliers,
        n_buyers=payload.n_buyers,
        market_industry=payload.market_industry,
    )


@router.get("/sheet/{sheet_name}")
def get_sheet_preview(
    sheet_name: str,
    seed: int = Query(42, ge=0),
    tfn_delta: float = Query(DEFAULT_TFN_DELTA, ge=0.0, le=8.0),
    n_suppliers: int = Query(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS, description="Number of suppliers"),
    n_buyers: int = Query(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS, description="Number of buyers"),
    market_industry: str = Query(DEFAULT_INDUSTRY, description="Industry of every company, or 'All industries'"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=10, le=5000),
    search: str = Query("", description="Case-insensitive substring search across all columns"),
    sort_by: str | None = Query(None, description="Column name to sort by"),
    sort_dir: Literal["asc", "desc"] = Query("asc", description="Sort direction"),
    year: int | None = Query(None, description="Optional filter on year column"),
    entity_type: str | None = Query(None, description="Optional filter on entity_type column"),
    expert_id: str | None = Query(None, description="Optional filter on expert_id column"),
    entity_id: str | None = Query(None, description="Optional filter on entity_id column"),
    criterion: str | None = Query(None, description="Optional filter on criterion or criterion_i column"),
) -> dict[str, Any]:
    """Return paginated, filtered, and sorted rows + column statistics for any sheet."""
    sheets = _get_cached_sheets(seed=seed, tfn_delta=tfn_delta, n_suppliers=n_suppliers, n_buyers=n_buyers, market_industry=market_industry)
    if sheet_name not in sheets:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown sheet '{sheet_name}'. Valid sheets: {', '.join(SHEET_ORDER)}",
        )

    full_df = sheets[sheet_name]
    total_rows = len(full_df)
    filter_options = _extract_filter_options(full_df)

    df = full_df

    # Apply exact column filters when present
    if year is not None and "year" in df.columns:
        df = df[df["year"] == year]
    if entity_type and "entity_type" in df.columns:
        df = df[df["entity_type"].astype(str).str.lower() == entity_type.lower()]
    if expert_id and "expert_id" in df.columns:
        df = df[df["expert_id"] == expert_id]
    if entity_id and "entity_id" in df.columns:
        df = df[df["entity_id"] == entity_id]
    if criterion:
        if "criterion" in df.columns:
            df = df[df["criterion"] == criterion]
        elif "criterion_i" in df.columns:
            df = df[(df["criterion_i"] == criterion) | (df["criterion_j"] == criterion)]

    # Apply free-text substring search across all columns
    q = search.strip() if isinstance(search, str) else ""
    if q:
        mask = pd.Series(False, index=df.index)
        for col in df.columns:
            mask = mask | df[col].astype(str).str.contains(q, case=False, na=False, regex=False)
        df = df[mask]

    filtered_rows = len(df)
    column_stats = _compute_column_stats(df)

    # Apply sorting
    if sort_by and sort_by in df.columns:
        df = df.sort_values(by=sort_by, ascending=(sort_dir == "asc"), kind="mergesort", na_position="last")

    # Pagination
    total_pages = max(1, (filtered_rows + page_size - 1) // page_size)
    safe_page = min(max(1, page), total_pages)
    start_idx = (safe_page - 1) * page_size
    end_idx = start_idx + page_size
    page_df = df.iloc[start_idx:end_idx]

    meta = _sheet_meta(sheet_name, sheets)

    return {
        "sheet_name": sheet_name,
        "category": meta["category"],
        "description": meta["description"],
        "seed": int(seed),
        "tfn_delta": int(tfn_delta) if float(tfn_delta).is_integer() else float(tfn_delta),
        "total_rows": total_rows,
        "filtered_rows": filtered_rows,
        "page": safe_page,
        "page_size": page_size,
        "total_pages": total_pages,
        "columns": list(full_df.columns),
        "column_stats": column_stats,
        "filter_options": filter_options,
        "rows": _df_to_records(page_df),
    }


@router.get("/export-xlsx")
def export_generated_workbook_xlsx(
    seed: int = Query(42, ge=0),
    tfn_delta: float = Query(DEFAULT_TFN_DELTA, ge=0.0, le=8.0),
    n_suppliers: int = Query(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS, description="Number of suppliers"),
    n_buyers: int = Query(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS, description="Number of buyers"),
    market_industry: str = Query(DEFAULT_INDUSTRY, description="Industry of every company, or 'All industries'"),
) -> Response:
    """Download the complete generated workbook as a byte-identical .xlsx file."""
    sheets = _get_cached_sheets(seed=seed, tfn_delta=tfn_delta, n_suppliers=n_suppliers, n_buyers=n_buyers, market_industry=market_industry)
    filename = workbook_filename(seed, n_suppliers, n_buyers, market_industry)
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = Path(tmp_dir) / filename
        write_workbook(sheets, out_path)
        content = out_path.read_bytes()

    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export-csv/{sheet_name}")
def export_sheet_csv(
    sheet_name: str,
    seed: int = Query(42, ge=0),
    tfn_delta: float = Query(DEFAULT_TFN_DELTA, ge=0.0, le=8.0),
    n_suppliers: int = Query(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS, description="Number of suppliers"),
    n_buyers: int = Query(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS, description="Number of buyers"),
    market_industry: str = Query(DEFAULT_INDUSTRY, description="Industry of every company, or 'All industries'"),
) -> Response:
    """Download a single sheet from the generated workbook as a CSV file."""
    sheets = _get_cached_sheets(seed=seed, tfn_delta=tfn_delta, n_suppliers=n_suppliers, n_buyers=n_buyers, market_industry=market_industry)
    if sheet_name not in sheets:
        raise HTTPException(status_code=404, detail=f"Sheet '{sheet_name}' not found.")

    buf = io.StringIO()
    sheets[sheet_name].to_csv(buf, index=False)
    filename = f"{sheet_name}_{workbook_filename(seed, n_suppliers, n_buyers, market_industry)[len('syn_data_'):-len('.xlsx')]}.csv"
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/load-into-pipeline")
def load_generated_scenario_into_pipeline(payload: LoadIntoPipelineRequest) -> dict[str, Any]:
    """Extract a complete MCDM scenario for (entity_type, year) from the generated workbook.

    Combines:
    - Canonical criteria and benefit/cost directions from Criteria sheet
    - Decision matrix (raw_value) from Supplier_Ratings / Buyer_Ratings and Qualification sheet
    - Judgments and weights of every expert who judges this side: the experts of all companies across the market
    - The market average of their AHP and Fuzzy AHP weights, in which every company counts the same; or, with
      judge_company_id, that company's own experts and weights only
    - DEMATEL direct-influence matrix (average of the same experts, rounded to the integer 0-4 scale)
    """
    sheets = _get_cached_sheets(
        seed=payload.seed,
        tfn_delta=payload.tfn_delta,
        n_suppliers=payload.n_suppliers,
        n_buyers=payload.n_buyers,
        market_industry=payload.market_industry,
    )
    sheets = edited_sheets(sheets, payload.judgment_edits)
    entity = payload.entity_type
    year = payload.year
    crits_order = AHP_ORDER[entity]

    # 1. Criteria definitions in AHP_ORDER
    crit_sheet = sheets["Criteria"]
    crit_sub = crit_sheet[crit_sheet["entity_type"] == entity].set_index("criterion")
    criteria_defs: list[dict[str, str]] = []
    for c_name in crits_order:
        direction_raw = str(crit_sub.loc[c_name, "direction"]).lower()
        c_type = "cost" if "cost" in direction_raw else "benefit"
        criteria_defs.append({"name": c_name, "type": c_type})

    # 2. Qualification & Ratings -> Alternatives Decision Matrix, for the scenario's industry only:
    # companies deal with their own industry, as in the workbook's Fuzzy_TOPSIS_Ratings
    industries = scenario_industries(sheets)
    industry = payload.industry or (industries[0] if industries else "")
    if industry not in industries:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown industry '{industry}'. Industries with both suppliers and buyers in this workbook: {', '.join(industries) or 'none'}.",
        )
    companies = sheets["Suppliers" if entity == "supplier" else "Buyers"]
    industry_ids = set(companies.loc[companies["industry"] == industry, "entity_id"])
    qual_df = sheets["Qualification"]
    qual_year = qual_df[(qual_df["year"] == year) & (qual_df["entity_id"].isin(industry_ids))]
    qualified_ids = set(qual_year.loc[qual_year["is_qualified"], "entity_id"])
    unqualified_ids = sorted(qual_year.loc[~qual_year["is_qualified"], "entity_id"])

    ratings_df = sheets["Supplier_Ratings" if entity == "supplier" else "Buyer_Ratings"]
    ratings_year = ratings_df[ratings_df["year"] == year]
    if payload.qualified_only:
        ratings_year = ratings_year[ratings_year["entity_id"].isin(qualified_ids)]

    pivoted = (
        ratings_year.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reindex(columns=crits_order)
        .reset_index()
    )
    if len(pivoted) < 2:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Only {len(pivoted)} {industry} {entity}(s) passed every qualification gate in {year}; "
                "ranking needs at least 2. Choose another industry or year."
            ),
        )
    pivoted_sliced = pivoted if payload.count is None else pivoted.head(payload.count)

    alternatives: list[dict[str, Any]] = []
    manager = CompanyManager()
    for _, row in pivoted_sliced.iterrows():
        comp_id = str(row["entity_id"])
        scores = {c: round(float(row[c]), 2) for c in crits_order if pd.notna(row[c])}
        alternatives.append({"id": comp_id, "scores": scores})
        if payload.persist_companies:
            try:
                manager.add_company(entity, comp_id, scores)
            except Exception:
                pass

    # 3. The experts of every company across the market that operates in this year, each with their own crisp judgments as in
    # AHP_Pairwise. The weights are the market average; each company has 5 experts, so this is also the average of AHP_Weights_Avg.
    experts_df = sheets["Experts"]
    panel_df = experts_df[(experts_df["entity_type"] == entity) & (experts_df["industry"] == industry)].sort_values("expert_id")
    pw_df = sheets["AHP_Pairwise"]
    panel_df = panel_df[panel_df["expert_id"].isin(pw_df.loc[pw_df["year"] == year, "expert_id"])]
    judges = sorted(panel_df["company_id"].unique())
    if payload.judge_company_id is not None:
        if payload.judge_company_id not in judges:
            raise HTTPException(
                status_code=422, detail=f"{payload.judge_company_id} does not judge {industry} {entity}s in {year}. Companies that do: {', '.join(judges)}."
            )
        panel_df = panel_df[panel_df["company_id"] == payload.judge_company_id]
    expert_ids = list(panel_df["expert_id"])
    pw_year = pw_df[(pw_df["year"] == year) & (pw_df["expert_id"].isin(expert_ids))]
    sheet_weights = sheets["AHP_Weights"]
    sheet_weights = sheet_weights[(sheet_weights["year"] == year) & sheet_weights["expert_id"].isin(expert_ids)]
    scenario_id = str(pw_year["scenario_id"].iloc[0])

    idx_map = {c: i for i, c in enumerate(crits_order)}
    n_crits = len(crits_order)
    matrices = [expert_matrix(pw_year[pw_year["expert_id"] == e], crits_order) for e in expert_ids]
    panel_weights = average_expert_weights(matrices, crits_order, payload.tfn_delta)
    expert_panel: list[dict[str, Any]] = []
    for expert, mat, (ahp_res, fuzzy_res) in zip(panel_df.itertuples(index=False), matrices, panel_weights.experts):
        stored = sheet_weights[sheet_weights["expert_id"] == expert.expert_id].set_index("criterion")["ahp_weight"]
        expert_panel.append({
            "expert_id": expert.expert_id,
            "company_id": expert.company_id,
            "role": expert.role,
            "pairwise_matrix": [[round(float(mat[i, j]), 6) for j in range(n_crits)] for i in range(n_crits)],
            "ahp_weights": {c: float(stored[c]) for c in crits_order},
            "fuzzy_weights": {c: round(float(fuzzy_res.weights[c]), 6) for c in crits_order},
            "cr": round(float(ahp_res.cr), 4),
        })

    # The workbook's 4-decimal AHP weights average exactly to its AHP_Weights_Avg rows
    crisp_average = {c: round(float(np.mean([e["ahp_weights"][c] for e in expert_panel])), 6) for c in crits_order}
    fuzzy_average = {c: round(panel_weights.fuzzy_average[c], 6) for c in crits_order}

    # 4. DEMATEL Direct Matrix: panel average rounded to standard integer 0-4 scale
    dem_df = sheets["DEMATEL_Direct"]
    dem_year = dem_df[(dem_df["year"] == year) & (dem_df["expert_id"].isin(expert_ids))]
    dem_matrices: list[np.ndarray] = []
    for _, grp in dem_year.groupby("expert_id", sort=False):
        dmat = np.zeros((n_crits, n_crits), dtype=float)
        for r in grp.itertuples(index=False):
            i, j = idx_map[r.criterion_i], idx_map[r.criterion_j]
            dmat[i, j] = float(r.influence_value)
        dem_matrices.append(dmat)

    combined_dematel = np.mean(np.stack(dem_matrices, axis=0), axis=0) if dem_matrices else np.zeros((n_crits, n_crits))
    dematel_int = np.clip(np.rint(combined_dematel), 0, 4).astype(int)
    np.fill_diagonal(dematel_int, 0)
    panel_crs = [e["cr"] for e in expert_panel]

    return {
        "seed": payload.seed,
        "tfn_delta": payload.tfn_delta,
        "n_suppliers": payload.n_suppliers,
        "n_buyers": payload.n_buyers,
        "market_industry": payload.market_industry,
        "entity_type": entity,
        "year": year,
        "industry": industry,
        "scenario_id": scenario_id,
        "scenario": GeneratedScenario(**payload.model_dump(include=set(GeneratedScenario.model_fields))).model_dump(),
        "judges": judges,
        "criteria": criteria_defs,
        "alternatives": alternatives,
        "weights": fuzzy_average,
        "crisp_weights": crisp_average,
        "pairwise_matrix": expert_panel[0]["pairwise_matrix"],
        "expert_panel": expert_panel,
        "dematel_direct_matrix": [[int(dematel_int[i, j]) for j in range(n_crits)] for i in range(n_crits)],
        "summary": {
            "experts_in_panel": len(expert_panel),
            "individual_cr_mean": round(float(np.mean(panel_crs)), 4),
            "individual_cr_max": round(float(np.max(panel_crs)), 4),
            "loaded_alternatives": len(alternatives),
            "total_qualified_in_year": len(qualified_ids),
            "excluded_unqualified_ids": unqualified_ids,
        },
    }
