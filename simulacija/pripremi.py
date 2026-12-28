"""Priprema simulacije (pokreće se jednom, ~5 min).

1. Ponavlja pripremu podataka iz notebook-a (Faze 0–2) i uči KONAČNI model iz Faze 7:
   LightGBM (hiperparametri iz Faze 5) + selekcija 25 atributa (Faza 6), na celom treningu (02.–06.11.).
2. Proverava da je AP na testu isti kao u notebook-u (~0,844).
3. Čuva model, test dan (07.11., 23 sata × 10.000 blokova) i mrežu blokova za mapu.
4. Pravi IZMIŠLJENE bazne stanice (podaci ih nemaju): ponderisani k-means nad blokovima, gušće gde je saobraćaj veći.

Pokretanje iz korena projekta:  venv/bin/python simulacija/pripremi.py
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import joblib
import kagglehub
import numpy as np
from lightgbm import LGBMClassifier
from sklearn.cluster import KMeans
from sklearn.metrics import average_precision_score

from src.config import DATASET, NEXT_COLS, RANDOM_STATE, SERVICES
from src.data import add_next_hour, aggregate, complete_grid, load_raw
from src.features import FEATURES, build_features
from src.modeling import make_model, with_selection
from src.preprocessing import FEATURES_MODEL
from src.split import time_split

ART = HERE / "artefakti"
WEB_DATA = HERE / "web" / "data"

# Faza 5: najbolja LightGBM kombinacija (RandomizedSearchCV), Faza 6: k = 25
LGBM_PARAMS = {"clf__class_weight": None, "clf__colsample_bytree": 0.439190, "clf__learning_rate": 0.051445,
               "clf__min_child_samples": 438, "clf__n_estimators": 488, "clf__num_leaves": 19,
               "clf__reg_lambda": 5.072283, "clf__subsample": 0.825539, "clf__subsample_freq": 1,
               "prep__block__q": 0.95}
K_FEATURES = 25
N_STATIONS = 140


def step(msg, t0=[time.perf_counter()]):
    print(f"[{time.perf_counter() - t0[0]:6.0f} s] {msg}", flush=True)


def build_model():
    base = make_model(LGBMClassifier(class_weight="balanced", n_jobs=-1, random_state=RANDOM_STATE, verbose=-1),
                      scale=False).set_params(**LGBM_PARAMS)
    return with_selection(base, k=K_FEATURES, seed=RANDOM_STATE)


def make_stations(centers_km, weight):
    km = KMeans(n_clusters=N_STATIONS, n_init=4, random_state=RANDOM_STATE)
    km.fit(centers_km, sample_weight=weight ** 0.6)  # ^0,6: gušće u centru, ali i periferija dobija stanice
    return km.labels_


def main():
    ART.mkdir(exist_ok=True)
    WEB_DATA.mkdir(parents=True, exist_ok=True)

    step("učitavanje sirovih podataka (kagglehub)")
    df = load_raw()
    agg = aggregate(df)
    del df
    data = add_next_hour(complete_grid(agg))
    data = build_features(data).dropna(subset=FEATURES).reset_index(drop=True)
    train, test, thresholds = time_split(data)
    del data
    step(f"trening {len(train):,} redova, test {len(test):,} redova")

    model = build_model()
    model.fit(train[FEATURES_MODEL], train["overload"])
    p = model.predict_proba(test[FEATURES_MODEL])[:, 1]
    ap = average_precision_score(test["overload"], p)
    step(f"model naučen | AP na testu = {ap:.4f} (notebook: 0,844)")
    assert abs(ap - 0.844) < 0.003, "AP se ne poklapa sa notebook-om"

    # test dan: jedan DataFrame po satu, redovi poređani po CellID (indeks = CellID - 1)
    test = test.sort_values(["datetime", "CellID"]).reset_index(drop=True)
    hours = sorted(test["datetime"].unique())
    frames = [test[test["datetime"] == h][FEATURES_MODEL + NEXT_COLS + ["overload"]].reset_index(drop=True)
              for h in hours]
    assert all((f["CellID"].to_numpy() == np.arange(1, 10_001)).all() for f in frames)

    # uobičajeni saobraćaj bloka (trening) -> težina za raspored stanica
    mean = train.groupby("CellID")[SERVICES].mean()
    weight = (mean / mean.mean()).sum(axis=1).reindex(range(1, 10_001)).to_numpy()

    joblib.dump({"model": model, "frames": frames, "hours": [str(h)[:16] for h in hours],
                 "thresholds": thresholds.reindex(range(1, 10_001))[SERVICES].to_numpy(), "ap_test": ap},
                ART / "simulacija.joblib", compress=3)
    step("sačuvano: artefakti/simulacija.joblib")

    # mreža blokova (GeoJSON sa Kaggle-a) -> kompaktan JSON za mapu
    grid = json.load(open(os.path.join(kagglehub.dataset_download(DATASET), "milano-grid.geojson")))
    corners = {}
    for f in grid["features"]:
        ring = f["geometry"]["coordinates"][0][:4]
        corners[f["properties"]["cellId"]] = [round(c, 5) for pt in ring for c in pt]
    cells = [corners[i] for i in range(1, 10_001)]
    c = np.array([[np.mean(r[0::2]), np.mean(r[1::2])] for r in cells])           # centri (lon, lat)
    lat0 = c[:, 1].mean()
    xy = np.column_stack([c[:, 0] * 111.32 * np.cos(np.radians(lat0)), c[:, 1] * 110.57])  # km
    labels = make_stations(xy, weight)

    stations = []
    for s in range(N_STATIONS):
        idx = np.flatnonzero(labels == s)
        w = weight[idx] ** 0.6
        lon, lat = (c[idx] * w[:, None]).sum(0) / w.sum()
        stations.append({"lon": round(float(lon), 5), "lat": round(float(lat), 5), "n": int(len(idx))})
    # numeracija od severa ka jugu, pa od zapada ka istoku (BS-001 gore levo)
    order = sorted(range(N_STATIONS), key=lambda s: (-round(stations[s]["lat"], 2), stations[s]["lon"]))
    remap = {old: new for new, old in enumerate(order)}
    stations = [dict(stations[old], id=f"BS-{new + 1:03d}") for new, old in enumerate(order)]
    labels = np.array([remap[l] for l in labels])

    json.dump({"cells": cells, "station": labels.tolist(), "stations": stations,
               "center": [round(float(c[:, 0].mean()), 5), round(float(lat0), 5)]},
              open(WEB_DATA / "grid.json", "w"), separators=(",", ":"))
    step(f"sačuvano: web/data/grid.json ({N_STATIONS} stanica, {len(cells):,} blokova)")


if __name__ == "__main__":
    main()
