"""Faza 0–1: preuzimanje, učitavanje i agregacija podataka na nivo (blok grada, sat)."""
import glob
import os

import kagglehub
import numpy as np
import pandas as pd

from .config import ACTIVITY_COLS, DATASET, NEXT_COLS, SERVICES


def load_raw():
    """Preuzima skup (keš u ~/.cache/kagglehub) i spaja 7 dnevnih fajlova `sms-call-internet-mi-*`."""
    path = kagglehub.dataset_download(DATASET)
    files = sorted(glob.glob(os.path.join(path, "sms-call-internet-mi-*.csv")))  # dani redom
    return pd.concat((pd.read_csv(f, parse_dates=["datetime"]) for f in files), ignore_index=True)


def overview(df):
    """Ključne činjenice o sirovom skupu, kao jedna tabela."""
    n_pairs = df.groupby(["CellID", "datetime"]).ngroups
    steps = df["datetime"].drop_duplicates().sort_values().diff().dropna().unique()
    facts = {
        "redova × kolona": f"{len(df):,} × {df.shape[1]}",
        "memorija": f"{df.memory_usage(deep=True).sum() / 1e6:,.0f} MB",
        "period": f"{df['datetime'].min():%d.%m.%Y %H:%M} – {df['datetime'].max():%d.%m.%Y %H:%M}",
        "broj sati / korak": f"{df['datetime'].nunique()} / " + ", ".join(f"{s / pd.Timedelta(hours=1):g} h" for s in steps),
        "blokova grada (CellID)": f"{df['CellID'].nunique():,} ({df['CellID'].min()}–{df['CellID'].max()})",
        "različitih countrycode": df["countrycode"].nunique(),
        "redova po (blok, sat), prosek": round(len(df) / n_pairs, 1),
        "prisutnih parova (blok, sat)": f"{n_pairs:,} od {df['CellID'].nunique() * df['datetime'].nunique():,}",
    }
    return pd.Series(facts, name="vrednost").to_frame()


def column_overview(df):
    """Tip, udeo nedostajućih i raspodela svake aktivnosti (zamena za dtypes + isna + describe)."""
    act = df[ACTIVITY_COLS]
    return pd.DataFrame({
        "tip": act.dtypes.astype(str),
        "NaN %": (act.isna().mean() * 100).round(1),
        "min": act.min(),
        "medijana": act.median(),
        "99%": act.quantile(0.99),
        "max": act.max(),
    }).round(2)


def aggregate(df):
    """Jedan primer = (blok grada, sat): zbir po svim countrycode-ovima (NaN = 0) + usluge sms i call."""
    agg = df.groupby(["CellID", "datetime"], as_index=False)[ACTIVITY_COLS].sum()
    agg["sms"] = agg["smsin"] + agg["smsout"]
    agg["call"] = agg["callin"] + agg["callout"]
    return agg


def complete_grid(agg):
    """Kompletna tabela blok grada × sat; parovi bez zapisa se dopunjuju nulama (= nema aktivnosti)."""
    full_index = pd.MultiIndex.from_product(
        [np.sort(agg["CellID"].unique()), np.sort(agg["datetime"].unique())], names=["CellID", "datetime"])
    return agg.set_index(["CellID", "datetime"]).reindex(full_index, fill_value=0).reset_index()


def add_next_hour(data):
    """Dodaje `*_next` = vrednost usluge istog bloka grada u satu t+1 i izbacuje poslednji sat (nema t+1)."""
    data = data.copy()
    data[NEXT_COLS] = data.groupby("CellID")[SERVICES].shift(-1)
    # Redovi su poređani po bloku grada i vremenu, sa razmakom tačno 1 h -> "_next" je zaista sat t+1
    assert data["CellID"].is_monotonic_increasing
    assert (data.groupby("CellID")["datetime"].diff().dropna() == pd.Timedelta(hours=1)).all()
    return data.dropna(subset=NEXT_COLS).reset_index(drop=True)
