"""Faza 7: završna evaluacija na test skupu i uparen bootstrap za razliku u glavnoj metrici."""
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score


def paired_bootstrap(y, p_a, p_b, groups=None, n_boot=1000, seed=42, metric=average_precision_score):
    """Uparen bootstrap razlike metric(a) - metric(b) nad ISTIM test primerima.

    U svakom ponavljanju izvlači se uzorak sa ponavljanjem i oba modela se ocenjuju na istom uzorku.
    groups=None -> izvlače se pojedinačni redovi;
    groups=niz   -> izvlače se cele grupe (npr. blokovi grada sa svim svojim satima), jer redovi iste grupe nisu nezavisni.
    Vraća niz od n_boot razlika.
    """
    y, p_a, p_b = (np.asarray(v) for v in (y, p_a, p_b))
    rng = np.random.default_rng(seed)
    if groups is None:
        rows_of = None
        n = len(y)
    else:
        codes, uniques = pd.factorize(np.asarray(groups))
        order = np.argsort(codes, kind="stable")
        rows_of = np.split(order, np.cumsum(np.bincount(codes))[:-1])  # redovi svake grupe
        n = len(uniques)
    diffs = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.integers(0, n, n)
        idx = pick if rows_of is None else np.concatenate([rows_of[g] for g in pick])
        diffs[b] = metric(y[idx], p_a[idx]) - metric(y[idx], p_b[idx])
    return diffs


def bootstrap_summary(diffs, observed, alpha=0.05):
    """Posmatrana razlika, percentilni (1 - alpha) interval poverenja i udeo ponavljanja u kojima razlika nije > 0."""
    lo, hi = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return {"razlika": observed, "95% CI donja": lo, "95% CI gornja": hi,
            "širina CI": hi - lo, "udeo razlika ≤ 0": float(np.mean(diffs <= 0))}
