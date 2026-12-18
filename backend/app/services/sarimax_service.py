"""SARIMAX benchmark (notebook section 11, Phase 3).

No leakage: parameters are estimated once on data ending BEFORE the scored block; at each origin the fitted model is
only *filtered* (`apply`, no refit) over the trailing window of observations up to that origin, then forecasts H hours.
Speed, sine and cosine each get their own SARIMAX with the same orders.
"""
from __future__ import annotations

import warnings
from typing import Callable

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from statsmodels.tsa.statespace.sarimax import SARIMAX

from app.core.metrics import Pred, score
from app.services.eval_data import EvalData

SARIMAX_GRID: dict[str, tuple[tuple[int, int, int], tuple[int, int, int, int]]] = {
    "(1,0,1) none": ((1, 0, 1), (0, 0, 0, 0)),
    "(2,0,1) none": ((2, 0, 1), (0, 0, 0, 0)),
    "(1,0,0)x(1,0,0,12)": ((1, 0, 0), (1, 0, 0, 12)),
    "(1,0,1)x(1,0,0,12)": ((1, 0, 1), (1, 0, 0, 12)),
    "(1,0,0)x(1,0,0,24)": ((1, 0, 0), (1, 0, 0, 24)),
    "(2,0,1)x(1,0,0,24)": ((2, 0, 1), (1, 0, 0, 24)),
    "(1,0,1)x(1,0,0,24)": ((1, 0, 1), (1, 0, 0, 24)),
    "(1,0,1)x(1,0,1,24) [orig]": ((1, 0, 1), (1, 0, 1, 24)),
}


def sarimax_fit(series: np.ndarray, cfg):
    order, seas = cfg
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = SARIMAX(series, order=order, seasonal_order=seas, trend="c",
                    enforce_stationarity=False, enforce_invertibility=False)
        return m.fit(disp=False, maxiter=80)


def sarimax_roll(fitted, arr: np.ndarray, origins: np.ndarray, filter_days: int, H: int) -> np.ndarray:
    W = filter_days * 24
    out = np.empty((len(origins), H))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for i, o in enumerate(origins):
            seg = arr[max(0, o - W + 1): o + 1]                  # only observations up to and including the origin
            out[i] = fitted.apply(seg, refit=False).forecast(H)
    return out


def _fit_and_roll(arr, cfg, fit_end, origins, fit_days, filter_days, H) -> np.ndarray:
    """Estimate parameters on the window ending at `fit_end` (exclusive), then roll over `origins`. Takes plain arrays only,
    so it can run in a worker process without shipping the whole EvalData."""
    fit_seg = pd.Series(arr[max(0, fit_end - fit_days * 24): fit_end]).interpolate(limit_direction="both").to_numpy()
    return sarimax_roll(sarimax_fit(fit_seg, cfg), arr, origins, filter_days, H)


def _jobs(ed: EvalData, cfg, fit_end: int, origins: np.ndarray, targets) -> list[tuple]:
    return [(ed.arrays[k], cfg, fit_end, origins, ed.cfg.sarimax_fit_days, ed.cfg.sarimax_filter_days, ed.H) for k in targets]


def _run(ed: EvalData, jobs: list[tuple]):
    """Results of `jobs`, in order. Aditya: every (config, target) fit+roll is independent and SARIMAX is single-threaded, so with
    cfg.workers > 1 they run in separate processes (statsmodels is deterministic, so results equal the serial ones)."""
    if ed.cfg.workers <= 1 or len(jobs) == 1:
        return (_fit_and_roll(*j) for j in jobs)                  # lazy, so the caller's progress updates stay per config
    return iter(Parallel(n_jobs=min(ed.cfg.workers, len(jobs)), return_as="generator")(delayed(_fit_and_roll)(*j) for j in jobs))


def _clip(out: Pred) -> Pred:
    if "ws" in out:
        out["ws"] = np.clip(out["ws"], 0, None)
    if "sin" in out:
        out["sin"], out["cos"] = np.clip(out["sin"], -1, 1), np.clip(out["cos"], -1, 1)
    return out


def sarimax_predict(ed: EvalData, cfg, fit_end: int, origins: np.ndarray, targets=("ws", "sin", "cos")) -> Pred:
    """Estimate parameters on the window ending at `fit_end` (exclusive), then roll over `origins`."""
    return _clip(dict(zip(targets, _run(ed, _jobs(ed, cfg, fit_end, origins, targets)))))


class SarimaxTuning:
    def __init__(self, table: pd.DataFrame, best_speed: str, best_dir: str, val_pred: Pred, grid):
        self.table, self.best_speed, self.best_dir, self.val_pred, self.grid = table, best_speed, best_dir, val_pred, grid


def tune_sarimax(ed: EvalData, grid=None, progress: Callable[[str, float], None] | None = None) -> SarimaxTuning:
    """Score every config on the validation block (parameters fitted on data ending at val_start)."""
    grid = grid or SARIMAX_GRID
    targets = ("ws", "sin", "cos")
    results = _run(ed, [j for cfg in grid.values() for j in _jobs(ed, cfg, ed.val_start, ed.val_origins, targets)])
    rows, preds = [], {}
    for i, (name, cfg) in enumerate(grid.items()):
        p = _clip(dict(zip(targets, (next(results) for _ in targets))))
        s = score(ed, p, ed.val_origins)
        preds[name] = p
        rows.append({"config": name, "val_speed_RMSE": s.speed_RMSE.mean(), "val_speed_MAE": s.speed_MAE.mean(),
                     "val_dir_CMAE_fast": s.dir_CMAE_fast.mean()})
        if progress:
            progress(f"SARIMAX tuning: {name}", (i + 1) / len(grid))
    table = pd.DataFrame(rows).set_index("config")
    best_speed, best_dir = table.val_speed_RMSE.idxmin(), table.val_dir_CMAE_fast.idxmin()
    val_pred = {"ws": preds[best_speed]["ws"], "sin": preds[best_dir]["sin"], "cos": preds[best_dir]["cos"]}
    return SarimaxTuning(table, best_speed, best_dir, val_pred, grid)


def backtest_sarimax(ed: EvalData, tuning: SarimaxTuning) -> Pred:
    """Held-out block: parameters fitted on data ending at test_start only."""
    jobs = (_jobs(ed, tuning.grid[tuning.best_speed], ed.test_start, ed.test_origins, ("ws",))
            + _jobs(ed, tuning.grid[tuning.best_dir], ed.test_start, ed.test_origins, ("sin", "cos")))
    ws, sn, cs = _run(ed, jobs)
    return _clip({"ws": ws, "sin": sn, "cos": cs})
