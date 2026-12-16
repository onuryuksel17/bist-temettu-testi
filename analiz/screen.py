"""Giris tarihinde (ay sonu) PIT tarama ve portfoy secimi.
A: kaliteli+ucuz temettu, B: en yuksek temettu verimi, C: ucuz ama temettu vermeyen."""
import pandas as pd, numpy as np
from common import *

N_PORT = 15

class Data:
    def __init__(self):
        self.px = load_px(); self.ca = load_ca(); self.fx = load_macro(); self.fund = load_fund(); self.univ = load_univ() - EXCLUDE
        self.fund["pbd"] = pd.to_datetime(self.fund.pbd)
        self.pxi = self.px.set_index(["k", "ym"])

def usd_avg12(fx, q):
    y, qq = divmod(q, 10); end = y * 100 + qq * 3
    yms = [ym_add(end, -i) for i in range(12)]
    return fx.usdtry.reindex(yms).mean()

def screen(dat, E, n=N_PORT, growth_fallback=False):
    """growth_fallback: 3 yil onceki ceyrek bossa bir sonraki ceyregi kullan (yalniz bugunku tarama icin; backtest kapali)."""
    px, ca, fx, F = dat.px, dat.ca, dat.fx, dat.fund
    Ed = ym_end(E)
    cur = px[(px.ym == E) & px.raw.notna() & (px.raw > 0) & px.k.isin(dat.univ)].copy()
    cur = cur[(cur.ndays.isna()) | (cur.ndays >= 10)]
    # likidite: son 3 ayin medyan gunluk hacim ortalamasi
    liq = px[px.ym.isin([E, ym_add(E, -1), ym_add(E, -2)])].groupby("k").val_med.mean()
    cur["liq"] = cur.k.map(liq)
    # temel veri (PIT)
    f = F[(F.pbd <= Ed) & (F.q >= (Ed.year - 2) * 10 + 1)].sort_values(["k", "q"])
    last = f.groupby("k").tail(1).set_index("k")
    rows = []
    for k in cur.k:
        if k not in last.index: continue
        L = last.loc[k]; q = int(L.q)
        fk = F[(F.k == k) & (F.pbd <= Ed)]
        ann = fk[fk.q % 10 == 4].sort_values("q").tail(3)
        q3 = q - 30; gy = 3.0
        old = fk[fk.q == q3]                                   # PIT: 3 yil onceki ceyrek de giris tarihinden once yayimlanmis olmali
        old = old.iloc[0] if len(old) else None
        if growth_fallback and (old is None or pd.isna(old.sat)) and q3 % 10 < 4:      # 3 yil onceki ceyrek bossa bir sonraki ceyrek (2023 9 ay TTM bosluklari)
            alt = fk[fk.q == q3 + 1]
            if len(alt) and pd.notna(alt.iloc[0].sat):
                old = alt.iloc[0]; q3 = q3 + 1; gy = 2.75
        rows.append(dict(k=k, q=q, nk=L.nk, eb=L.eb, ebitda=L.ebitda, sat=L.sat, fcf=L.fcf, oz=L.oz, mi=L.mi, fb=L.fb, cash=L.cash,
                         ps=L.ps, n_ann=len(ann), nk_ann_min=ann.nk.min() if len(ann) else np.nan,
                         fcf3=ann.fcf.sum(min_count=2), n_fcf=ann.fcf.notna().sum(),
                         sat_old=old.sat if old is not None else np.nan, ebitda_old=old.ebitda if old is not None else np.nan,
                         usd_now=usd_avg12(fx, q), usd_old=usd_avg12(fx, q3), gy=gy))
    fd = pd.DataFrame(rows)
    x = cur.merge(fd, on="k", how="inner")
    # pay adedi: px paneli yoksa bilanco odenmis sermayesi (+ sonraki bedelsiz/bedelli)
    def shares_fix(r):
        if pd.notna(r.shares) and r.shares > 0: return r.shares
        if pd.isna(r.ps): return np.nan
        y, qq = divmod(int(r.q), 10); qe = ym_end(y * 100 + qq * 3)
        ev = ca[(ca.kod == r.k) & (ca.date > qe) & (ca.date <= Ed)]
        fac = np.prod(1 + ev.bonus + ev.rights) if len(ev) else 1.0
        return r.ps * fac
    x["shares"] = x.apply(shares_fix, axis=1)
    x["me"] = x.shares * x.raw
    x = x[x.me > 0]
    # temettu gecmisi
    cE = ca[(ca.date <= Ed) & (ca.date > Ed - pd.DateOffset(years=5)) & (ca.dps > 0)]
    def yrs_paid(k):
        d = cE[cE.kod == k].date
        return sum(((d > Ed - pd.DateOffset(years=i + 1)) & (d <= Ed - pd.DateOffset(years=i))).any() for i in range(5))
    x["yrs_paid"] = x.k.map(yrs_paid)
    c12 = ca[(ca.date <= Ed) & (ca.date > Ed - pd.DateOffset(years=1))]
    c36 = ca[(ca.date <= Ed) & (ca.date > Ed - pd.DateOffset(years=3)) & (ca.dps > 0)]
    def dps12(k):
        e = c12[c12.kod == k]; tot = 0.0
        for _, r in e[e.dps > 0].iterrows():
            later = e[(e.date > r.date)]
            fac = np.prod(1 + later.bonus + later.rights) if len(later) else 1.0
            tot += r.dps / fac
        return tot
    x["dy"] = x.k.map(dps12) / x.raw
    x["paid36"] = x.k.isin(c36.kod)
    # oranlar
    x["netdebt"] = x.fb.fillna(0) - x.cash.fillna(0)
    x["ev"] = x.me + x.netdebt + x.mi.fillna(0)
    x["ep"] = x.nk / x.me
    x["ebitda_ev"] = np.where(x.ev > 0, x.ebitda / x.ev, np.nan)
    x["fcfy"] = (x.fcf3 / x.n_fcf.replace(0, np.nan)) / x.me
    x["roe"] = x.nk / x.oz.where(x.oz > 0)
    x["nd_ebitda"] = np.where(x.ebitda > 0, x.netdebt / x.ebitda, np.nan)
    gs = (x.sat / x.usd_now) / (x.sat_old / x.usd_old)
    x["g_sales"] = np.where((x.sat_old > 0) & (x.sat > 0), gs ** (1 / x.gy) - 1, np.nan)
    ge = (x.ebitda / x.usd_now) / (x.ebitda_old / x.usd_old)
    x["g_ebitda"] = np.where((x.ebitda_old > 0) & (x.ebitda > 0), ge ** (1 / x.gy) - 1, np.nan)
    # filtreler
    liq_cut = x.liq.quantile(0.30) if x.liq.notna().any() else -np.inf
    x["f_liq"] = x.liq.isna() | (x.liq >= liq_cut)
    x["f_profit"] = (x.n_ann >= 3) & (x.nk_ann_min > 0) & (x.nk > 0)
    x["f_ebitda"] = x.ebitda > 0
    x["f_fcf"] = (x.n_fcf >= 2) & (x.fcf3 > 0)
    x["f_debt"] = x.nd_ebitda < 2.5
    x["f_div"] = x.yrs_paid >= 3
    x["pass_A"] = x[["f_liq", "f_profit", "f_ebitda", "f_fcf", "f_debt", "f_div"]].all(axis=1)
    # skor (gecenler icinde yuzdelik sira; eksik = en kotu)
    def pr(s, hi_good=True):
        r = s.rank(pct=True, ascending=hi_good); return r.fillna(0)
    a = x[x.pass_A].copy()
    a["s_ep"] = pr(a.ep); a["s_ev"] = pr(a.ebitda_ev); a["s_nd"] = pr(a.nd_ebitda, hi_good=False)
    a["s_roe"] = pr(a.roe); a["s_g"] = (pr(a.g_sales) + pr(a.g_ebitda)) / 2; a["s_fcf"] = pr(a.fcfy)
    a["score"] = a[["s_ep", "s_ev", "s_nd", "s_roe", "s_g", "s_fcf"]].mean(axis=1)
    A_ = a.sort_values("score", ascending=False).head(n)
    # B: en yuksek temettu verimi (likidite + son 12 ay temettu)
    b = x[x.f_liq & (x.dy > 0)].sort_values("dy", ascending=False).head(n)
    # C: ucuz ama temettu vermeyen (son 3 yil temettu yok, karli, likit)
    c = x[x.f_liq & ~x.paid36 & (x.nk > 0) & (x.ebitda > 0)].copy()
    c["vscore"] = (pr(c.ep) + pr(c.ebitda_ev) + pr(c.fcfy)) / 3
    C_ = c.sort_values("vscore", ascending=False).head(n)
    stats = dict(E=E, universe=len(x), pass_A=int(x.pass_A.sum()),
                 f_liq=int(x.f_liq.sum()), f_profit=int(x.f_profit.sum()), f_fcf=int(x.f_fcf.sum()), f_debt=int(x.f_debt.sum()),
                 f_div=int(x.f_div.sum()), cand_C=len(c))
    return dict(A=A_, B=b, C=C_, all=x, scored=a, stats=stats)

if __name__ == "__main__":
    import sys
    dat = Data()
    cols = ["k", "raw", "me", "ep", "ebitda_ev", "nd_ebitda", "roe", "g_sales", "g_ebitda", "fcfy", "dy", "yrs_paid"]
    for E in [int(a) for a in sys.argv[1:]] or [201401, 201812]:
        r = screen(dat, E)
        print("\n==== GIRIS", E, r["stats"])
        for p in ["A", "B", "C"]:
            d = r[p].copy(); d["me"] = d.me / 1e6
            extra = ["score"] if p == "A" else (["vscore"] if p == "C" else [])
            print(f"-- {p} ({len(d)})"); print(d[cols + extra].round(3).to_string(index=False))
