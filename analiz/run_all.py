"""Ana calistirma: baz girisler (2018/12, 2014/01), A/B/C portfoyleri, kiyaslar, kademeli girisler, senaryolar."""
import json, pickle
from screen import Data, screen
from engine import *

T = 202610
OUT = ROOT / "sonuc"; OUT.mkdir(exist_ok=True)
dat = Data(); ctx = Ctx(dat)

def horizons(E):
    hs = [h for h in [12, 36, 60, 84, 120] if ym_add(E, h) <= T]
    return [(f"{h // 12}y", ym_add(E, h)) for h in hs] + [("bugun", T)]

def bench(E):
    tab = discount_tables(dat.fx, E, T)
    mk = market_series(dat, E, T).reindex(tab.index)
    b = pd.DataFrame(index=tab.index)
    b["mkt_vw"] = mk.mkt_vw; b["mkt_ew"] = mk.mkt_ew; b["xu100"] = mk.xu100
    b["mevduat"] = 100 * tab.g_tl
    b["usd"] = 100 * tab.usd / tab.loc[E, "usd"] * tab.g_usd
    b["cpi"] = tab.cpi; b["usdtry"] = tab.usd; b["g_tl"] = tab.g_tl; b["g_usd"] = tab.g_usd
    return b

def to_units(v, m, E):
    """nominal TL deger serisi -> reel (E TL'si) ve USD carpani"""
    return dict(nom=v / 100, real=v * (m.loc[E, "cpi"] / m.cpi) / 100, usd=v / m.usd * m.loc[E, "usd"] / 100)

def maxdd(s):
    s = s.dropna(); pk = s.cummax(); dd = s / pk - 1
    i = dd.idxmin(); rec = s[(s.index > i) & (s >= pk.loc[i])]
    months = None
    if len(rec):
        ii = list(s.index); months = ii.index(rec.index[0]) - ii.index(s[:i].idxmax())
    return float(dd.min()), months

def pe_noreRating(res, E, Tq_ym, codes, sp):
    """Carpan sabit senaryosu (portfoy duzeyi): girisin portfoy F/K'si (esit agirlikli, harmonik) x T anindaki
    portfoyun payina dusen toplam net kar. Verisi olmayan hisse gercek degeriyle girer."""
    F = dat.fund; Td = ym_end(Tq_ym)
    ep = sp.ep.mean()
    if not ep > 0: return np.nan, 0.0
    pe = 1 / ep
    P = res["P"]; earn = 0.0; other = 0.0
    for k in codes:
        row = P[(P.k == k) & (P.ym == Tq_ym)]
        if row.empty: continue
        n, code = row.n.iloc[0], row.code.iloc[0]
        if n <= 0: continue                         # kottan cikti, nakdi kovada
        f = F[(F.k == code) & (F.pbd <= Td)].sort_values("q")
        shT = ctx.sh.get((code, Tq_ym), np.nan)
        if np.isnan(shT) and len(f): shT = f.iloc[-1].ps
        if len(f) == 0 or np.isnan(shT) or pd.isna(f.iloc[-1].nk):
            other += n * ctx.price(code, Tq_ym); continue
        earn += n / shT * f.iloc[-1].nk
    v = max(pe * earn, 0) + other
    return v, other / v if v > 0 else np.nan

def early_dd(s, E, months=36):
    s = s[(s.index >= E) & (s.index <= ym_add(E, months))]
    return float((s / s.cummax() - 1).min()), float(s.min())

summary, series, stag = {}, {}, []
for E in [201812, 201401]:
    scr = screen(dat, E); b = bench(E)
    series[E] = {"bench": b}
    summary[E] = {"stats": scr["stats"], "port": {}}
    for p in ["A", "B", "C"]:
        codes = list(scr[p].k)
        res = run(dat, ctx, codes, E, T, label=p)
        m = res["m"].set_index("ym")
        series[E][p] = m
        res["CF"].to_csv(OUT / f"cf_{E}_{p}.csv", index=False)
        hz = {}
        for name, ym in horizons(E):
            r = m.loc[ym]
            vals = {}
            for col in ["V_price", "V_cash", "V_dep", "V_drip"]:
                u = to_units(m[col], m, E); vals[col] = {kk: float(u[kk].loc[ym]) for kk in u}
            pv = {bse: float(r["pvdiv_" + bse]) / 100 for bse in ["tl", "cpi", "usd"]}
            pvo = {bse: float(r["pvdivonly_" + bse]) / 100 for bse in ["tl", "cpi", "usd"]}
            pvr = {bse: float(r["pvrights_" + bse]) / 100 for bse in ["tl", "cpi", "usd"]}
            pvT = {bse: float((r.V_price * r["df_" + bse] + r["pvexit_" + bse])) / 100 for bse in ["tl", "cpi", "usd"]}
            share = {bse: pv[bse] / (pv[bse] + pvT[bse]) for bse in pv}
            hz[name] = dict(ym=int(ym), values=vals, pv_div=pv, pv_divonly=pvo, pv_rights=pvr, pv_terminal=pvT, locked_share=share,
                            div_nominal_cum=float(m.loc[:ym, "div_net"].sum()) / 100, rights_cum=float(m.loc[:ym, "rights"].sum()) / 100)
            if name in ("3y", "5y", "7y", "10y", "bugun"):
                v_nr, other = pe_noreRating(res, E, ym, codes, scr[p])
                pvx = {bse: float(r["pvexit_" + bse]) / 100 for bse in ["tl", "cpi", "usd"]}
                hz[name]["noRR_pe"] = dict(price_nom=v_nr / 100, actual_price_nom=float(r.V_price) / 100, other_share=other,
                                           **{f"pvtotal_{b_}": pv[b_] + pvx[b_] + v_nr * float(r["df_" + b_]) / 100 for b_ in ["tl", "cpi", "usd"]},
                                           **{f"pvterm_{b_}": pvx[b_] + v_nr * float(r["df_" + b_]) / 100 for b_ in ["tl", "cpi", "usd"]})
        # dusus/toparlanma (reel ve USD, temettu dahil = mevduat kovasi)
        dd = {}
        for col in ["V_price", "V_dep", "V_drip"]:
            u = to_units(m[col], m, E)
            dd[col] = {kk: maxdd(u[kk]) for kk in ["real", "usd"]}
            dd[col + "_ilk36"] = {kk: early_dd(u[kk], E) for kk in ["real", "usd"]}
        # yillik net temettu (nominal, reel, USD) - giristen itibaren 12 aylik dilimler
        cf = res["CF"][res["CF"].kind == "div"].copy()
        cf["yr"] = ((cf.date.dt.year * 12 + cf.date.dt.month) - ((E // 100) * 12 + E % 100) - 1) // 12 + 1
        cf["real"] = cf.net * cf.df_cpi
        cf["usd_amt"] = cf.net / cf.ym.map(lambda y: dat.fx.usdtry.get(y)) * dat.fx.usdtry.get(E)
        yearly = cf.groupby("yr").agg(nom=("net", "sum"), real=("real", "sum"), usd=("usd_amt", "sum")).reset_index()
        # temettu kesintisi: hisse-yil bazinda odeme yok
        paid = cf.groupby(["k", "yr"]).net.sum().unstack().reindex(codes)
        alive_years = res["P"].assign(yr=lambda d: (d.ym // 100 * 12 + d.ym % 100 - ((E // 100) * 12 + E % 100) - 1) // 12 + 1).query("n > 0").groupby("k").yr.max()
        cuts = {k: [int(y) for y in range(1, int(alive_years.get(k, 0)) + 1) if pd.isna(paid.loc[k].get(y) if k in paid.index else np.nan)] for k in codes}
        summary[E]["port"][p] = dict(codes=codes, horizons=hz, drawdown=dd, yearly_div=yearly.round(3).to_dict("records"),
                                     no_div_years=cuts, entry_dy=float(scr[p].dy.mean()), entry_ep=float(scr[p].ep.mean()),
                                     entry_table=scr[p][["k", "raw", "me", "ep", "ebitda_ev", "nd_ebitda", "roe", "g_sales", "fcfy", "dy", "yrs_paid"]].round(4).to_dict("records"))
    # kiyaslar ufuklarda
    bz = {}
    for name, ym in horizons(E):
        bz[name] = {c: {kk: float(to_units(b[c], b, E)[kk].loc[ym]) for kk in ["nom", "real", "usd"]} for c in ["mkt_vw", "mkt_ew", "xu100", "mevduat", "usd"]}
    summary[E]["bench"] = bz
    summary[E]["bench_dd"] = {c: {kk: maxdd(to_units(b[c], b, E)[kk]) for kk in ["real", "usd"]} for c in ["mkt_vw", "xu100"]}
    summary[E]["bench_dd36"] = {c: {kk: early_dd(to_units(b[c], b, E)[kk], E) for kk in ["real", "usd"]} for c in ["mkt_vw", "xu100", "mevduat"]}
    # grafik serileri (aylik): reel ve USD degerler + kumulatif PV
    g = pd.DataFrame(index=b.index)
    for p in ["A", "B", "C"]:
        m = series[E][p]
        for col, nm in [("V_drip", "drip"), ("V_dep", "dep"), ("V_price", "fiyat")]:
            u = to_units(m[col], m, E); g[f"{p}_{nm}_real"] = u["real"]; g[f"{p}_{nm}_usd"] = u["usd"]
        for bse in ["tl", "cpi", "usd"]:
            g[f"{p}_pvdiv_{bse}"] = m["pvdivonly_" + bse] / 100
            g[f"{p}_pvnet_{bse}"] = m["pvdiv_" + bse] / 100
    for c in ["mkt_vw", "xu100", "mevduat", "usd"]:
        u = to_units(b[c], b, E); g[f"{c}_real"] = u["real"]; g[f"{c}_usd"] = u["usd"]
    g.reset_index().to_csv(OUT / f"seri_{E}.csv", index=False)

# kademeli girisler
for win, Es in [("2018", [ym_add(201808, i) for i in range(10)]), ("2014", [ym_add(201308, i) for i in range(8)] + [201509])]:
    for E in Es:
        scr = screen(dat, E); b = bench(E)
        for p in ["A", "B", "C"]:
            res = run(dat, ctx, list(scr[p].k), E, T, label=p); m = res["m"].set_index("ym")
            for name, ym in horizons(E):
                if name not in ("3y", "5y", "bugun"): continue
                r = m.loc[ym]
                rec = dict(win=win, E=E, p=p, h=name, ym=ym,
                           drip_real=float(to_units(m.V_drip, m, E)["real"].loc[ym]), drip_usd=float(to_units(m.V_drip, m, E)["usd"].loc[ym]),
                           dep_real=float(to_units(m.V_dep, m, E)["real"].loc[ym]), price_real=float(to_units(m.V_price, m, E)["real"].loc[ym]),
                           pvdiv_cpi=float(r.pvdivonly_cpi) / 100, pvdiv_tl=float(r.pvdivonly_tl) / 100, pvdiv_usd=float(r.pvdivonly_usd) / 100,
                           pvnet_cpi=float(r.pvdiv_cpi) / 100,
                           mkt_real=float(to_units(b.mkt_vw, b, E)["real"].loc[ym]), mkt_usd=float(to_units(b.mkt_vw, b, E)["usd"].loc[ym]),
                           dep_bench_real=float(to_units(b.mevduat, b, E)["real"].loc[ym]), n=len(scr[p]))
                stag.append(rec)
        print("kademeli", E, "tamam")

pd.DataFrame(stag).to_csv(OUT / "kademeli.csv", index=False)
json.dump(summary, open(OUT / "ozet.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating,)) else (int(o) if isinstance(o, np.integer) else str(o)))
pickle.dump(series, open(OUT / "seriler.pkl", "wb"))
print("bitti")
