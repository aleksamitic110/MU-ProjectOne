# Dataset: Mobile Phone Activity (Milan & Trentino)

- **Kaggle:** https://www.kaggle.com/datasets/marcodena/mobile-phone-activity
- **Učitavanje (ne čuva se u repozitorijumu):**

```python
import kagglehub
path = kagglehub.dataset_download("marcodena/mobile-phone-activity")
print("Path to dataset files:", path)   # keš: ~/.cache/kagglehub/...
```

> Potreban je `pip install kagglehub`. Za ponovljivost je bolje fiksirati verziju,
> npr. `"marcodena/mobile-phone-activity/versions/<N>"` (broj verzije pročitati sa Kaggle stranice ili iz `path`).

---

## Potvrđeno na podacima (Faza 0, verzija 2)

- **Glavni fajlovi:** `sms-call-internet-mi-2013-11-01.csv` … `-07.csv` (7 fajlova, po jedan dan, ~80–106 MB svaki).
  Ostali fajlovi (`mi-to-provinces-*`, `milano-grid.geojson`, `ISTAT_census_variables_2011.csv`, `Italian_provinces.geojson`) su dodatni/opcioni.
- **Kolone:** `datetime` (tekst `YYYY-MM-DD HH:MM:SS` → `parse_dates`), `CellID`, `countrycode` (malim slovima!), `smsin`, `smsout`, `callin`, `callout`, `internet`.
- **Ukupno:** 15.089.165 redova, ~966 MB u pandas-u.
- **Vreme:** 2013-11-01 00:00 → 2013-11-07 23:00, 168 sati, korak tačno 1 h.
- **Ćelije:** 10.000 (`CellID` 1–10000). „1,000” u Kaggle opisu je greška.
- **countrycode:** 326 vrednosti, ~9 redova po (ćelija, sat). Parova (ćelija, sat) ima 1.679.994 od 1.680.000.
- **NaN:** 55–77 % po aktivnosti = „nema aktivnosti” (Faza 3: tačnih nula skoro nema, NaN su retki kod `countrycode` 39, a česti kod retkih pozivnih brojeva). Pri sabiranju po `countrycode` NaN → 0.
- **Raspodele:** jako asimetrične (`internet` medijana ≈ 0,2, max ≈ 31.749).

## Napomene za rad na projektu (za nas i za agente)

Ovo su posledice opisa skupa podataka za projekat. Ono što ovde piše **treba proveriti na stvarnim podacima** u Fazi 0/3.

- **Šta je jedan red:** jedna grid ćelija (`CellID`) × vremenski interval × `CountryCode`, sa agregiranim aktivnostima
  (SMS in/out, call in/out, internet). Prema opisu, agregacija je **na 60 minuta**. Proveriti stvarnu rezoluciju u podacima.
- **CountryCode:** jedna ćelija/vreme ima **više redova** (po jedan za svaki pozivni broj države).
  Za predviđanje opterećenja verovatno treba **sabrati po `CellID` + vreme**.
- **Grid Milana:** potvrđeno 10.000 ćelija (100×100, ~235×235 m).
- **Vremenska priroda podataka:** podaci pokrivaju oko **jednu nedelju**. To znači:
  - test skup treba izdvojiti **po vremenu** (npr. poslednji dan/dani), a ne nasumično,
  - CV unutar trening skupa: `TimeSeriesSplit` ili podela po danima,
  - jedna nedelja = malo dnevnih/nedeljnih ciklusa. To je ograničenje koje treba pomenuti u diskusiji (Faza 8).
- **Ciljna promenljiva je izvedena** (npr. „preopterećenje” = internet aktivnost iznad praga/percentila):
  - prag računati **samo na trening skupu**,
  - kolona iz koje je cilj izveden (internet u istom intervalu) **ne sme** biti ulaz, jer otkriva ishod,
  - ulazi smeju biti samo informacije poznate **pre** intervala koji se predviđa (lag vrednosti, sat, dan u nedelji, ćelija…).
- **Curenje podataka:** lag/rolling atributi se računaju po ćeliji, samo unazad u vremenu. Agregati po ćeliji (npr. prosek ćelije) računaju se samo iz trening perioda.
- **Jedinice:** vrednosti aktivnosti su anonimizovane/skalirane „količine aktivnosti”, a ne broj poziva ili bajtova. MAE se tumači u tim jedinicama.
- **Spoljni podaci (opciono):** ISTAT popis, geojson grid (ako postoji u skupu) za prostorne atribute.

---

## Originalni opis sa Kaggle-a

### Introduction
The Mobile phone activity dataset is composed by one week of Call Details Records (CDRs) from the city of Milan and the Province of Trentino (Italy).

### Description of the dataset
Every time a user engages a telecommunication interaction, a Radio Base Station (RBS) is assigned by the operator and delivers the communication through the network. Then, a new CDR is created recording the time of the interaction and the RBS which handled it. The following activities are present in the dataset:

- received SMS
- sent SMS
- incoming calls
- outgoing calls
- Internet activity

In particular, Internet activity is generated each time a user starts an Internet connection or ends an Internet connection. Moreover, during the same connection a CDR is generated if the connection lasts for more than 15 min or the user transferred more than 5 MB.

The datasets is spatially aggregated in a square cells grid. The area of Milan is composed of a grid overlay of 1,000 (squares with size of about 235×235 meters. This grid is projected with the WGS84 (EPSG:4326) standard. For more details we link the original paper http://go.nature.com/2fcOX5E

The data provides CellID, CountryCode and all the aforementioned telecommunication activities aggregated every 60 minutes.

### Original datasource
The Mobile phone activity dataset is a part of the Telecom Italia Big Data Challenge 2014, which is a rich and open multi-source aggregation of telecommunications, weather, news, social networks and electricity data from the city of Milan and the Province of Trentino (Italy). The original dataset has been created by Telecom Italia in association with EIT ICT Labs, SpazioDati, MIT Media Lab, Northeastern University, Polytechnic University of Milan, Fondazione Bruno Kessler, University of Trento and Trento RISE.

In order to make it easy-to-use, here we provide a subset of telecommunications data that allows researchers to design algorithms able to exploit an enormous number of behavioral and social indicators. The complete version of the dataset is available at the following link: http://go.nature.com/2fz4AFr

### Relevant, external, data sources
The presented datasets can be enriched by using census data provided by the Italian National Institute of Statistics (ISTAT) (http://www.istat.it/en/), a public research organization and the main provider of official statistics in Italy. The census data have been released for 1999, 2001 and 2011.

The dataset (http://www.istat.it/it/archivio/104317), released in Italian, is composed of four parts: Territorial Bases (Basi Territoriali), Administrative Boundaries (Confini Amministrativi), Census Variables (Variabili Censuarie) and data about Toponymy (Dati Toponomastici).

Motivational video: https://www.youtube.com/watch?v=_d2_RWMsUKc

### Relevant papers
- Blondel, Vincent D., Adeline Decuyper, and Gautier Krings. "A survey of results on mobile phone datasets analysis." EPJ Data Science 4, no. 1 (2015): 1.
- Francesco Calabrese, Laura Ferrari, and Vincent D. Blondel. 2014. Urban Sensing Using Mobile Phone Network Data: A Survey of Research. ACM Comput. Surv. 47, 2, Article 25 (November 2014), 20 pages.
- Eagle, Nathan, Michael Macy, and Rob Claxton. "Network diversity and economic development." Science 328, no. 5981 (2010): 1029-1031.
- Lenormand, Maxime, et al. "Comparing and modelling land use organization in cities." Royal Society open science 2, no. 12 (2015): 150449.
- Louail, Thomas, et al. "From mobile phone data to the spatial structure of cities." Scientific reports 4 (2014).
- De Nadai, Marco, Jacopo Staiano, Roberto Larcher, Nicu Sebe, Daniele Quercia, and Bruno Lepri. "The Death and Life of Great Italian Cities: A Mobile Phone Data Perspective." WWW, 2016.

### Citation
We kindly ask people who use this dataset to cite the following paper, where this aggregation comes from:

Barlacchi, Gianni, Marco De Nadai, Roberto Larcher, Antonio Casella, Cristiana Chitic, Giovanni Torrisi, Fabrizio Antonelli, Alessandro Vespignani, Alex Pentland, and Bruno Lepri. "A multi-source dataset of urban life in the city of Milan and the Province of Trentino." *Scientific Data* 2 (2015).
