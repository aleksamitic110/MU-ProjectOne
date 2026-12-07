"""Faza 1.3: ciljna promenljiva `overload`.

Pragovi UČE iz podataka -> računaju se SAMO na trening skupu (posle podele u Fazi 2).
"""
from .config import NEXT_COLS, SERVICES


def compute_thresholds(train, q=0.9):
    """Prag po bloku grada za svaku uslugu: vrednost koju blok grada ne pređe u q (90%) sati trening perioda."""
    return train.groupby("CellID")[SERVICES].quantile(q)


def add_target(part, thresholds):
    """overload = 1 ako BAR JEDNA usluga (internet, SMS ili pozivi) u narednom satu pređe svoj prag."""
    part = part.copy()
    thr = thresholds.reindex(part["CellID"]).to_numpy()
    part["overload"] = (part[NEXT_COLS].to_numpy() > thr).any(axis=1).astype(int)
    return part
