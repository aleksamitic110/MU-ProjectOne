"""Faza 8: interpretacija modela i analiza grešaka."""
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import precision_recall_curve

from .config import NEXT_COLS, SERVICES


def model_inputs(pipe, X):
    """Ulaz poslednjeg koraka Pipeline-a (posle pripreme i, ako postoji, selekcije) i nazivi kolona."""
    head = pipe[:-1]
    return np.asarray(head.transform(X), dtype=float), list(head.get_feature_names_out())


def permutation_ap(pipe, X, y, n_repeats=5, seed=42):
    """Permutaciona važnost na nivou ulaza modela: pad AP kad se jedna kolona izmeša (ostale ostaju iste)."""
    Xt, names = model_inputs(pipe, X)
    if hasattr(pipe[-1], "feature_names_in_"):    # model je učen sa nazivima kolona → isti oblik ulaza
        Xt = pd.DataFrame(Xt, columns=names)
    r = permutation_importance(pipe[-1], Xt, y, scoring="average_precision", n_repeats=n_repeats,
                               random_state=seed)
    return (pd.DataFrame({"pad AP": r.importances_mean, "std": r.importances_std}, index=names)
            .sort_values("pad AP", ascending=False))


def best_f1_threshold(y, p):
    """Prag sa najvećim F1 (računa se na validacionim predikcijama, ne na testu)."""
    precision, recall, thr = precision_recall_curve(y, p)
    f1 = 2 * precision[:-1] * recall[:-1] / np.clip(precision[:-1] + recall[:-1], 1e-12, None)
    return float(thr[np.argmax(f1)])


def alarms_at_recall(y, p, recall):
    """Broj lažnih uzbuna kad model uhvati udeo `recall` svih stvarnih preopterećenja (najmanji takav prag)."""
    y = np.asarray(y)
    order = np.argsort(-np.asarray(p), kind="stable")
    tp = np.cumsum(y[order])
    k = int(np.searchsorted(tp, np.ceil(recall * y.sum())))   # broj primera iznad praga
    return int(k + 1 - tp[k])


def next_ratio(df, thresholds):
    """Koliko je blok u satu t+1 blizu praga: max preko usluga (vrednost u t+1 / prag bloka). > 1 znači overload = 1."""
    thr = thresholds.reindex(df["CellID"])[SERVICES].to_numpy()
    return pd.Series((df[NEXT_COLS].to_numpy() / np.where(thr > 0, thr, np.nan)).max(axis=1), index=df.index)
