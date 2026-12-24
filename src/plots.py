"""Grafici za poređenje modela (Faza 4+). Boje: prve tri kategoričke boje referentne palete (provereno za daltonizam)."""
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve

GROUP_COLORS = {"pojedinačni": "#257de0", "boosting": "#f47230", "stacking": "#00b894"}
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"


def _style(ax):
    """Diskretne ose i mreža, da podaci budu u prvom planu."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(TEXT_2)
    ax.tick_params(colors=TEXT_2, labelcolor=TEXT)
    ax.set_axisbelow(True)


def plot_ap(table, title, baselines=("Dummy (most_frequent)", "Perzistencija (max_rel)")):
    """AP po modelu (± std preko foldova), boja = grupa modela, isprekidane linije = baseline modeli."""
    t = table[table["grupa"] != "baseline"].sort_values("AP")
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(t) + 1.6))
    _style(ax)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.barh(t.index, t["AP"], height=0.6, color=t["grupa"].map(GROUP_COLORS),
            xerr=t["AP std"], error_kw={"ecolor": TEXT_2, "elinewidth": 1, "capsize": 0})
    for i, (v, s) in enumerate(zip(t["AP"], t["AP std"])):
        ax.text(v + s + 0.01, i, f"{v:.3f}", va="center", fontsize=8, color=TEXT)
    for name, ls in zip(baselines, (":", "--")):
        v = table.loc[name, "AP"]
        ax.axvline(v, color=TEXT_2, ls=ls, lw=1)
        ax.text(v, len(t) - 0.4, f" {name.split(' (')[0]} {v:.2f}", fontsize=8, color=TEXT_2, va="bottom")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for g, c in GROUP_COLORS.items() if g in set(t["grupa"])]
    ax.legend(handles, [g for g in GROUP_COLORS if g in set(t["grupa"])], loc="lower right", fontsize=8, frameon=False)
    ax.set(xlim=(0, 1), ylim=(-0.6, len(t) + 0.2), xlabel="AP (prosek 2 folda, ± std)")
    ax.set_title(title, loc="left", color=TEXT)
    plt.tight_layout()
    plt.show()


def plot_pr(cmp, names, fold=-1):
    """Krive preciznost–odziv izabranih modela na jednom validacionom foldu (podrazumevano poslednjem)."""
    va = cmp.splits[fold][1]
    y = cmp.y.iloc[va]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    _style(ax)
    ax.grid(color=GRID, lw=0.8)
    for name, color in zip(names, SERIES):
        p = cmp.preds[name].loc[cmp.X.index[va]]
        precision, recall, _ = precision_recall_curve(y, p)
        ap = cmp.results[name].iloc[fold]["AP"]
        ax.plot(recall, precision, color=color, lw=2, label=f"{name} (AP = {ap:.3f})")
    ax.axhline(y.mean(), color=TEXT_2, ls=":", lw=1)
    ax.text(0.01, y.mean() + 0.01, f"udeo pozitivnih = {y.mean():.2f}", fontsize=8, color=TEXT_2)
    ax.set(xlim=(0, 1), ylim=(0, 1.02), xlabel="odziv (recall)", ylabel="preciznost (precision)")
    ax.set_title(f"Kriva preciznost–odziv, validacija {cmp.fold_names[fold]}", loc="left", color=TEXT)
    ax.legend(loc="lower left", fontsize=8, frameon=False)
    plt.tight_layout()
    plt.show()


def plot_k_curve(k_table, chosen, title):
    """Faza 6: AP u zavisnosti od broja izabranih atributa k (jedna linija po modelu), izabrani k označen tačkom."""
    fig, ax = plt.subplots(figsize=(9, 4.5))
    _style(ax)
    ax.grid(color=GRID, lw=0.8)
    for (name, ap), color in zip(k_table.items(), SERIES):
        ax.plot(ap.index, ap.values, "-o", color=color, lw=2, ms=4, label=name)
        ax.axhline(ap.loc[ap.index.max()], color=color, ls=":", lw=1)
        k = chosen[name]
        ax.plot(k, ap.loc[k], "o", ms=11, mfc="none", mec=color, mew=2)
        ax.annotate(f"k = {k}", (k, ap.loc[k]), textcoords="offset points", xytext=(0, 10), ha="center",
                    fontsize=8, color=TEXT)
    ax.set(xticks=k_table.index, xlabel="broj izabranih atributa k (tačkasto: svi atributi)",
           ylabel="AP (prosek 2 folda)")
    ax.set_title(title, loc="left", color=TEXT)
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    plt.tight_layout()
    plt.show()


def plot_pr_test(y, preds, title):
    """Krive preciznost–odziv na test skupu za rečnik {naziv modela: verovatnoće}."""
    from sklearn.metrics import average_precision_score
    fig, ax = plt.subplots(figsize=(7, 5.5))
    _style(ax)
    ax.grid(color=GRID, lw=0.8)
    for (name, p), color in zip(preds.items(), SERIES):
        precision, recall, _ = precision_recall_curve(y, p)
        ax.plot(recall, precision, color=color, lw=2, label=f"{name} (AP = {average_precision_score(y, p):.3f})")
    ax.axhline(y.mean(), color=TEXT_2, ls=":", lw=1)
    ax.text(0.01, y.mean() + 0.01, f"udeo pozitivnih = {y.mean():.2f}", fontsize=8, color=TEXT_2)
    ax.set(xlim=(0, 1), ylim=(0, 1.02), xlabel="odziv (recall)", ylabel="preciznost (precision)")
    ax.set_title(title, loc="left", color=TEXT)
    ax.legend(loc="lower left", fontsize=8, frameon=False)
    plt.tight_layout()
    plt.show()


def plot_bootstrap(diffs, observed, cis, title):
    """Histogram bootstrap razlika (glavni bootstrap), posmatrana razlika i 95% intervali (jedan ili više postupaka)."""
    fig, ax = plt.subplots(figsize=(9, 4))
    _style(ax)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.hist(diffs, bins=40, color=SERIES[0], alpha=0.75)
    ax.axvline(observed, color=TEXT, lw=1.5)
    ax.text(observed, ax.get_ylim()[1] * 0.97, f" razlika = {observed:.3f}", fontsize=8, color=TEXT, va="top")
    for k, ((name, (lo, hi)), color) in enumerate(zip(cis.items(), SERIES[1:])):
        y = ax.get_ylim()[1] * (0.12 + 0.1 * k)
        ax.plot([lo, hi], [y, y], color=color, lw=3, solid_capstyle="butt",
                label=f"95% CI, {name}: [{lo:.3f}, {hi:.3f}]")
    if min(lo for lo, _ in cis.values()) <= 0:
        ax.axvline(0, color=TEXT_2, ls="--", lw=1)
    ax.set(xlabel="razlika u AP (LightGBM − stablo) po bootstrap ponavljanju", ylabel="broj ponavljanja")
    ax.set_title(title, loc="left", color=TEXT)
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    plt.tight_layout()
    plt.show()


def plot_perm_importance(perm, top=12, title=""):
    """Permutaciona važnost (pad AP) za više modela, jedan panel po modelu, najvažnijih `top` atributa."""
    fig, axes = plt.subplots(1, len(perm), figsize=(6.2 * len(perm), 0.34 * top + 1.6))
    for ax, ((name, r), color) in zip(axes, zip(perm.items(), SERIES)):
        _style(ax)
        ax.grid(axis="x", color=GRID, lw=0.8)
        t = r.head(top).iloc[::-1]
        ax.barh(t.index, t["pad AP"], xerr=t["std"], color=color, height=0.6,
                error_kw={"ecolor": TEXT_2, "elinewidth": 1, "capsize": 0})
        for i, v in enumerate(t["pad AP"]):
            ax.text(v, i, f" {v:.3f}", va="center", fontsize=8, color=TEXT)
        ax.set(xlabel="pad AP kad se atribut izmeša")
        ax.set_title(name, loc="left", color=TEXT, fontsize=10)
    fig.suptitle(title, x=0.01, ha="left", color=TEXT)
    plt.tight_layout()
    plt.show()


def plot_errors_by_hour(by_hour, title):
    """Udeo propuštenih preopterećenja (FN / stvarna) i lažnih uzbuna (FP / stvarno mirna) po satu, uz udeo pozitivnih."""
    fig, ax = plt.subplots(figsize=(10, 4))
    _style(ax)
    ax.grid(color=GRID, lw=0.8)
    for col, color, ls in (("propušteno (FN / stvarna)", SERIES[1], "-"), ("lažne uzbune (FP / mirni)", SERIES[0], "-"),
                           ("udeo preopterećenih", TEXT_2, ":")):
        ax.plot(by_hour.index, by_hour[col] * 100, ls, color=color, lw=2, marker="o", ms=3, label=col)
    ax.set(xticks=range(0, 24, 2), xlabel="sat koji se predviđa (t+1)", ylabel="%")
    ax.set_title(title, loc="left", color=TEXT)
    ax.legend(fontsize=8, frameon=False)
    plt.tight_layout()
    plt.show()
