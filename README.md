# MU-ProjectOne
Predviđanje preopterećenja mobilne mreže u Milanu

Za svaki blok grada (grid 100 × 100) predviđamo da li će bazna stanica u **narednom satu** biti preopterećena
(binarna klasifikacija). Podaci: [Mobile Phone Activity, Kaggle](https://www.kaggle.com/datasets/marcodena/mobile-phone-activity)
(Telecom Italia Big Data Challenge 2014), Milano, 1–7. 11. 2013.

## Glavni rezultat (test skup, 07.11.2013, 230.000 primera)

| Model | AP (PR AUC) | ROC AUC |
|---|---|---|
| **LightGBM + selekcija atributa (25 od 40)** | **0,844** | 0,926 |
| Stablo odlučivanja (podešeno) | 0,808 | 0,911 |
| Perzistencija (baseline) | 0,724 | 0,879 |

Razlika LightGBM − stablo: **0,036**, 95% CI (uparen bootstrap po blokovima) **[0,034, 0,038]**.

## Pokretanje

1. Python 3.12+ (rađeno na 3.14). Napraviti okruženje i instalirati biblioteke:
   ```bash
   python -m venv venv
   source venv/bin/activate          # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Pokrenuti Jupyter **iz korena projekta** (da bi `from src...` radio):
   ```bash
   jupyter lab
   ```
3. Otvoriti notebook i izabrati **Kernel → Restart Kernel and Run All Cells**.
   - Podaci (oko 1,5 GB na disku) se preuzimaju automatski preko `kagglehub` u keš (`~/.cache/kagglehub/`), nisu u repozitorijumu (vidi `DATASET.md`).
   - Prva ćelija (`%pip install`) instalira iste verzije kao `requirements.txt`. Ako nešto instalira ili nadogradi, restartovati kernel i pokrenuti ponovo.
   - Ceo notebook traje **oko 3 sata** na običnom računaru (najduže traje podešavanje hiperparametara u Fazama 5–6). Seed je fiksiran (42), pa su rezultati ponovljivi.

## Struktura
- `Projekat  1 - Predvidjanje preopterecenja mobilne mreze.ipynb` – glavni notebook (postupak, odluke, rezultati, Faze 0–8)
- `Faze - Projekat 1.md` – zahtevi projekta po fazama (čeklista)
- `DATASET.md` – opis skupa podataka i učitavanja
- `src/` – pomoćne funkcije koje notebook uvozi:
  - `config.py` – konstante (seed, usluge, granica trening/test)
  - `data.py` – učitavanje i agregacija na (blok grada, sat)
  - `target.py` – ciljna promenljiva `overload`
  - `features.py` – ulazni atributi
  - `split.py` – podela po vremenu (Faza 2)
  - `preprocessing.py` – `Pipeline` za pripremu podataka, `make_preprocessor` (Faza 3, koristi se u Fazama 4–8)
  - `modeling.py` – protokol poređenja modela: uzorak blokova, vremenski foldovi, metrike, `ModelComparison` (Faza 4–5),
    `with_selection` – selekcija atributa u `Pipeline`-u (Faza 6)
  - `evaluation.py` – uparen bootstrap i 95% interval poverenja za razliku modela (Faza 7)
  - `analysis.py` – permutaciona važnost, prag po F1, lažne uzbune pri zadatom odzivu, blizina praga (Faza 8)
  - `plots.py` – grafici (AP po modelu, krive preciznost–odziv, izbor k, bootstrap, važnost atributa, greške po satu)

## Simulacija (dodatak)

`simulacija/` je interaktivna 3D mapa Milana koja poziva konačni model u simuliranom sistemu operatera:
scenariji (utakmica, skup, zastoj vozova), ručno povećanje saobraćaja u bloku, uzbune po (izmišljenim) baznim stanicama
i akcija „proširi kapacitet”. Pokretanje i opis su u [`simulacija/README.md`](simulacija/README.md).
