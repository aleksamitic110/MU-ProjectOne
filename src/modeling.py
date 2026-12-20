"""Faza 4: zajednički protokol poređenja modela (uzorak, vremenski foldovi, metrike).

Isti protokol koriste i Faze 5–6, da bi svi modeli bili poređeni na istim podelama i istoj metrici.
"""
from time import perf_counter

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.feature_selection import SelectFromModel
from sklearn.metrics import (average_precision_score, f1_score, precision_score, recall_score,
                             roc_auc_score)
from sklearn.pipeline import Pipeline

from .preprocessing import BlockRelativeFeatures, make_preprocessor

VAL_DAYS = ("2013-11-05", "2013-11-06")  # validacioni dani (dan ciljnog sata t+1)


def sample_blocks(train, n_blocks=2000, seed=42):
    """Nasumičnih `n_blocks` blokova grada sa svim njihovim satima, sortirano po vremenu.

    Sortiranje po `datetime` znači da su uzastopni redovi vremenski bliski, pa `KFold(shuffle=False)`
    (unutrašnja podela u stacking-u) deli podatke na vremenski kontinualne delove.
    """
    rng = np.random.default_rng(seed)
    blocks = rng.choice(train["CellID"].unique(), n_blocks, replace=False)
    sample = train[train["CellID"].isin(blocks)]
    return sample.sort_values(["datetime", "CellID"], kind="stable").reset_index(drop=True)


def day_splits(df, val_days=VAL_DAYS):
    """Rastući prozor po danima: za svaki validacioni dan uči se na svemu pre njega.

    Dan reda = dan njegovog ciljnog sata (t+1). Validacija = redovi čiji je cilj u tom danu,
    učenje = redovi čiji je cilj pre tog dana -> nijedna oznaka iz učenja ne zavisi od validacionog dana.
    Vraća listu (train_idx, val_idx) sa pozicijama redova u `df`.
    """
    target_time = df["datetime"] + pd.Timedelta(hours=1)
    splits = []
    for day in val_days:
        start = pd.Timestamp(day)
        tr = np.flatnonzero(target_time < start)
        va = np.flatnonzero((target_time >= start) & (target_time < start + pd.Timedelta(days=1)))
        assert len(np.intersect1d(tr, va)) == 0
        assert target_time.iloc[tr].max() < target_time.iloc[va].min()
        splits.append((tr, va))
    return splits


def folds_overview(df, splits, y_col="overload"):
    """Tabela: period učenja i validacije, broj redova i udeo pozitivnih po foldu."""
    t1 = df["datetime"] + pd.Timedelta(hours=1)
    rows = {}
    for k, (tr, va) in enumerate(splits, 1):
        rows[f"fold {k}"] = {
            "učenje (dani cilja t+1)": f"{t1.iloc[tr].min():%d.%m. %Hh} – {t1.iloc[tr].max():%d.%m. %Hh}",
            "validacija (dan cilja t+1)": f"{t1.iloc[va].min():%d.%m. %Hh} – {t1.iloc[va].max():%d.%m. %Hh}",
            "redova učenje": len(tr), "redova validacija": len(va),
            "overload = 1 (učenje)": f"{df[y_col].iloc[tr].mean():.1%}",
            "overload = 1 (validacija)": f"{df[y_col].iloc[va].mean():.1%}",
        }
    return pd.DataFrame(rows).T


def make_model(clf, scale):
    """Pipeline: priprema iz Faze 3 (sa atributima relativnim u odnosu na blok) + klasifikator."""
    return Pipeline([("prep", make_preprocessor(scale=scale, block=True)), ("clf", clf)])


def with_selection(model, k=None, seed=42):
    """Faza 6: ubacuje selekciju atributa između pripreme i klasifikatora: prep -> select -> clf.

    `SelectFromModel` zadržava `k` atributa sa najvećom važnošću (gain) iz pomoćnog LightGBM-a.
    Selektor je korak Pipeline-a, pa važnost uči samo na trening delu svakog folda. k=None -> svi atributi.
    """
    ranker = LGBMClassifier(importance_type="gain", n_estimators=200, n_jobs=-1, random_state=seed, verbose=-1)
    select = SelectFromModel(ranker, threshold=-np.inf, max_features=k)
    return Pipeline([("prep", clone(model.named_steps["prep"])), ("select", select),
                     ("clf", clone(model.named_steps["clf"]))])


class PersistenceBaseline(ClassifierMixin, BaseEstimator):
    """Domenski baseline bez učenja: „ako je blok sada iznad svog uobičajenog nivoa, biće i u narednom satu”.

    fit uči samo nivo bloka (90. percentil, kao prag cilja) na trening delu folda.
    Skor = max_rel u satu t (najveći odnos usluga / nivo bloka), preslikan u (0, 1) kao r / (1 + r):
    max_rel = 1 (tačno na nivou praga) -> 0.5.
    """

    def __init__(self, q=0.9):
        self.q = q

    def fit(self, X, y=None):
        self.block_ = BlockRelativeFeatures(q=self.q).fit(X)
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X):
        r = self.block_.transform(X)["max_rel"].to_numpy()
        p = r / (1 + r)
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)


def scores(y_true, p, threshold=0.5):
    """Glavna metrika (AP) i pomoćne metrike; recall/precision/F1 na pragu `threshold`."""
    pred = (p >= threshold).astype(int)
    return {"AP": average_precision_score(y_true, p),
            "ROC AUC": roc_auc_score(y_true, p),
            "precision": precision_score(y_true, pred, zero_division=0),
            "recall": recall_score(y_true, pred, zero_division=0),
            "F1": f1_score(y_true, pred, zero_division=0)}


class ModelComparison:
    """Uči svaki model na istim foldovima i čuva metrike i validacione predikcije.

    >>> cmp = ModelComparison(X, y, splits)
    >>> cmp.add("Logistička regresija", make_model(LogisticRegression(), scale=True), group="pojedinačni")
    >>> cmp.table()
    """

    def __init__(self, X, y, splits, fold_names=None):
        self.X, self.y, self.splits = X, y, splits
        self.fold_names = fold_names or [f"fold {k}" for k in range(1, len(splits) + 1)]
        self.results, self.preds, self.groups = {}, {}, {}

    def add(self, name, model, group, verbose=True):
        rows, preds = [], []
        for tr, va in self.splits:
            m = clone(model)
            t0 = perf_counter()
            m.fit(self.X.iloc[tr], self.y.iloc[tr])
            fit_time = perf_counter() - t0
            p = m.predict_proba(self.X.iloc[va])[:, 1]
            rows.append({**scores(self.y.iloc[va], p), "vreme učenja (s)": fit_time})
            preds.append(pd.Series(p, index=self.X.index[va]))
        self.results[name] = pd.DataFrame(rows, index=self.fold_names)
        self.preds[name] = pd.concat(preds)
        self.groups[name] = group
        if verbose:
            r = self.results[name]
            print(f"{name:<32} AP = {r['AP'].mean():.3f} ± {r['AP'].std(ddof=0):.3f}"
                  f" | učenje {r['vreme učenja (s)'].mean():.0f} s po foldu")
        return self

    def table(self):
        """Jedna vrsta po modelu: AP (prosek, std, po foldovima) + pomoćne metrike (prosek), sortirano po AP."""
        rows = {}
        for name, r in self.results.items():
            row = {"grupa": self.groups[name], "AP": r["AP"].mean(), "AP std": r["AP"].std(ddof=0)}
            row.update({f"AP {f}": r.loc[f, "AP"] for f in self.fold_names})
            row.update(r[["ROC AUC", "precision", "recall", "F1", "vreme učenja (s)"]].mean().to_dict())
            rows[name] = row
        return pd.DataFrame(rows).T.sort_values("AP", ascending=False).infer_objects()

    def pred_corr(self, names):
        """Spearman korelacija validacionih predikcija (raznolikost modela za stacking)."""
        return pd.DataFrame({n: self.preds[n] for n in names}).corr(method="spearman")
