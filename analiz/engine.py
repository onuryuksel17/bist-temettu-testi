"""Nakit akisi motoru: esit agirlikli al-tut portfoy, aylik.
Her hisse icin pay adedi takip edilir: bedelsiz (+adet), bedelli (katilim, nominal 1 TL odeme, -nakit), temettu (brut x (1-stopaj)).
Birlesmede devralana deger esitligiyle gecilir; diger kottan cikislarda son fiyattan nakde donulur.
Iki simulasyon: (1) temettu nakit olarak alinir (fiyat-yalniz pozisyon + nakit akislari), (2) temettu ayni hisseye yeniden yatirilir.
"""
import pandas as pd, numpy as np
from common import *

class Ctx:
    def __init__(self, dat):
        self.dat = dat
        self.px = dat.px.set_index(["k", "ym"]).raw.sort_index()
        self.sh = dat.px.set_index(["k", "ym"]).shares.sort_index()
        self.ca = {k: g for k, g in dat.ca.groupby("kod")}
        self.fx = dat.fx
        dl = pd.read_csv(D / "ext" / "dl_meta.csv", parse_dates=["son"])
        self.dl_last = dict(zip(dl.k, dl.son))
        self.last_ym = dat.px.groupby("k").ym.max().to_dict()
        # birlesme donusumu icin gunluk bulten kapanislari (hedefin son islem gunu, ayni gun devralan fiyati)
        raw = D / "bulten_parquet"
        codes = set(MERGE_TO) | set(MERGE_TO.values()) | {"MRDIN"}
        b = pd.concat([pd.read_parquet(raw / f, columns=["k", "t", "close"], filters=[("k", "in", list(codes))])
                       for f in ["bist_gunluk_hisse_2008_2015H1.parquet", "bist_gunluk_hisse_2015H2_2022.parquet"]])
        b["k"] = b.k.replace(CODE_CHAIN)
        self.daily = b[b.close > 0].sort_values("t")

    def merge_ratio(self, tgt, acq):
        dt = self.daily[self.daily.k == tgt].t.max()
        pt = self.daily[(self.daily.k == tgt) & (self.daily.t == dt)].close.iloc[0]
        a = self.daily[(self.daily.k == acq) & (self.daily.t <= dt)].iloc[-1]
        return pt / a.close, dt, a.t

    def price(self, k, ym):
        return self.px.get((k, ym), np.nan)

def simulate_stock(ctx, k0, E, T, alloc, reinvest):
    """Aylik yol + nakit akislari. Donus: DataFrame(ym, val, n, code), list of (date, kind, net, gross)"""
    code = k0; n = alloc / ctx.price(k0, E); last_raw = ctx.price(k0, E); alive = True
    path, cfs = [], []
    ym = E
    while ym < T:
        ym = ym_add(ym, 1); m0, m1 = ym_end(ym_add(ym, -1)), ym_end(ym)
        if alive:
            ev = ctx.ca.get(code)
            month_net = 0.0
            if ev is not None:
                e = ev[(ev.date > m0) & (ev.date <= m1)].sort_values("date")
                for d, g in e.groupby("date"):
                    for _, r in g.iterrows():      # once temettu (bedelsiz oncesi pay adedi uzerinden)
                        if r.dps > 0:
                            gross = n * r.dps; net = gross * (1 - tax_rate(d))
                            cfs.append((d, "div", net, gross, code)); month_net += net
                    for _, r in g.iterrows():
                        # geri alinan paylarin itfasi (yalniz azaltim, fiyat carpani 1): dis yatirimcinin pay adedi degismez
                        bonus = 0.0 if (r.bonus < 0 and r.rights == 0 and abs(r.split - 1.0) < 1e-6) else r.bonus
                        if r.rights > 0:
                            pay = n * r.rights * 1.0
                            cfs.append((d, "rights", -pay, -pay, code)); month_net -= pay
                        # ayni gun bedelli + bedelsiz: iki oran da mevcut sermaye uzerinden -> toplamsal
                        if r.rights > 0 or bonus != 0:
                            n *= 1 + r.rights + bonus
            p = ctx.price(code, ym)
            if np.isnan(p):
                lastym = ctx.last_ym.get(code, 0)
                if lastym < ym and code in MERGE_TO and lastym >= ym_add(ym, -2):
                    acq = MERGE_TO[code]
                    ratio = MERGE_RATIO_OFFICIAL.get(code) or ctx.merge_ratio(code, acq)[0]
                    n = n * ratio; code = acq; p = ctx.price(code, ym)
                    # devralanin bu aydaki olaylari (birlesme sonrasi) bir sonraki dongude islenir; fiyat bu aydan
                elif lastym < ym and (code in ctx.dl_last or lastym < ym_add(ym, -3)):
                    proceeds = n * last_raw
                    cfs.append((ym_end(lastym), "exit", proceeds, proceeds, code)); alive = False; n = 0.0; p = 0.0
                else:
                    p = last_raw            # gecici islem gormeme: son fiyat
            if alive and reinvest and month_net != 0 and p > 0:
                n += month_net / p
            if alive: last_raw = p
        path.append((ym, n * (last_raw if alive else 0.0), n, code))
    return pd.DataFrame(path, columns=["ym", "val", "n", "code"]), cfs

def discount_tables(fx, E, T):
    """Ay sonu bazinda kumulatif buyume faktorleri (E=1)."""
    yms = [E]; ym = E
    while ym < T:
        ym = ym_add(ym, 1); yms.append(ym)
    f = fx.reindex(yms).ffill()
    g_tl = np.cumprod([1.0] + list((1 + f.rf_m.values[1:])))
    g_usd = np.cumprod([1.0] + list((1 + f.rf_usd_m.values[1:])))
    t = pd.DataFrame({"ym": yms, "g_tl": g_tl, "g_usd": g_usd, "usd": f.usdtry.values, "cpi": f.cpi.values, "rf": f.rf_m.values,
                      "rfu": f.rf_usd_m.values})
    return t.set_index("ym")

def df_at(tab, E, d, base):
    """Tarih d'deki 1 TL'nin E tarihindeki degeri: base in {'tl','cpi','usd'}."""
    ym = d.year * 100 + d.month; ym = min(max(ym, E), tab.index.max())
    frac = d.day / d.days_in_month
    prev = tab.loc[ym_add(ym, -1)] if ym > E else tab.loc[E]
    cur = tab.loc[ym]
    if base == "tl":
        g = prev.g_tl * (1 + cur.rf) ** frac if ym > E else 1.0
        return 1 / g
    if base == "cpi":
        return tab.loc[E].cpi / cur.cpi
    if base == "usd":
        g = prev.g_usd * (1 + cur.rfu) ** frac if ym > E else 1.0
        return tab.loc[E].usd / cur.usd / g
    raise ValueError(base)

def run(dat, ctx, codes, E, T, label=""):
    N = len(codes); alloc = 100.0 / N
    tab = discount_tables(dat.fx, E, T)
    P, Pd, CF = [], [], []
    for k in codes:
        p, c = simulate_stock(ctx, k, E, T, alloc, reinvest=False)
        pd_, cd = simulate_stock(ctx, k, E, T, alloc, reinvest=True)
        p["k"] = k; pd_["k"] = k; P.append(p); Pd.append(pd_)
        for d, kind, net, gross, code in c:
            CF.append((k, d, kind, net, gross, code))
        for d, kind, net, gross, code in cd:          # yeniden yatirim simulasyonundaki kottan cikis nakdi
            if kind == "exit": CF.append((k, d, "exit_drip", net, gross, code))
    P = pd.concat(P); Pd = pd.concat(Pd)
    CF = pd.DataFrame(CF, columns=["k", "date", "kind", "net", "gross", "code"])
    CF["date"] = pd.to_datetime(CF.date)                   # hic nakit akisi yoksa (tek hisse, temettusuz) bos kolon datetime olsun
    CF["ym"] = CF.date.dt.year * 100 + CF.date.dt.month
    for b in ["tl", "cpi", "usd"]:
        CF["df_" + b] = [df_at(tab, E, d, b) for d in CF.date]
    m = tab.copy()
    m["V_price"] = P.groupby("ym").val.sum().reindex(m.index).fillna(100.0)
    m.loc[E, "V_price"] = 100.0
    m["V_drip_hold"] = Pd.groupby("ym").val.sum().reindex(m.index).fillna(100.0)
    m.loc[E, "V_drip_hold"] = 100.0
    # nakit kovalari (aylik)
    # ay ici nakit akisina ay sonuna kadar kalan gunler icin mevduat faizi islet (df_at ile birebir tutarlilik)
    ca_ = CF[CF.kind.isin(["div", "rights", "exit"])].copy()
    ca_["rem"] = 1.0 - ca_.date.dt.day / ca_.date.dt.days_in_month
    ca_["eom"] = ca_.net * (1.0 + ca_.ym.map(m.rf).fillna(0.0)) ** ca_.rem
    flows = ca_.groupby("ym").eom.sum().reindex(m.index).fillna(0)
    dflows = CF[CF.kind == "div"].groupby("ym").net.sum().reindex(m.index).fillna(0)
    rflows = CF[CF.kind == "rights"].groupby("ym").net.sum().reindex(m.index).fillna(0)
    xd = CF[CF.kind == "exit_drip"].groupby("ym").net.sum().reindex(m.index).fillna(0)
    dep, cash, depx = [], [], []
    b = c = bx = 0.0
    for ym in m.index:
        r = m.loc[ym, "rf"] if ym > E else 0.0
        b = b * (1 + r) + flows[ym]; c = c + flows[ym]; bx = bx * (1 + r) + xd[ym]
        dep.append(b); cash.append(c); depx.append(bx)
    m["bucket_dep"] = dep; m["bucket_cash"] = cash
    m["div_net"] = dflows; m["rights"] = rflows
    m["V_drip"] = m.V_drip_hold + np.array(depx)
    m["V_dep"] = m.V_price + m.bucket_dep
    m["V_cash"] = m.V_price + m.bucket_cash
    # kumulatif PV (giris gunune) - temettu (bedelli dahil, net)
    for bse in ["tl", "cpi", "usd"]:
        x = CF[CF.kind.isin(["div", "rights"])].assign(pv=lambda d: d.net * d["df_" + bse]).groupby("ym").pv.sum()
        m["pvdiv_" + bse] = x.reindex(m.index).fillna(0).cumsum()
        xe = CF[CF.kind == "exit"].assign(pv=lambda d: d.net * d["df_" + bse]).groupby("ym").pv.sum()
        m["pvexit_" + bse] = xe.reindex(m.index).fillna(0).cumsum()
        xo = CF[CF.kind == "div"].assign(pv=lambda d: d.net * d["df_" + bse]).groupby("ym").pv.sum()
        m["pvdivonly_" + bse] = xo.reindex(m.index).fillna(0).cumsum()
        m["pvrights_" + bse] = m["pvdiv_" + bse] - m["pvdivonly_" + bse]
    m["df_tl"] = 1 / m.g_tl; m["df_cpi"] = m.loc[E, "cpi"] / m.cpi; m["df_usd"] = m.loc[E, "usd"] / m.usd / m.g_usd
    m["label"] = label
    return dict(m=m.reset_index(), P=P, Pd=Pd, CF=CF)

def market_series(dat, E, T):
    me = pd.read_csv(D / "bt_long" / "me_monthly.csv", usecols=["k", "ym", "ret", "me"])
    me = me[(me.ym > E) & (me.ym <= T) | (me.ym == E)].sort_values(["k", "ym"])
    me["me_l"] = me.groupby("k").me.shift(1)
    me = me[me.ym > E].dropna(subset=["ret", "me_l"])
    me = me[me.ret.between(-0.9, 5)]
    vw = me.groupby("ym").apply(lambda g: np.average(g.ret, weights=g.me_l))
    ew = me.groupby("ym").ret.mean()
    xu = pd.read_csv(D / "bt_long" / "mkt_xu100.csv").set_index("ym").close
    out = pd.DataFrame({"mkt_vw": (1 + vw).cumprod() * 100, "mkt_ew": (1 + ew).cumprod() * 100})
    out.loc[E] = 100.0
    out = out.sort_index()
    out["xu100"] = xu.reindex(out.index) / xu.loc[E] * 100
    return out
