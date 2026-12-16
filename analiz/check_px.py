"""Secilen hisselerin E..T arasinda aylik fiyat surekliligini kontrol eder (eksik aylar, kod degisikligi, birlesme)."""
import sys
from screen import *
from engine import Ctx
dat = Data(); ctx = Ctx(dat)
T = 202610
entries = [201401, 201812] + [ym_add(201808, i) for i in range(10)] + [ym_add(201308, i) for i in range(8)] + [201509]
sel = {}
for E in sorted(set(entries)):
    r = screen(dat, E)
    for p in ["A", "B", "C"]:
        for k in r[p].k: sel.setdefault(k, set()).add((E, p))
import pickle; pickle.dump(sel, open(W / "selected.pkl", "wb"))
print("secilen benzersiz hisse:", len(sel))
probs = []
for k, ents in sorted(sel.items()):
    E = min(e for e, _ in ents)
    yms = [ym_add(E, i) for i in range(0, 400) if ym_add(E, i) <= T]
    have = [ym for ym in yms if not np.isnan(ctx.price(k, ym))]
    miss = [ym for ym in yms if np.isnan(ctx.price(k, ym))]
    if miss:
        probs.append((k, E, len(miss), miss[0], miss[-1], ctx.last_ym.get(k), k in ctx.dl_last, MERGE_TO.get(k)))
print(pd.DataFrame(probs, columns=["k", "E", "n_miss", "ilk_eksik", "son_eksik", "son_fiyat", "kottan_cikmis", "devralan"]).to_string())
