"""Bugunku tarama (3 Aralik 2026): ayni kurallar, 2026/9 finansallari + guncel fiyat/hacim + Kasim temettuleri."""
import sys, json
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from parse_fin import parse
from screen import Data, screen
from common import *

files = sys.argv[1:4]; files_fav = sys.argv[4:]
t = pd.concat([parse(f) for f in files], ignore_index=True).drop(columns="pad")
for c in t.columns[1:]:
    t[c] = pd.to_numeric(t[c], errors="coerce")
t.to_csv(W / "today_fin.csv", index=False)
print("bugun ham:", t.shape, "2026/9 yayimlayan:", t.pb.notna().sum())

dat = Data()
fc = pd.read_csv(W / "fin_cash_da.csv").set_index("k")
q = t[t.pb.notna() & t.nk.notna()].copy()
rows = pd.DataFrame({"k": q.k, "q": 20263, "pbd": pd.to_datetime(q.pb.astype(int).astype(str), format="%Y%m%d", errors="coerce"),
                     "nk": q.nk, "eb": q.eb, "sat": q.sat, "oz": q.oz, "mi": q.te - q.oz, "fb": q.fb.fillna(0), "ps": q.ps,
                     "fcf": q.cfo + q.cx, "src": "fin_today"})
rows["cash"] = rows.k.map(fc.c2609); rows["dp"] = rows.k.map(fc.d2609)
rows["ebitda"] = rows.eb + rows.dp; rows["is_hold"] = rows.k.isin(HOLD)
F = dat.fund
F = F[~((F.q == 20263) & F.k.isin(rows.k))]
dat.fund = pd.concat([F, rows], ignore_index=True).sort_values(["k", "q"]).reset_index(drop=True)
px = pd.DataFrame({"k": t.k, "ym": 202612, "raw": t.fiyat, "val_med": t.hac, "ndays": np.nan, "shares": t.sermaye, "me": t.pd})
dat.px = pd.concat([dat.px[dat.px.ym != 202612], px], ignore_index=True)
# Recent dividends not yet in the corporate-action file: supply your own verified CSV
# (columns kod, date, gross TL per share), e.g. built from KAP notices. No data is shipped here.
_extra = W / "son_temettuler.csv"
nov = [(r.kod, r.date, float(r.gross)) for r in pd.read_csv(_extra).itertuples()] if _extra.exists() else []
nd = pd.DataFrame([dict(date=pd.Timestamp(d), kod=k, r=0.0, b=0.0, dv=v * 100, gross=v, t=0.0, m=0.0, split=1.0, ym=int(d[:4] + d[5:7]),
                        bonus=0.0, rights=0.0, dps=v) for k, d, v in nov])
dat.ca = pd.concat([dat.ca, nd], ignore_index=True).sort_values(["kod", "date"]).reset_index(drop=True)

fav = pd.concat([parse(f) for f in [a for a in files_fav]], ignore_index=True).drop(columns="pad")
for c in fav.columns[1:]: fav[c] = pd.to_numeric(fav[c], errors="coerce")
fav = fav.drop_duplicates("k").set_index("k")
print("FAVOK satirlari:", len(fav))
cols = ["k", "raw", "me", "ep", "ebitda_ev", "nd_ebitda", "roe", "g_sales", "g_ebitda", "fcfy", "dy", "yrs_paid", "q"]
res = {}
base_fund = dat.fund.copy()
for var in ["genis", "operasyonel"]:
    F = base_fund.copy()
    if var == "operasyonel":
        m = F.q == 20263; F.loc[m, "ebitda"] = F.loc[m, "k"].map(fav.fav2609)
        m = F.q == 20262; F.loc[m, "ebitda"] = F.loc[m, "k"].map(fav.fav2606)
        m = F.q == 20234; F.loc[m, "ebitda"] = F.loc[m, "k"].map(fav.fav2312)
    m = (F.q == 20234) & F.sat.isna(); F.loc[m, "sat"] = F.loc[m, "k"].map(fav.sat2312)
    dat.fund = F
    r = screen(dat, 202612, growth_fallback=True); res[var] = r
    print(f"\n######## FAVOK tanimi: {var}  istatistik:", r["stats"])
    for p in ["A", "B", "C"]:
        d = r[p].copy(); d["me"] = d.me / 1e9
        print(f"-- {p}"); print(d[cols + (["score"] if p == "A" else [])].round(3).to_string(index=False))
r = res["operasyonel"]
print("\nA ortak:", sorted(set(res["genis"]["A"].k) & set(res["operasyonel"]["A"].k)))
print("A yalniz genis:", sorted(set(res["genis"]["A"].k) - set(res["operasyonel"]["A"].k)), " yalniz operasyonel:", sorted(set(res["operasyonel"]["A"].k) - set(res["genis"]["A"].k)))
out = {}
for var in res:
    for p in ["A", "B", "C"]:
        d = res[var][p]
        out[f"{var}_{p}"] = dict(dy_mean=float(d.dy.mean()), dy_med=float(d.dy.median()), ep_mean=float(d.ep.mean()), pe_harm=float(1 / d.ep.mean()),
                                 n=len(d), codes=list(d.k))
s = json.load(open(ROOT / "sonuc" / "ozet.json", encoding="utf-8"))
for E in ["201812", "201401"]:
    for p in ["A", "B", "C"]:
        P = s[E]["port"][p]; print(E, p, "giris verimi %.3f  ortalama E/P %.3f  -> F/K %.1f" % (P["entry_dy"], P["entry_ep"], 1 / P["entry_ep"] if P["entry_ep"] > 0 else np.nan))
print(json.dumps({k: (round(v["dy_mean"], 4), round(v["dy_med"], 4), round(v["pe_harm"], 2)) for k, v in out.items()}))
a = r["scored"]
print("A filtresini gecen", len(a), "medyan verim %.3f, en yuksek 15 verim ortalamasi %.3f" % (a.dy.median(), a.sort_values("dy", ascending=False).head(15).dy.mean()))
r["all"].to_csv(W / "today_screen_all.csv", index=False)
json.dump(out, open(ROOT / "sonuc" / "bugun_tarama.json", "w"), indent=1)
