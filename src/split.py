"""Faza 2: podela po vremenu i formiranje cilja sa pragovima iz treninga."""
import pandas as pd

from .config import BOUNDARY, DAY_NAMES, LEAKY_COLS, TEST_START
from .features import FEATURES
from .target import add_target, compute_thresholds


def time_split(data):
    """Trening = 02.11. 00h – 06.11. 22h, test = 07.11. Granični sat 06.11. 23h se izbacuje.

    Pragovi za cilj se računaju SAMO iz treninga i primenjuju na oba skupa.
    Vraća (train, test, thresholds).
    """
    train = data[data["datetime"] < BOUNDARY].copy()
    test = data[data["datetime"] >= TEST_START].copy()
    thresholds = compute_thresholds(train)
    train, test = add_target(train, thresholds), add_target(test, thresholds)
    _check_split(data, train, test, thresholds)
    return train, test, thresholds


def _check_split(data, train, test, thresholds):
    one_hour = pd.Timedelta(hours=1)
    n_dropped = (data["datetime"] == BOUNDARY).sum()
    assert train["datetime"].max() < test["datetime"].min()                     # trening je pre testa
    assert (train["datetime"] + one_hour).max() < TEST_START                      # cilj treninga (t+1) nije iz testa
    assert (test["datetime"] + one_hour).min() >= TEST_START                      # cilj testa je iz test perioda
    assert set(train["CellID"]) == set(test["CellID"]) == set(thresholds.index)  # isti blokovi svuda
    assert len(train) + len(test) + n_dropped == len(data)                        # nijedan red izgubljen/dupliran
    assert not set(FEATURES) & set(LEAKY_COLS)


def split_summary(**parts):
    """Tabela: period, dani, broj sati/primera i udeo overload = 1 za svaki skup."""
    total = sum(len(p) for p in parts.values())
    rows = {}
    for name, part in parts.items():
        days = part["datetime"].drop_duplicates().sort_values().dt.day_of_week.unique()
        rows[name] = {"od": part["datetime"].min(), "do": part["datetime"].max(),
                      "dani": ", ".join(DAY_NAMES[d] for d in days),
                      "sati": part["datetime"].nunique(), "primera": len(part),
                      "udeo primera": f"{len(part) / total:.1%}",
                      "overload = 1": f"{part['overload'].mean():.1%}"}
    return pd.DataFrame(rows).T
