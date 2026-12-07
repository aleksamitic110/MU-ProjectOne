"""Zajedničke konstante projekta."""

RANDOM_STATE = 42

DATASET = "marcodena/mobile-phone-activity/versions/2"  # Kaggle, verzija 2
GRID = 100  # Milano: grid 100 × 100 blokova grada

ACTIVITY_COLS = ["smsin", "smsout", "callin", "callout", "internet"]
SERVICES = ["internet", "sms", "call"]  # tri usluge koje opterećuju baznu stanicu
SERVICE_NAMES = {"internet": "internet", "sms": "SMS", "call": "pozivi"}
NEXT_COLS = [s + "_next" for s in SERVICES]  # vrednosti u satu t+1 (samo za formiranje cilja)

# Kolone koje neposredno otkrivaju ishod -> nikad ulaz modela
LEAKY_COLS = NEXT_COLS + ["overload"]

# Faza 2: podela po vremenu
import pandas as _pd

TEST_START = _pd.Timestamp("2013-11-07 00:00")      # prvi sat test perioda (četvrtak)
BOUNDARY = TEST_START - _pd.Timedelta(hours=1)       # 06.11. 23h: cilj ovog reda je iz test perioda -> izbacuje se

DAY_NAMES = ["pon", "uto", "sre", "čet", "pet", "sub", "ned"]
