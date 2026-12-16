"""Bugunun fotografi: BIST'in USD bazli seviyesi, dusus suresi ve carpanlarinin tarihsel konumu.
Kaynak: QMJ veri seti (2008-2026/10) + Fintables'tan Kasim/Aralik 2026 eki."""
import pandas as pd, numpy as np, sys
from pathlib import Path
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 400)
D = Path(sys.argv[1]); A = Path(sys.argv[2])
bt = D / "bt_long"

# ---------- 1. Endeks: nominal, USD, reel ----------
mk = pd.read_csv(bt / "mkt_xu100.csv")[["ym", "close"]]
fx = pd.read_csv(bt / "fx_monthly.csv")[["ym", "usdtry", "dep3m_pct"]]
cpi = pd.read_csv(A / "tufe_evds.csv")
ek = pd.DataFrame({"ym": [202611, 202612], "close": [10944.88, 11052.74], "usdtry": [50.7928, 50.8872]})  # 202612 = 3 Aralik
mk = mk.merge(fx, on="ym", how="left")
mk = pd.concat([mk[mk.ym <= 202610], ek], ignore_index=True)
mk.loc[mk.ym == 202610, "usdtry"] = 49.9299  # 30 Ekim kapanisi (fx_monthly ay sonu ile ayni gun)
mk = mk.merge(cpi, on="ym", how="left")
mk["usd_idx"] = mk.close / mk.usdtry
mk = mk[mk.ym >= 200701].reset_index(drop=True)
mk["usd_peak"] = mk.usd_idx.cummax()
mk["dd_usd"] = mk.usd_idx / mk.usd_peak - 1
# 3 yillik kayan zirveden dusus (yerel dongu)
mk["peak36"] = mk.usd_idx.rolling(36, min_periods=1).max()
mk["dd36"] = mk.usd_idx / mk.peak36 - 1
mk["real_idx"] = mk.close / mk.tufe2003
mk["dd_real"] = mk.real_idx / mk.real_idx.cummax() - 1

# ---------- 2. Panel tabanli carpanlar (finans disi, PIT) ----------
me = pd.read_csv(bt / "me_monthly.csv", usecols=["k", "ym", "raw", "shares", "me"])
me = me[me.me.notna() & (me.me > 0)]
pq = pd.read_csv(bt / "panel_q.csv", usecols=["k", "pb", "nk", "oz", "q"])
pq = pq[pq.pb.notna()].copy()
pq["pbd"] = pd.to_datetime(pq.pb.astype(int).astype(str), format="%Y%m%d", errors="coerce")
pq = pq.dropna(subset=["pbd"]).sort_values("pbd")
me["d"] = pd.to_datetime((me.ym * 100 + 1).astype(str), format="%Y%m%d") + pd.offsets.MonthEnd(0)
me = me.sort_values("d")
out = []
for col in ["nk", "oz"]:
    p = pq[pq[col].notna()][["k", "pbd", col, "q"]].sort_values("pbd")
    m = pd.merge_asof(me[["k", "d", "ym"]], p, left_on="d", right_on="pbd", by="k", direction="backward",
                      tolerance=pd.Timedelta(days=460))
    out.append(m[["k", "ym", col]])
x = me.merge(out[0], on=["k", "ym"]).merge(out[1], on=["k", "ym"])
x["ep"] = x.nk * 1e4 / x.me
x["bp"] = x.oz * 1e4 / x.me

# temettu verimi (TTM, bedelsiz/bedelli duzeltmeli)
ca = pd.read_csv(bt / "ca_all.csv", parse_dates=["date"])
ca["fac"] = 1 + (ca[["r", "b", "t", "m"]].fillna(0).sum(axis=1)) / 100
ca["cumfac"] = ca.sort_values("date").groupby("kod").fac.cumprod()
ca["dps"] = ca["div"].fillna(0) / 100
dv = ca[ca.dps > 0][["kod", "date", "dps", "cumfac"]]
# her ay sonu icin son 12 ay temettulerini topla, ay sonu kumulatif pay faktorune gore duzelt
cf = ca.sort_values("date")[["kod", "date", "cumfac"]]
rows = []
for k, g in me.groupby("k"):
    dk = dv[dv.kod == k]
    if dk.empty:
        continue
    ck = cf[cf.kod == k]
    for d, ym in zip(g.d, g.ym):
        w = dk[(dk.date > d - pd.DateOffset(months=12)) & (dk.date <= d)]
        if w.empty:
            continue
        cfd = ck[ck.date <= d].cumfac
        cnow = cfd.iloc[-1] if len(cfd) else 1.0
        rows.append((k, ym, float((w.dps * w.cumfac / cnow).sum())))
dvy = pd.DataFrame(rows, columns=["k", "ym", "dps12"])
x = x.merge(dvy, on=["k", "ym"], how="left")
x["dps12"] = x.dps12.fillna(0)
x["dy"] = x.dps12 / x.raw
x.loc[x.dy > 0.5, "dy"] = np.nan  # veri hatasi korumasi

def agg(g):
    pos = g[g.ep > 0]
    return pd.Series({
        "n": len(g),
        "pe_med_pos": np.median(1 / pos.ep) if len(pos) else np.nan,
        "pe_agg": g.me.sum() / (g.nk.sum() * 1e4) if g.nk.notna().any() else np.nan,
        "pb_med": np.median(1 / g.bp[g.bp > 0]) if (g.bp > 0).any() else np.nan,
        "pb_agg": g.me.sum() / (g.oz[g.oz > 0].sum() * 1e4),
        "dy_vw": (g.dy * g.me).sum() / g.me[g.dy.notna()].sum(),
        "dy_med_payers": g.dy[g.dy > 0].median(),
        "pay_share": (g.dy > 0).mean(),
    })
val = x[x.nk.notna() & x.oz.notna()].groupby("ym").apply(agg).reset_index()
res = mk.merge(val, on="ym", how="left")
res.to_csv(A / "snapshot_monthly.csv", index=False)

show = [200801, 200811, 200902, 201012, 201304, 201308, 201401, 201508, 201601, 201712, 201801, 201805, 201808,
        201812, 201905, 202003, 202012, 202212, 202306, 202406, 202412, 202506, 202508, 202606, 202608, 202609, 202610, 202611, 202612]
cols = ["ym", "close", "usdtry", "usd_idx", "dd_usd", "dd36", "dd_real", "pe_med_pos", "pe_agg", "pb_med", "pb_agg", "dy_vw", "dy_med_payers", "pay_share", "n"]
print(res[res.ym.isin(show)][cols].round(3).to_string(index=False))

# USD bazli dusus epizotlari (36 ay kayan zirveye gore >%30)
print("\nUSD bazli 36 ay zirvesinden %30+ dusus epizotlari:")
e = res[["ym", "usd_idx", "dd36"]].copy(); e["in"] = e.dd36 < -0.30
e["grp"] = (e["in"] != e["in"].shift()).cumsum()
for _, g in e[e["in"]].groupby("grp"):
    i = g.dd36.idxmin()
    print(f"  {g.ym.iloc[0]} - {g.ym.iloc[-1]} ({len(g)} ay), dip {e.loc[i,'ym']} dd36={e.loc[i,'dd36']:.1%}")

# Bugunun persentilleri (2009-2026)
h = res[(res.ym >= 200912)]
now = res[res.ym == 202610].iloc[0]  # panel carpanlarinin son tam ayi
print("\nEkim 2026 panel carpanlarinin 2009-2026 icindeki persentili (dusuk = ucuz):")
for c in ["pe_med_pos", "pe_agg", "pb_med", "pb_agg"]:
    print(f"  {c}: {now[c]:.2f}  persentil {(h[c] < now[c]).mean():.0%}")
print(f"  dy_vw: {now['dy_vw']:.2%}  persentil (yuksek=ucuz) {(h['dy_vw'] > now['dy_vw']).mean():.0%} ust")
nn = res[res.ym == 202612].iloc[0]
print(f"\n3 Aralik 2026: XU100 {nn.close:.0f}, USD bazli {nn.usd_idx:.1f}, tum zamanlar zirvesine gore {nn.dd_usd:.1%}, 36 ay zirvesine gore {nn.dd36:.1%}")
pk = res.loc[res[res.ym <= 202612].usd_idx.idxmax()]
print(f"USD bazli tum zamanlar zirvesi: {int(pk.ym)} {pk.usd_idx:.1f}")
p36 = res[(res.ym >= 202401)].loc[lambda d: d.usd_idx.idxmax()]
print(f"Son 3 yilin USD zirvesi: {int(p36.ym)} {p36.usd_idx:.1f}")
