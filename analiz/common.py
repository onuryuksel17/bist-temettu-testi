"""Ortak veri yukleyiciler: fiyat (ham + 2023 sonrasi sentetik ham), kurumsal islemler, makro (faiz, TUFE, kur), temel veri."""
import pandas as pd, numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D, W, A = ROOT / "data", ROOT / "work", ROOT / "analiz"
HOLD = ['AGHOL','ALARK','ARSAN','ATSYH','AVHOL','BERA','BINHO','BLCYT','BRYAT','COSMO','DAGHL','DENGE','DOHOL','ECZYT','EUHOL',
        'HEDEF','IEYHO','IHLAS','IHYAY','INVEO','INVES','ISBIR','IZINV','KERVN','KLRHO','LRSHO','MARKA','MARMR','METRO','MMCAS',
        'MZHLD','OSTIM','OTTO','PAHOL','POLHO','RALYH','TEHOL','TKFEN','TRHOL','UFUK','UMPAS','UNLU','USHOL','VERUS','YESIL']
EXCLUDE = {"ADNAC", "ADANA", "ADBGR", "KRDMA", "KRDMB", "GSDHO"}   # GSDHO: banka sahibi finansal holding
CODE_CHAIN = {"MRDIN": "OYAKC"}
# resmi pay degisim oranlari (devralanin hedef hisse basina verdigi pay). Sisecam 2020 (TRKCM teyitli: Sisecam birlesme
# duyurusu); OYAK Cimento 2020 (30.09.2019 tablolarina gore). Listede olmayanlarda son islem gunu fiyat orani kullanilir.
MERGE_RATIO_OFFICIAL = {"TRKCM": 0.67615, "ANACM": 0.88239, "SODA": 1.15997, "DENCM": 0.33089,
                        "ASLAN": 6.16545574, "BOLUC": 0.95992901, "UNYEC": 1.06748908}   # bultende eski kod -> guncel kod (ayni sirket)
# birlesmeyle kottan cikanlar -> devralan (deger esitligiyle donusum, son islem ayi fiyatlariyla)
MERGE_TO = {"TRKCM": "SISE", "ANACM": "SISE", "SODA": "SISE", "DENCM": "SISE",
            "ASLAN": "OYAKC", "BOLUC": "OYAKC", "UNYEC": "OYAKC", "KILER": "CRFSA", "DYHOL": "DOHOL"}

def ym_add(ym, k):
    y, m = divmod(ym, 100); t = y * 12 + (m - 1) + k
    return (t // 12) * 100 + t % 12 + 1

def ym_end(ym):
    return pd.Timestamp(year=ym // 100, month=ym % 100, day=1) + pd.offsets.MonthEnd(0)

def tax_rate(d):
    d = pd.Timestamp(d)
    if d < pd.Timestamp("2021-12-22"): return 0.15
    if d < pd.Timestamp("2024-12-22"): return 0.10
    return 0.15

def load_ca():
    c = pd.read_csv(D / "bt_long" / "ca_all.csv", parse_dates=["date"])
    c = c.rename(columns={"div": "dv"})
    for col in ["r", "b", "dv", "t", "m", "split"]:
        c[col] = c[col].fillna(0)
    c["split"] = c.split.replace(0, 1)
    c["ym"] = c.date.dt.year * 100 + c.date.dt.month
    def bf(b):  # bedelsiz/azaltim orani (2024+ azaltimlar kesir olarak)
        if b < 0: return b if abs(b) < 1 else b / 100
        return b / 100
    c["bonus"] = c.b.map(bf)
    c["rights"] = c.r / 100
    c["dps"] = c.dv / 100
    return c.sort_values(["kod", "date"]).reset_index(drop=True)

def load_macro():
    fx = pd.read_csv(D / "bt_long" / "fx_monthly.csv")[["ym", "usdtry", "rf_m", "rf_usd_m"]]
    ext = pd.DataFrame({"ym": [202610, 202611, 202612], "usdtry": [49.9299, 50.7928, 50.8872]})
    fx = fx.set_index("ym"); fx.loc[202610, "usdtry"] = 49.9299
    for ym, u in [(202611, 50.7928), (202612, 50.8872)]:
        fx.loc[ym, "usdtry"] = u
    fx = fx.sort_index().ffill()
    cpi = pd.read_csv(A / "tufe_evds.csv").set_index("ym").tufe2003
    new = {202602: 119.16, 202603: 121.47, 202604: 126.55, 202605: 128.72, 202606: 129.99, 202607: 132.31,
           202608: 134.75, 202609: 137.23, 202610: 140.77, 202611: 142.33}
    k = 3683.83 / 115.73
    for ym, v in new.items(): cpi.loc[ym] = v * k
    cpi.loc[202612] = cpi.loc[202611]
    fx["cpi"] = cpi
    fx = fx[fx.index >= 200701]
    return fx

def load_px():
    """Aylik ham fiyat paneli: <=2022 bulten; 2023+ me_monthly getirisi ve ca carpanlariyla sentetik ham fiyat."""
    px = pd.read_parquet(W / "px_m.parquet")
    me = pd.read_csv(D / "bt_long" / "me_monthly.csv", usecols=["k", "ym", "raw", "ret", "shares", "me"])
    ca = load_ca()
    spl = ca.groupby(["kod", "ym"]).split.prod()
    base = px[px.src == "bulten"][["k", "ym", "raw", "val_med", "ndays"]].copy()
    base["k"] = base.k.replace(CODE_CHAIN)
    base = base.drop_duplicates(["k", "ym"], keep="last")
    last = base[base.ym == 202212].set_index("k").raw
    # holdingler (me_monthly'de yok): Fintables duzeltilmis ay sonu x sonraki olaylarin carpani (tum olaylar duzeltilmis, 2022/12 bultenle kontrol edildi)
    hp = pd.read_csv(W / "hold_px.csv").rename(columns={"kod": "k"})
    hrows = []
    for _, r in hp.iterrows():
        e = ca[ca.kod == r.k]
        for c in hp.columns:
            if not c.startswith("m") or c == "m2212" or pd.isna(r[c]): continue
            ym = 200000 + int(c[1:]); A_ = e[e.date > ym_end(ym)].split.prod()
            hrows.append((r.k, ym, float(r[c]) * A_))
    hsyn = pd.DataFrame(hrows, columns=["k", "ym", "raw"])
    rows = []
    for k, g in me[me.ym >= 202301].groupby("k"):
        g = g.sort_values("ym")
        if k in last.index:
            r = last[k]
        else:
            first = g.raw.dropna()
            if first.empty: continue
            r = None
        prev_rawf = None; kr = []
        for ym, rf, ret in zip(g.ym, g.raw, g.ret):
            if r is None:                 # 2023+ halka arz: Fintables ham fiyatindan basla
                r = rf; prev_rawf = rf; kr.append([k, ym, r]); continue
            s = spl.get((k, ym), 1.0)
            if pd.notna(ret):
                r = r * (1 + ret) / s
            elif pd.notna(rf) and prev_rawf and pd.notna(prev_rawf):
                r = r * rf / prev_rawf
            prev_rawf = rf
            kr.append([k, ym, r])
        # sona sabitle: son ayda (2026/10) Fintables ham fiyati gercek kapanistir (sonrasinda duzeltme yok). Zincir oranlari
        # korunur; 2022/12 bulten-Fintables farki 2023+ seviyesine sabit olcek hatasi olarak tasinmaz (denetim bulgusu 2).
        rf_last = g.raw.dropna()
        if kr and len(rf_last) and g.ym.iloc[-1] == g.loc[rf_last.index[-1], "ym"] and kr[-1][2] and kr[-1][2] > 0:
            f = rf_last.iloc[-1] / kr[-1][2]
            for x in kr: x[2] = x[2] * f
        rows.extend(tuple(x) for x in kr)
    syn = pd.DataFrame(rows, columns=["k", "ym", "raw"])
    syn = syn[~syn.k.isin(hsyn.k)]
    out = pd.concat([base, syn, hsyn], ignore_index=True)
    sh = me[["k", "ym", "shares", "me"]]
    dl = pd.read_csv(D / "ext" / "dl_px_monthly.csv", usecols=["k", "ym", "sermaye"]).rename(columns={"sermaye": "shares"})
    sh = pd.concat([sh, dl]).drop_duplicates(["k", "ym"], keep="first")
    out = out.merge(sh, on=["k", "ym"], how="left")
    return out.sort_values(["k", "ym"]).reset_index(drop=True)

def load_fund():
    return pd.read_parquet(W / "fund_q.parquet")

def load_univ():
    u = pd.read_csv(D / "bt_long" / "univ.csv")
    return set(u.k) | set(HOLD)
