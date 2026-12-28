"""Server simulacije: poziva KONAČNI model iz Faze 7 (LightGBM + selekcija 25 atributa) nad test danom 07.11.2013.

Pokretanje iz korena projekta:  venv/bin/python simulacija/server.py   ->   http://localhost:8000

Simulacija (ne pravi sistem):
- „Sada” je kraj sata t test dana; model predviđa da li će blok biti preopterećen u satu t+1.
- Događaj = množilac SMS / poziva / interneta u izabranim blokovima od nekog sata. Server iz izmenjenih vrednosti
  ponovo računa atribute koji od njih zavise (trenutna vrednost, lag1, lag2, diff1, roll3, internet kod suseda),
  tačno po pravilima iz src/features.py, pa ih šalje modelu.
- Proširenje kapaciteta stanice = viši nivo (prag) svih blokova te stanice. Model vidi niže *_rel atribute
  (vrednost / nivo bloka) i sam spušta verovatnoću. Nivoi su deo naučenog Pipeline-a (BlockRelativeFeatures).
"""
import copy
import json
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # klase iz src/ su deo sačuvanog Pipeline-a

import joblib
import numpy as np
import pandas as pd

from src.config import GRID, SERVICES
from src.preprocessing import FEATURES_MODEL

ALARM_THRESHOLD = 0.429  # Faza 8: prag sa najvećim F1 na validacionim predikcijama (LightGBM)
N = GRID * GRID
PORT = 8000

SERVICE_LABEL = {"internet": "internet", "sms": "SMS", "call": "pozivi"}
LAG_LABEL = {"": "sada", "_lag1": "pre 1 h", "_lag2": "pre 2 h", "_lag23": "juče u ciljni sat",
             "_lag24": "juče u ovo vreme", "_diff1": "promena u poslednjem satu", "_roll3": "prosek 3 h"}


def feature_label(name):
    """Čitljiv naziv atributa modela (za objašnjenje predikcije)."""
    fixed = {"max_rel": "najveće opterećenje sada (/ nivo bloka)", "hour_next": "sat koji se predviđa",
             "is_weekend_next": "vikend", "row": "lokacija (red)", "col": "lokacija (kolona)",
             "dist_center": "udaljenost od centra", "internet_neigh": "internet kod suseda"}
    if name in fixed:
        return fixed[name]
    rel = name.endswith("_rel")
    base = name[:-4] if rel else name
    for s in SERVICES:
        if base.startswith(s):
            return f"{SERVICE_LABEL[s]} {LAG_LABEL[base[len(s):]]}" + (" / nivo" if rel else "")
    return name


def neigh_sum(a):
    """Zbir vrednosti 8 susednih blokova (grid 100 × 100, indeks = CellID - 1)."""
    g = np.pad(a.reshape(GRID, GRID), 1)
    return sum(g[1 + dr:1 + dr + GRID, 1 + dc:1 + dc + GRID]
               for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)).reshape(-1)


class Simulator:
    def __init__(self):
        d = joblib.load(HERE / "artefakti" / "simulacija.joblib")
        self.model, self.frames, self.hours = d["model"], d["frames"], d["hours"]
        self.thr = d["thresholds"]                      # prag cilja (90%) po bloku: N × 3 (internet, sms, call)
        self.ap_test = d["ap_test"]
        prep = self.model.named_steps["prep"]
        self.block, self.ct = prep.named_steps["block"], prep.named_steps["prep"]
        self.select, self.clf = self.model.named_steps["select"], self.model.named_steps["clf"]
        self.levels = self.block.levels_.reindex(range(1, N + 1))
        self.sel_names = list(self.select.get_feature_names_out())
        self.n_neigh = neigh_sum(np.ones(N))
        self.station = np.array(json.load(open(HERE / "web" / "data" / "grid.json"))["station"])
        self.lock = threading.Lock()
        self.actual = [self._actual(f) for f in self.frames]
        self.base_p = [self._proba(f, np.ones(N)) for f in self.frames]

    # ---------- atributi i predikcija ----------
    def _actual(self, f):
        """Stvarno stanje u t+1: max preko usluga (vrednost / prag), > 1 znači overload = 1."""
        return (f[[s + "_next" for s in SERVICES]].to_numpy() / np.maximum(self.thr, 1e-9)).max(axis=1)

    def _proba(self, X, cap):
        blk = copy.copy(self.block)
        blk.levels_ = self.levels.mul(cap, axis=0)      # proširenje kapaciteta = viši nivo bloka
        return self.model[1:].predict_proba(self.ct.transform(blk.transform(X[FEATURES_MODEL])))[:, 1]

    def _model_input(self, X, cap):
        blk = copy.copy(self.block)
        blk.levels_ = self.levels.mul(cap, axis=0)
        return self.select.transform(self.ct.transform(blk.transform(X[FEATURES_MODEL])))

    def frame(self, h, events):
        """Sat h sa primenjenim događajima. Vraća (X, touched): touched = blokovi čiji je saobraćaj izmenjen u t ili t+1."""
        X = self.frames[h]
        touched = np.zeros(N, bool)
        mult = {s: np.ones((3, N)) for s in SERVICES}        # [k] = množilac za sat h - k
        for ev in events:
            cells = np.asarray(ev["cells"], int) - 1
            start, end = int(ev["start"]), int(ev.get("end", 99))
            if start <= h + 1 <= end:
                touched[cells] = True
            for k in range(3):
                if start <= h - k <= end:
                    for s in SERVICES:
                        mult[s][k, cells] *= float(ev["factors"].get(s, 1.0))
        if all((m == 1).all() for m in mult.values()):
            return X, touched
        X = X.copy()
        for s in SERVICES:
            cur = X[s].to_numpy() * mult[s][0]
            lag1 = X[s + "_lag1"].to_numpy() * mult[s][1]
            lag2 = X[s + "_lag2"].to_numpy() * mult[s][2]
            if s == "internet":
                delta = cur - X["internet"].to_numpy()
            X[s], X[s + "_lag1"], X[s + "_lag2"] = cur, lag1, lag2
            X[s + "_diff1"] = cur - lag1
            X[s + "_roll3"] = (cur + lag1 + lag2) / 3
        X["internet_neigh"] = X["internet_neigh"].to_numpy() + neigh_sum(delta) / self.n_neigh
        return X, touched | (np.abs(delta) > 0)

    def capacity(self, cap_by_station):
        cap = np.ones(N)
        for s, f in (cap_by_station or {}).items():
            cap[self.station == int(s)] = float(f)
        return cap

    def load(self, X, cap):
        """Opterećenje u satu t: max preko usluga (vrednost / prag × kapacitet). 1 = na granici."""
        return (X[SERVICES].to_numpy() / np.maximum(self.thr * cap[:, None], 1e-9)).max(axis=1)

    # ---------- API ----------
    def predict(self, req):
        t0 = time.perf_counter()
        h = int(req.get("hour", 0))
        events = req.get("events") or []
        cap = self.capacity(req.get("capacity"))
        with self.lock:
            X, touched = self.frame(h, events)
            changed_cap = cap != 1
            if not events and not changed_cap.any():
                p = self.base_p[h]
            else:
                p = self._proba(X, cap)
            actual = np.where(self.actual[h] / cap > 1, 1, 0)  # stvarni saobraćaj u t+1 vs. (prošireni) kapacitet
            actual[touched] = -1                              # izmenjen saobraćaj -> stvarnost nepoznata
            out = {"hour": h, "label": self.hours[h],
                   "p": np.round(p * 1000).astype(int).tolist(),
                   "load": np.minimum(np.round(self.load(X, cap) * 100), 9999).astype(int).tolist(),
                   "actual": actual.tolist()}
            if req.get("focus"):
                out["focus"] = self.focus(int(req["focus"]), h, events, cap, X)
        out["ms"] = round((time.perf_counter() - t0) * 1000)
        return out

    def focus(self, cell, h, events, cap, X_now):
        i = cell - 1
        rows = [self.frame(k, events)[0].iloc[[i]] for k in range(len(self.frames))]
        Xs = pd.concat(rows, ignore_index=True)
        p_series = self._proba(Xs, cap)                      # isti blok u svim satima (nivo po CellID)
        load_series = (Xs[SERVICES].to_numpy() / np.maximum(self.thr[i] * cap[i], 1e-9)).max(axis=1)
        actual_series = [float(a[i] / cap[i]) for a in self.actual]

        Xm = self._model_input(X_now.iloc[[i]], cap)
        contrib = self.clf.predict(Xm, pred_contrib=True)[0]
        values = np.asarray(Xm, dtype=float)[0]
        order = np.argsort(-np.abs(contrib[:-1]))[:7]
        row = X_now.iloc[i]
        return {
            "cell": cell,
            "p": float(p_series[h]),
            "series": {"p": np.round(p_series, 3).tolist(), "load": np.round(load_series, 3).tolist(),
                       "actual": np.round(actual_series, 3).tolist()},
            "contrib": [{"name": self.sel_names[j], "label": feature_label(self.sel_names[j]),
                         "value": round(float(values[j]), 3), "effect": round(float(contrib[j]), 3)} for j in order],
            "bias": round(float(contrib[-1]), 3),
            "services": {s: {"now": round(float(row[s]), 2), "lag23": round(float(row[s + "_lag23"]), 2),
                             "cap": round(float(self.thr[i, k] * cap[i]), 2),
                             "next": round(float(self.frames[h].iloc[i][s + "_next"]), 2)}
                         for k, s in enumerate(SERVICES)},
            "capacity": float(cap[i]),
        }

    def meta(self):
        return {"hours": self.hours, "alarm_threshold": ALARM_THRESHOLD, "ap_test": round(self.ap_test, 4),
                "features": [{"name": n, "label": feature_label(n)} for n in self.sel_names],
                "timeline": [{"alarms": int((p >= ALARM_THRESHOLD).sum()), "actual": int((a > 1).sum())}
                             for p, a in zip(self.base_p, self.actual)]}


SIM = None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE / "web"), **kwargs)

    def _json(self, obj, status=200):
        body = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/meta":
            return self._json(SIM.meta())
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/predict":
            return self._json({"error": "nepoznata putanja"}, 404)
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            return self._json(SIM.predict(req))
        except Exception as e:  # greška u zahtevu ne sme da obori server
            return self._json({"error": str(e)}, 400)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def main():
    global SIM
    t0 = time.perf_counter()
    print("Učitavam model i test dan...", flush=True)
    SIM = Simulator()
    print(f"Spremno za {time.perf_counter() - t0:.1f} s | AP na testu = {SIM.ap_test:.3f}", flush=True)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    print(f"Otvori: http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
