"""
Shared statistical helpers for VN-DARU portal bundle and automated weekly summary.
Guarantees a single mathematical source of truth for single-week and 13-week pooled
Jeffreys 95% posterior intervals across static HTML, JSON bundles, and PDF/HTML reports.
"""

import numpy as np
import pandas as pd
from scipy.stats import gamma as sp_gamma


def jeffreys_bounds_scaled(y_cnt: float, denom: float, mu_per10k: float) -> tuple[float, float]:
    """Exact Bayesian posterior 95% interval under Gamma(Y + 0.5, 1) prior, scaled to Mean = 100."""
    y = max(0.0, float(y_cnt))
    lo_c = 0.0 if y == 0.0 else float(sp_gamma.ppf(0.025, y + 0.5, scale=1.0))
    hi_c = float(sp_gamma.ppf(0.975, y + 0.5, scale=1.0))
    mult = 100.0 * (10000.0 / max(float(denom), 1.0)) / max(float(mu_per10k), 1e-6)
    return round(lo_c * mult, 2), round(hi_c * mult, 2)


def active_series_vec(wk: pd.DataFrame) -> np.ndarray:
    obs = wk["VN_DARU"].values.astype(float)
    rt = wk["VN_DARU_Realtime_OneSided"].values.astype(float) if "VN_DARU_Realtime_OneSided" in wk.columns else obs
    return np.where(np.isnan(obs), rt, obs)


def compute_13w_summary(wk: pd.DataFrame, mu_per10k: float) -> dict:
    """Computes trailing 13-week mean, article counts, and pooled 13-week Jeffreys 95% interval."""
    u_vec = active_series_vec(wk)
    dara_vec = wk["VN_DARA"].astype(float).values
    idx_last = len(wk) - 1
    w13 = wk.iloc[max(0, idx_last - 12):idx_last + 1]
    ma13_u = round(float(np.nanmean(u_vec[max(0, idx_last - 12):idx_last + 1])), 2)
    ma13_dara = round(float(np.nanmean(dara_vec[max(0, idx_last - 12):idx_last + 1])), 2)
    n_daru_13w = int(round(float(w13["n_daru_stories"].sum())))
    n_dara_13w = int(round(float(w13["n_dara_stories"].sum())))
    denom_13w_sum = float(w13["tot_10papers_stab"].fillna(w13["tot_10papers_onesided"]).sum())
    ci13_lo, ci13_hi = jeffreys_bounds_scaled(n_daru_13w, denom_13w_sum, mu_per10k)
    return {
        "ma13_daru": ma13_u,
        "ma13_dara": ma13_dara,
        "n_daru_13w": n_daru_13w,
        "n_dara_13w": n_dara_13w,
        "denom_13w_sum": round(denom_13w_sum, 1),
        "ci13_lo": ci13_lo,
        "ci13_hi": ci13_hi,
    }
