"""Ceyreklik PIT temel veri tablosu (TL birim).
Kolonlar: k, q (yil*10+ceyrek), pbd (yayin tarihi), nk, eb, dp, sat (TTM), fcf (TTM), oz, mi, fb, cash, ps (pay adedi), src
Kaynaklar: panel_q (QMJ; finans disi + kottan cikanlar), Is Yatirim ham JSON (nakit <=2016), panel_isy (amortisman <=2016),
kap_items (kottan cikanlar ve holdingler <=2016Q1), Fintables (nakit/amortisman 2016+, holdingler 2016+).
"""
import json, glob, os, sys
import pandas as pd, numpy as np
from pathlib import Path
D = Path(sys.argv[1]); W = Path(sys.argv[2])

HOLD = ['AGHOL','ALARK','ARSAN','ATSYH','AVHOL','BERA','BINHO','BLCYT','BRYAT','COSMO','DAGHL','DENGE','DOHOL','ECZYT','EUHOL',
        'HEDEF','IEYHO','IHLAS','IHYAY','INVEO','INVES','ISBIR','IZINV','KERVN','KLRHO','LRSHO','MARKA','MARMR','METRO','MMCAS',
        'MZHLD','OSTIM','OTTO','PAHOL','POLHO','RALYH','TEHOL','TKFEN','TRHOL','UFUK','UMPAS','UNLU','USHOL','VERUS','YESIL']

def qcol_to_q(c):            # 'c1809' -> 20183
    yy, mm = int(c[1:3]), int(c[3:5]); return (2000 + yy) * 10 + mm // 3

# ---------- 1. panel_q (univ) ----------
pq = pd.read_csv(D / "bt_long" / "panel_q.csv")
P = pd.DataFrame({"k": pq.k, "q": pq.q.astype(int)})
P["pbd"] = pd.to_datetime(pq.pb.dropna().astype(int).astype(str), format="%Y%m%d", errors="coerce").reindex(pq.index)
for c in ["nk", "eb", "sat", "oz", "mi", "fb", "ta"]:
    P[c] = pq[c] * 1e4
P["fcf"] = (pq.nk + pq.ak + pq.cx) * 1e4
P["ps"] = pq.ps * 1e3
P["src"] = "panel"

# ---------- 2. nakit & amortisman ----------
# 2a. Is Yatirim JSON nakit (<=2016)
rows = []
for f in glob.glob(str(D / "isy_raw" / "raw" / "*.json")):
    k, y = os.path.basename(f)[:-5].rsplit("_", 1)
    try:
        v = {it["itemCode"]: it for it in json.load(open(f, encoding="utf-8")).get("value", []) or []}
    except Exception:
        continue
    for i, qq in zip(range(1, 5), (4, 3, 2, 1)):
        try:
            c = float(v.get("1AA", {}).get(f"value{i}"))
        except (TypeError, ValueError):
            continue
        rows.append((k, int(y[:4]) * 10 + qq, c))
cash_isy = pd.DataFrame(rows, columns=["k", "q", "cash"]).drop_duplicates(["k", "q"], keep="last")
pi = pd.read_csv(D / "ext" / "panel_isy.csv", usecols=["k", "q", "dp"])
pi["dp"] = pi.dp * 1e4
# 2b. kap_items (tum sirketler 2009-2016Q1; kottan cikanlar 2016Q2+)
ki = pd.read_parquet(D / "kap" / "kap_items.parquet")
ki = ki[ki.kaynak.isin(["kap_mt", "kap_new", "kap_pdf"]) | ki.kaynak.str.startswith("kap")].copy()
ki["q"] = ki.y * 10 + ki.qq
ki = ki.sort_values(["kod", "q"]).drop_duplicates(["kod", "q"], keep="first")
def ytd_to_ttm(g, col):
    s = g.set_index("q")[col]
    out = {}
    for q, v in s.items():
        y, qq = divmod(q, 10)
        if qq == 4:
            out[q] = v
        else:
            a, b = s.get((y - 1) * 10 + 4), s.get((y - 1) * 10 + qq)
            out[q] = v + a - b if (a is not None and b is not None and pd.notna(a) and pd.notna(b)) else np.nan
    return pd.Series(out)
kt = []
for k, g in ki.groupby("kod"):
    t = pd.DataFrame({"q": g.q.values})
    for col in ["c_nk", "c_dp", "c_sat", "c_pt", "c_fi", "c_fe", "c_capex", "c_wc"]:
        t[col] = ytd_to_ttm(g, col).reindex(g.q.values).values
    for col in ["cash", "oz", "mi", "stdebt", "ltdebt", "ps", "ta"]:
        t[col] = g[col].values
    t["pbd"] = pd.to_datetime(g.yayin.values, format="%d.%m.%Y %H:%M:%S", errors="coerce")
    t["k"] = k
    kt.append(t)
KT = pd.concat(kt, ignore_index=True)
# 2c. Fintables nakit/amortisman (2016Q4+ secili ceyrekler)
fc = pd.read_csv(W / "fin_cash_da.csv")
L = fc.melt(id_vars="k", var_name="col", value_name="v").dropna()
L["it"] = L.col.str[0].map({"c": "cash", "d": "dp"}); L["q"] = L.col.map(qcol_to_q)
FCD = L.pivot_table(index=["k", "q"], columns="it", values="v").reset_index()

cd = pd.concat([
    FCD.assign(pri=1),
    cash_isy.merge(pi, on=["k", "q"], how="outer").assign(pri=2),
    KT[["k", "q", "cash"]].assign(dp=KT.c_dp, pri=3),
], ignore_index=True)
cd = cd.sort_values(["k", "q", "pri"])
cdf = cd.groupby(["k", "q"]).agg(cash=("cash", "first"), dp=("dp", "first")).reset_index()   # 'first' = ilk dolu deger
P = P.merge(cdf, on=["k", "q"], how="left")

# ---------- 3. holdingler ----------
hi = pd.read_csv(W / "hold_inc.csv"); hb = pd.read_csv(W / "hold_bal.csv"); hb2 = pd.read_csv(W / "hold_bal2.csv")
hb = pd.concat([hb[~hb.k.isin(hb2.k)], hb2])
H = pd.concat([hi, hb]).melt(id_vars=["k", "it"], var_name="col", value_name="v").dropna()
H["q"] = H.col.map(qcol_to_q)
H = H.pivot_table(index=["k", "q"], columns="it", values="v", aggfunc="first").reset_index()
HF = pd.DataFrame({"k": H.k, "q": H.q, "nk": H.nk, "eb": H.eb, "sat": H.sat, "oz": H.oz, "fb": H.fb, "ps": H.ps, "ta": H.ta,
                   "mi": H.te - H.oz, "fcf": H.cfo + H.cx})
HF["pbd"] = pd.to_datetime(H.pb.dropna().astype(int).astype(str), format="%Y%m%d", errors="coerce").reindex(H.index)
HF["src"] = "fin_hold"
HK = KT[KT.k.isin(HOLD) & (KT.q <= 20161)].copy()
HK2 = pd.DataFrame({"k": HK.k, "q": HK.q, "pbd": HK.pbd, "nk": HK.c_nk, "eb": HK.c_pt - HK.c_fi.fillna(0) - HK.c_fe.fillna(0),
                    "sat": HK.c_sat, "oz": HK.oz, "mi": HK.mi, "fb": HK.stdebt.fillna(0) + HK.ltdebt.fillna(0), "ps": HK.ps,
                    "ta": HK.ta, "fcf": HK.c_nk + HK.c_dp.fillna(0) + HK.c_wc.fillna(0) + HK.c_capex.fillna(0), "src": "kap_hold"})
HH = pd.concat([HK2, HF], ignore_index=True).sort_values(["k", "q", "src"]).drop_duplicates(["k", "q"], keep="last")
HH = HH.merge(cdf, on=["k", "q"], how="left")
P = P[~P.k.isin(HOLD)]
F = pd.concat([P, HH], ignore_index=True).sort_values(["k", "q"]).reset_index(drop=True)
F["ebitda"] = F.eb + F.dp
F["is_hold"] = F.k.isin(HOLD)
F.to_parquet(W / "fund_q.parquet", index=False)
print("fund_q:", F.shape, "firma:", F.k.nunique(), "holding:", F[F.is_hold].k.nunique())
for q in [20133, 20183]:
    s = F[F.q == q]
    print(q, "n", len(s), "nk", s.nk.notna().mean().round(2), "cash", s.cash.notna().mean().round(2), "dp", s.dp.notna().mean().round(2),
          "fcf", s.fcf.notna().mean().round(2), "fb", s.fb.notna().mean().round(2), "pbd", s.pbd.notna().mean().round(2))
print(F[(F.k.isin(["TUPRS", "TRKCM", "ALARK", "EREGL"])) & F.q.isin([20124, 20133, 20174, 20183])][["k", "q", "pbd", "nk", "ebitda", "cash", "fb", "fcf", "src"]].to_string())
