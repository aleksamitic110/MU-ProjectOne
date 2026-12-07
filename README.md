# MU-ProjectOne
Predvidjanje preopterecenja mobilne mreze u Milanu

## Struktura
- `Projekat  1 - Predvidjanje preopterecenja mobilne mreze.ipynb` – glavni notebook (postupak, odluke, rezultati)
- `src/` – pomoćne funkcije koje notebook uvozi:
  - `config.py` – konstante (seed, usluge, granica trening/test)
  - `data.py` – učitavanje i agregacija na (blok grada, sat)
  - `target.py` – ciljna promenljiva `overload`
  - `features.py` – ulazni atributi
  - `split.py` – podela po vremenu (Faza 2)
  - `preprocessing.py` – `Pipeline` za pripremu podataka, `make_preprocessor` (Faza 3, koristi se u Fazama 4–6)
  - `modeling.py` – protokol poređenja modela: uzorak blokova, vremenski foldovi, metrike, `ModelComparison` (Faza 4, koristi se u Fazama 5–6)
  - `plots.py` – grafici za poređenje modela (AP po modelu, krive preciznost–odziv)
- Notebook se pokreće iz korena projekta (da bi `from src...` radio). Podaci se preuzimaju automatski preko `kagglehub`.
