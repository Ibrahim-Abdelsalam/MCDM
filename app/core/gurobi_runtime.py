"""Managed Gurobi solver environment for downstream buyer-supplier matching MILPs.

Suppresses Gurobi banner output and ``gurobi.log`` clutter by default, validates
that ``gurobipy`` and a working license are available, and guarantees clean
resource disposal for every optimization call.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

from .exceptions import OptimizationSolverError

try:
    import gurobipy as gp
except ImportError:  # pragma: no cover - depends on local environment
    gp = None  # type: ignore[assignment]


@dataclass(frozen=True)
class GurobiStatus:
    """Snapshot of local Gurobi availability and license readiness."""

    available: bool
    version: tuple[int, int, int] | None
    licensed_full: bool
    error: str | None = None


def _require_gurobipy() -> Any:
    """Return the ``gurobipy`` module or raise a clear error if missing."""
    if gp is None:
        raise OptimizationSolverError(
            "gurobipy is not installed in the active Python environment. "
            "Install it with: /opt/anaconda3/bin/pip install -r requirements.txt"
        )
    return gp


@contextmanager
def gurobi_env(
    *,
    output_flag: int = 0,
    log_file: str = "",
    time_limit: float | None = None,
    mip_gap: float | None = None,
    threads: int | None = None,
) -> Iterator[Any]:
    """Yield a started, cleanly configured ``gurobipy.Env`` and dispose on exit.

    Setting ``output_flag=0`` and ``log_file=""`` before ``env.start()`` keeps
    console output quiet and prevents Gurobi from writing ``gurobi.log`` files
    into the working directory.
    """
    module = _require_gurobipy()
    if time_limit is not None and time_limit <= 0:
        raise ValueError(f"time_limit must be > 0 (got {time_limit}).")
    if mip_gap is not None and mip_gap < 0:
        raise ValueError(f"mip_gap must be >= 0 (got {mip_gap}).")
    if threads is not None and threads < 0:
        raise ValueError(f"threads must be >= 0 (got {threads}).")

    try:
        env = module.Env(empty=True)
    except module.GurobiError as exc:
        raise OptimizationSolverError(f"Failed to allocate Gurobi environment: {exc}") from exc

    try:
        env.setParam("OutputFlag", int(output_flag))
        env.setParam("LogFile", str(log_file))
        if time_limit is not None:
            env.setParam("TimeLimit", float(time_limit))
        if mip_gap is not None:
            env.setParam("MIPGap", float(mip_gap))
        if threads is not None:
            env.setParam("Threads", int(threads))
        env.start()
        yield env
    except module.GurobiError as exc:
        raise OptimizationSolverError(
            f"Gurobi runtime/license error: {exc}. Verify ~/gurobi.lic or GRB_LICENSE_FILE."
        ) from exc
    finally:
        env.dispose()


@contextmanager
def gurobi_model(
    name: str = "mcdm_matching",
    *,
    output_flag: int = 0,
    log_file: str = "",
    time_limit: float | None = None,
    mip_gap: float | None = None,
    threads: int | None = None,
) -> Iterator[tuple[Any, Any]]:
    """Yield ``(model, env)`` bound to a dedicated environment and dispose both on exit."""
    module = _require_gurobipy()
    with gurobi_env(
        output_flag=output_flag,
        log_file=log_file,
        time_limit=time_limit,
        mip_gap=mip_gap,
        threads=threads,
    ) as env:
        model = module.Model(name, env=env)
        try:
            yield model, env
        finally:
            model.dispose()


def check_gurobi_status(*, verify_large_model: bool = False) -> GurobiStatus:
    """Inspect whether Gurobi is installed, licensed, and (optionally) unrestricted.

    When ``verify_large_model=True``, solves a tiny 2,500-variable binary problem
    to confirm the active license exceeds Gurobi's 2,000-variable trial limit.
    """
    if gp is None:
        return GurobiStatus(
            available=False,
            version=None,
            licensed_full=False,
            error="gurobipy is not installed.",
        )

    raw_version = tuple(int(part) for part in gp.gurobi.version())
    version: tuple[int, int, int] = (raw_version[0], raw_version[1], raw_version[2])

    try:
        with gurobi_model("gurobi_health_check") as (model, _env):
            if verify_large_model:
                vars_x = model.addVars(2500, vtype=gp.GRB.BINARY, name="x")
                model.addConstr(gp.quicksum(vars_x[i] for i in range(2500)) <= 1, name="cap")
                model.setObjective(gp.quicksum(vars_x[i] for i in range(2500)), gp.GRB.MAXIMIZE)
                model.optimize()
                if model.Status != gp.GRB.OPTIMAL:
                    return GurobiStatus(
                        available=True,
                        version=version,
                        licensed_full=False,
                        error=f"Verification solve ended with unexpected status {model.Status}.",
                    )
    except OptimizationSolverError as exc:
        return GurobiStatus(
            available=True,
            version=version,
            licensed_full=False,
            error=str(exc),
        )

    return GurobiStatus(
        available=True,
        version=version,
        licensed_full=verify_large_model,
        error=None,
    )
