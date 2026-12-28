# Simulacija: model u (izmišljenom) sistemu za nadzor mreže

Interaktivna 3D mapa Milana koja poziva **konačni model iz Faze 7** (LightGBM + selekcija 25 atributa, AP na testu 0,844)
i pokazuje kako bi se mogao koristiti u sistemu operatera. Ovo je **simulacija**, a ne pravi sistem.

## Pokretanje

Iz korena projekta, u istom okruženju kao notebook (`venv`, `requirements.txt`). Nisu potrebni novi paketi.

```bash
venv/bin/python simulacija/pripremi.py   # jednom, ~2 min: uči model, pravi mapu i stanice
venv/bin/python simulacija/server.py     # pa otvoriti http://localhost:8000
```

Podloga mape (ulice, nazivi) se učitava sa interneta (CARTO / OpenStreetMap). Bez interneta mapa radi na tamnoj podlozi.

## Šta je stvarno, a šta izmišljeno

| Deo | Odakle |
|---|---|
| Blokovi grada (10.000, grid 100 × 100) | `milano-grid.geojson` sa Kaggle-a |
| Saobraćaj po satu | stvarni podaci, **test dan 07.11.2013.** (model ga nije video pri učenju) |
| Model i predviđanja | isti Pipeline kao u Fazi 7, naučen na 02.–06.11. (`pripremi.py` proverava da je AP isti kao u notebook-u) |
| Prag uzbune 0,43 | prag sa najvećim F1 na validaciji (Faza 8) |
| „Stvarno t+1” i greške | stvarni saobraćaj u narednom satu vs. prag bloka (isti cilj kao u projektu) |
| **Bazne stanice (140)** | **izmišljene**: ponderisani k-means nad blokovima, gušće gde je saobraćaj veći |
| **Scenariji i događaji** | **izmišljeni**: množioci saobraćaja u izabranim blokovima |
| **Kapacitet stanice** | **simulacija**: prag bloka se tumači kao kapacitet |

## Kako simulacija koristi model

- **Sada** je kraj sata *t*. Model predviđa da li će blok biti preopterećen u satu *t+1*.
- **Događaj** (scenario ili klizači u panelu bloka) množi SMS, pozive i internet u blokovima od izabranog sata.
  Server ponovo računa sve atribute koji od toga zavise, po istim pravilima kao `src/features.py`:
  trenutna vrednost, `lag1`, `lag2`, `diff1`, `roll3` i internet kod suseda. Zatim ih šalje modelu.
  Model ne vidi budućnost. Uzbunu daje tek kad saobraćaj počne da raste, isto kao u stvarnosti.
- **Proširenje kapaciteta** (+30% po kliku) podiže nivo svih blokova stanice u naučenom koraku `BlockRelativeFeatures`.
  Model tada vidi manji odnos saobraćaj / nivo (`*_rel`, `max_rel`) i sam spušta verovatnoću.
- **Zašto model tako misli**: doprinosi atributa za izabrani blok (LightGBM `pred_contrib`, u log-šansi).
- **Uzbuna stanice**: bar 50% njenih blokova u uzbuni. Upozorenje: bar 25%.

## Kontrole

- Klik na **blok**: verovatnoća, opterećenje po uslugama, ceo dan bloka, objašnjenje i klizači za događaj.
- Klik na **antenu** ili red u listi uzbuna: stanica, njeni najugroženiji blokovi i dugme „Proširi kapacitet”.
- **Razmak** pušta i pauzira dan, **← →** menjaju sat, **Esc** zatvara panel.
- **Prikaz**: predviđanje, stvarno stanje u t+1 ili greške (pogodak, lažna uzbuna, propušteno). Prag uzbune je podesiv.
- **Auto-operater** sam proširuje stanice u uzbuni.
- Prečice preko URL-a (za prezentaciju), npr. `http://localhost:8000/?h=19&preset=sansiro&blok=5738`
  (`preset`: `sansiro`, `duomo`, `centrale`, `forum`; `mode`: `p`, `actual`, `errors`; `stanica`: broj od 0).

## Fajlovi

- `pripremi.py`: uči model i pravi `artefakti/simulacija.joblib` i `web/data/grid.json` (oba se ne čuvaju u git-u).
- `server.py`: HTTP server (samo standardna biblioteka) sa `/api/meta` i `/api/predict`.
- `web/`: stranica (`index.html`, `style.css`, `app.js`). `web/vendor/` sadrži deck.gl 9.1 i MapLibre 4.7 (MIT / BSD).
