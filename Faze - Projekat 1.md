# Projekat 1 – Faze projekta

> **Oblast:** Gradovi i urbane oblasti (Kaggle tag `3004-Cities+and+Urban+Areas`, CSV format)
> **Tip zadatka:** klasifikacija **ili** regresija
> **Alati:** Python, scikit-learn (+ pandas, NumPy, SciPy, Matplotlib, Seaborn, SHAP/LIME po potrebi)
> **Predaja:** Jupyter notebook na GitHub-u, link na forumu predmeta · **Rok:** 5 nedelja

**Cilj projekta:** pripremiti podatke, uporediti pojedinačne modele sa ansamblima, ispitati efekat redukcije dimenzionalnosti i proceniti **statističku i praktičnu** značajnost razlika.

---

## Pregled faza

| # | Faza | Ključni izlaz |
|---|------|---------------|
| 1 | Definisanje problema | Izvor, primer, ciljna promenljiva, tip problema, dostupni atributi |
| 2 | Podela podataka | Izdvojen test skup (dira se tek u fazi 7) |
| 3 | EDA i priprema podataka | Nalazi analize → obrazloženi koraci pripreme, provera curenja |
| 4 | Izbor modela i glavne metrike | Metrika + baseline, ≥2 pojedinačna modela, boosting, stacking |
| 5 | Obučavanje, validacija, tuning | Isti CV foldovi, Pipeline, rezultati pre/posle tuninga |
| 6 | Redukcija dimenzionalnosti | Poređenje sa/bez redukcije, broj atributa pre/posle |
| 7 | Završna evaluacija i značajnost | 2 modela na test skupu, razlika + 95% CI |
| 8 | Interpretacija, greške, diskusija | Važnost atributa, konfuzija/reziduali, zaključci |

---

## Faza 1 – Definisanje problema

- [ ] Navesti **izvor podataka** (link na Kaggle).
- [ ] Objasniti **šta predstavlja jedan primer** (jedan red u skupu).
- [ ] Objasniti **šta se predviđa** i **zašto je to korisno**.
- [ ] Navesti **ciljnu promenljivu** i **tip problema** (klasifikacija / regresija).
- [ ] Navesti **ulazne atribute dostupne u trenutku predviđanja**.
- [ ] Ako je ciljna promenljiva **izvedena** iz postojećih kolona: opisati postupak formiranja i proveriti da li neka kolona **neposredno otkriva ishod** (takve kolone se izbacuju).

## Faza 2 – Podela podataka

- [x] **Na samom početku** izdvojiti test skup za završnu evaluaciju.
- [x] Način podele mora odgovarati **načinu korišćenja modela**:
  - vremenski podaci → podela po vremenu (trening = prošlost, test = budućnost),
  - grupe (npr. ćelije/lokacije) → grupna podela, ako model treba da radi za nove grupe,
  - inače → nasumična (stratifikovana kod klasifikacije) podela.
- [x] Test skup se **ne koristi** do faze 7.

## Faza 3 – Eksplorativna analiza i priprema podataka (samo na trening skupu)

- [x] **Raspodela ciljne promenljive** (balans klasa / oblik raspodele).
- [x] **Odnosi između atributa** (korelacije, odnos atributa i cilja).
- [x] **Kvalitet podataka**: nedostajuće vrednosti, duplikati, netipične vrednosti (outlieri), tipovi.
- [x] Svaki korak pripreme **obrazložiti konkretnim nalazom** iz analize:
  - obrada nedostajućih i netipičnih vrednosti,
  - kodiranje kategoričkih atributa,
  - skaliranje.
- [x] **Posebno proveriti izvore curenja podataka (data leakage)** – atributi iz budućnosti, atributi izvedeni iz cilja, statistike računate na celom skupu itd.

## Faza 4 – Izbor modela i glavne metrike

- [x] **Pre poređenja** izabrati glavnu metriku i objasniti njeno značenje u kontekstu problema
  (npr. *recall* za retku klasu; *MAE* u jedinicama ciljne promenljive kod regresije).
- [x] Obavezno uporediti:
  1. **Baseline** – npr. `DummyClassifier(most_frequent)` / `DummyRegressor(median)`.
  2. **Više različitih algoritama** → izabrati **≥2 najbolja pojedinačna modela** zasnovana na različitim algoritmima, uz kratko obrazloženje.
  3. **≥1 boosting model** – npr. AdaBoost, Gradient Boosting, HistGradientBoosting.
  4. **Jedan stacking ansambl** – predikcije ≥2 različita osnovna modela su ulaz za **metamodel**; obrazložiti izbor osnovnih modela i metamodela.

## Faza 5 – Obučavanje, validacija i podešavanje hiperparametara

- [x] Svi modeli se porede na **istim validacionim podelama** trening skupa i **istoj glavnoj metrici** (fiksiran CV objekat i `random_state`).
- [x] Za izabrane modele isprobati **nekoliko kombinacija hiperparametara** (GridSearchCV / RandomizedSearchCV).
- [x] Prikazati rezultat **pre i posle** podešavanja.
- [x] Sve što uči iz podataka (imputacija, skaliranje, kodiranje…) mora biti **u `Pipeline`-u**.
- [x] **Stacking:** unutar trening dela svakog folda metamodel se uči na **out-of-fold predikcijama** (svaki primer predviđa osnovni model koji ga nije video) – `StackingClassifier/Regressor` sa `cv` parametrom to radi.

## Faza 6 – Redukcija dimenzionalnosti

- [x] Primeniti **≥1 postupak redukcije** (selekcija atributa – npr. `SelectKBest`, RFE, `SelectFromModel` – ili PCA).
- [x] Za **≥1 algoritam** uporediti varijante **sa i bez redukcije** (isti foldovi, ista metrika).
- [x] Redukcija je **deo `Pipeline`-a**.
- [x] Navesti **početni i konačni broj** atributa/komponenti i **način izbora** (npr. broj kao hiperparametar, objašnjena varijansa).
- [x] Opisati efekat na **uspešnost** i **interpretabilnost** i obrazložiti da li je redukcija **opravdana**.

## Faza 7 – Završna evaluacija i statistička značajnost

- [x] Na osnovu **validacionih** rezultata (pre gledanja test skupa) izabrati **2 modela** – npr. najbolji pojedinačni i najbolji ansambl.
- [x] Oba modela obučiti na **celom trening skupu** i oceniti na **istim test primerima**.
- [x] Prikazati: rezultat oba modela, **razliku u glavnoj metrici** i **95% interval poverenja za razliku** (npr. uparen bootstrap nad test primerima).

## Faza 8 – Interpretacija, analiza grešaka i diskusija

- [x] Za izabrane modele primeniti **≥1 metodu interpretacije**: koeficijenti, prikaz stabla, permutaciona važnost, LIME ili SHAP.
- [x] **Klasifikacija:** matrica konfuzije + koje klase model najčešće meša.
- [ ] ~~**Regresija:** analiza reziduala + primeri sa najvećim precenjivanjem / potcenjivanjem.~~ *(ne odnosi se – klasifikacija)*
- [x] **Diskusija:**
  - povezati rezultate sa početnim pitanjem,
  - koliko je poboljšanje **praktično važno**,
  - da li opravdava **složenost ansambla**,
  - koja **ograničenja podataka** utiču na zaključke.

---

## Zahtevi za predaju

- [ ] Notebook sadrži: izvor podataka, opis postupka, izvršiv kod, **preglednu tabelu rezultata** i diskusiju.
- [ ] README: kratko **uputstvo za pokretanje** i podešavanja za ponavljanje eksperimenta (verzije biblioteka, seed, gde staviti CSV).
- [ ] Proveriti da se **sve ćelije izvršavaju redom** (Restart & Run All).
- [ ] Prijava u dokument: imena članova tima, link do skupa, ciljna promenljiva, kratak opis problema.
