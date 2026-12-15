"""Faza 3.6: priprema podataka kao sklearn `Pipeline` (koristi se u svim modelima u Fazama 4–6)."""
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.utils.validation import check_is_fitted

from .config import SERVICES
from .features import DIFF_COLS, FEATURES, LOC_COLS, TRAFFIC_COLS


class BlockRelativeFeatures(BaseEstimator, TransformerMixin):
    """Atributi relativni u odnosu na uobičajeni nivo bloka grada.

    fit:       za svaki CellID računa q-kvantil (podrazumevano 90%, kao prag cilja) usluga iz podataka na kojima se
               fituje (trening deo folda) -> nivo bloka nikad ne vidi validacione/test sate.
    transform: dodaje <usluga><lag>_rel = vrednost / nivo bloka (za sate t, t-1, t-23, t-24) i max_rel = max preko usluga
               u satu t.
               Blok koji nije viđen u fit-u dobija medijanu nivoa svih blokova. Kolona CellID se izbacuje.
    """

    def __init__(self, q=0.9, services=("internet", "sms", "call"), lags=("", "_lag1", "_lag23", "_lag24"), eps=1e-3):
        self.q = q
        self.services = services
        self.lags = lags
        self.eps = eps

    def fit(self, X, y=None):
        self.levels_ = X.groupby("CellID")[list(self.services)].quantile(self.q)
        self.global_level_ = self.levels_.median()
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        check_is_fitted(self, "levels_")
        X = X.copy()
        lvl = self.levels_.reindex(X["CellID"]).fillna(self.global_level_)
        for s in self.services:
            base = lvl[s].to_numpy() + self.eps
            for lag in self.lags:
                X[f"{s}{lag}_rel"] = X[f"{s}{lag}"].to_numpy() / base
        X["max_rel"] = X[[f"{s}_rel" for s in self.services]].max(axis=1)
        return X.drop(columns="CellID")

    def get_feature_names_out(self, input_features=None):
        names = [c for c in self.feature_names_in_ if c != "CellID"]
        return np.asarray(names + self.rel_names(), dtype=object)

    def rel_names(self):
        return [f"{s}{lag}_rel" for s in self.services for lag in self.lags] + ["max_rel"]


def signed_log1p(X):
    """log1p koji čuva znak - za promene (*_diff1), koje mogu biti negativne."""
    return np.sign(X) * np.log1p(np.abs(X))


def hour_cyclic(X):
    """Sat u danu -> (sin, cos), da bi 23h i 0h bili blizu."""
    angle = 2 * np.pi * np.asarray(X, dtype=float)[:, 0] / 24
    return np.column_stack([np.sin(angle), np.cos(angle)])


def hour_cyclic_names(transformer, input_features):
    return np.asarray(["hour_sin", "hour_cos"], dtype=object)


# Ulazi modela: CellID (samo za nivo bloka u Pipeline-u) + atributi iz Faze 1 bez dayofweek_next (3.2)
FEATURES_MODEL = ["CellID"] + [f for f in FEATURES if f != "dayofweek_next"]
REL_COLS = BlockRelativeFeatures().rel_names()
assert sorted(TRAFFIC_COLS + DIFF_COLS + ["hour_next"] + LOC_COLS + ["is_weekend_next"]) == sorted(FEATURES_MODEL[1:])


def make_preprocessor(scale=True, block=True):
    """Priprema podataka za sve modele.

    scale=True  -> log1p / signed log + StandardScaler, sat kao sin/cos (logistička regresija, kNN, SVM...)
    scale=False -> sirove vrednosti (stabla, Random Forest, boosting)
    block=True  -> dodaje atribute relativne u odnosu na blok grada (BlockRelativeFeatures)
    """
    traffic = TRAFFIC_COLS + (REL_COLS if block else [])
    if scale:
        steps = [
            ("traffic", Pipeline([("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                                  ("scale", StandardScaler())]), traffic),
            ("diff", Pipeline([("slog", FunctionTransformer(signed_log1p, feature_names_out="one-to-one")),
                               ("scale", StandardScaler())]), DIFF_COLS),
            ("hour", FunctionTransformer(hour_cyclic, feature_names_out=hour_cyclic_names), ["hour_next"]),
            ("loc", StandardScaler(), LOC_COLS),
            ("bin", "passthrough", ["is_weekend_next"]),
        ]
    else:
        steps = [("raw", "passthrough", traffic + DIFF_COLS + ["hour_next"] + LOC_COLS + ["is_weekend_next"])]
    # remainder="drop": CellID (ako block=False) ne ulazi u model kao broj
    ct = ColumnTransformer(steps, remainder="drop", verbose_feature_names_out=False)
    first = BlockRelativeFeatures() if block else "passthrough"
    return Pipeline([("block", first), ("prep", ct)]).set_output(transform="pandas")


def check_preprocessor(X_sample):
    """Smoke test svih varijanti: nema NaN/inf, nivo bloka je iz podataka na kojima je fitovan. Vraća broj atributa."""
    shapes = {}
    for scale in (True, False):
        for block in (True, False):
            Xt = make_preprocessor(scale, block).fit_transform(X_sample)
            assert np.isfinite(Xt.to_numpy(dtype=float)).all()
            shapes[(scale, block)] = Xt.shape[1]
    pre = make_preprocessor().fit(X_sample)
    assert pre.named_steps["block"].levels_.equals(X_sample.groupby("CellID")[list(SERVICES)].quantile(0.9))
    return shapes
