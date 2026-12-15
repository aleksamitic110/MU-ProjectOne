"""Faza 1.4: ulazni atributi poznati na kraju sata t (sve se računa unutar bloka grada i samo unazad)."""
import numpy as np
import pandas as pd

from .config import GRID, LEAKY_COLS, SERVICES

FEATURE_GROUPS = {
    "trenutna aktivnost": SERVICES,
    "prethodni sati": [f"{s}_{k}" for s in SERVICES for k in ("lag1", "lag2", "lag23", "lag24")],
    "trend": [f"{s}_{k}" for s in SERVICES for k in ("diff1", "roll3")],
    "kalendar t+1": ["hour_next", "dayofweek_next", "is_weekend_next"],
    "lokacija": ["row", "col", "dist_center"],
    "susedi": ["internet_neigh"],
}
FEATURES = [f for group in FEATURE_GROUPS.values() for f in group]
assert not set(FEATURES) & set(LEAKY_COLS), "Atribut iz budućnosti među ulazima!"


def build_features(data):
    """Dodaje svih 28 atributa iz FEATURES. Prva 24 h svakog bloka nemaju *_lag24 (NaN)."""
    data = data.sort_values(["CellID", "datetime"]).reset_index(drop=True)
    g = data.groupby("CellID")
    for s in SERVICES:
        data[s + "_lag1"] = g[s].shift(1)                     # sat t-1
        data[s + "_lag2"] = g[s].shift(2)                     # sat t-2
        data[s + "_lag23"] = g[s].shift(23)                   # isto doba dana kao ciljni sat t+1, dan ranije
        data[s + "_lag24"] = g[s].shift(24)                   # isti sat prethodnog dana
        data[s + "_diff1"] = data[s] - data[s + "_lag1"]      # promena u poslednjem satu
        data[s + "_roll3"] = (data[s] + data[s + "_lag1"] + data[s + "_lag2"]) / 3  # prosek t-2..t

    # Kalendar sata koji se predviđa (t+1) - poznat unapred
    t_next = data["datetime"] + pd.Timedelta(hours=1)
    data["hour_next"] = t_next.dt.hour
    data["dayofweek_next"] = t_next.dt.day_of_week             # 0 = ponedeljak
    data["is_weekend_next"] = (data["dayofweek_next"] >= 5).astype(int)

    # Lokacija u gridu
    data["row"] = (data["CellID"] - 1) // GRID
    data["col"] = (data["CellID"] - 1) % GRID
    center = (GRID - 1) / 2
    data["dist_center"] = np.hypot(data["row"] - center, data["col"] - center)

    # Susedi: prosečan internet 8 susednih blokova grada u ISTOM satu t
    hours = data["datetime"].nunique()
    cube = data["internet"].to_numpy().reshape(GRID, GRID, hours)  # (row, col, sat): sortirano po CellID pa datetime
    padded = np.pad(cube, ((1, 1), (1, 1), (0, 0)), constant_values=np.nan)
    neigh = [padded[1 + dr:1 + dr + GRID, 1 + dc:1 + dc + GRID]
             for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]
    data["internet_neigh"] = np.nanmean(np.stack(neigh), axis=0).reshape(-1)  # ivični blokovi imaju manje suseda
    return data


def check_lookback(data, seed):
    """Provera na nasumičnom bloku grada da atributi koriste samo sate <= t."""
    rng = np.random.default_rng(seed)
    b = data[data["CellID"] == rng.choice(data["CellID"].unique())].set_index("datetime")
    assert np.allclose(b["internet_lag1"].iloc[1:], b["internet"].iloc[:-1])
    assert np.allclose(b["internet_lag23"].iloc[23:], b["internet"].iloc[:-23])
    assert np.allclose(b["internet_lag24"].iloc[24:], b["internet"].iloc[:-24])
    assert np.allclose(b["internet_roll3"].iloc[2:], b["internet"].rolling(3).mean().iloc[2:])
    assert data[FEATURES].notna().all().all()


# Grupe atributa za pripremu podataka (Faza 3)
DIFF_COLS = [f"{s}_diff1" for s in SERVICES]                    # promene, mogu biti negativne
TRAFFIC_COLS = (SERVICES + [f"{s}_{k}" for s in SERVICES for k in ("lag1", "lag2", "lag23", "lag24", "roll3")]
                + ["internet_neigh"])                            # saobraćaj, nenegativan i asimetričan
LOC_COLS = ["row", "col", "dist_center"]
