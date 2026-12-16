"""Aylik fiyat paneli: ham ay sonu kapanisi, aylik medyan islem hacmi, pay adedi.
2008-2022: Borsa Istanbul bulteni (ham, kottan cikanlar ve holdingler dahil).
2023-2026/10: me_monthly (Fintables ham fiyat = duzeltilmis x A).
Cikti: work/px_m.parquet  (k, ym, raw, val_med, ndays, last_day, shares, me, src)
"""
import pandas as pd, numpy as np, sys
from pathlib import Path
D = Path(sys.argv[1]); RAW = Path(sys.argv[2]); W = Path(sys.argv[3]); W.mkdir(exist_ok=True)

parts = []
for f in ["bist_gunluk_hisse_2008_2015H1.parquet", "bist_gunluk_hisse_2015H2_2022.parquet"]:
    b = pd.read_parquet(RAW / f, columns=["k", "t", "close", "value", "volume"])
    parts.append(b)
b = pd.concat(parts, ignore_index=True)
b = b[b.close > 0].copy()
b["ym"] = b.t.dt.year * 100 + b.t.dt.month
b = b.sort_values(["k", "t"])
g = b.groupby(["k", "ym"])
mb = pd.DataFrame({"raw": g.close.last(), "val_med": g.value.median(), "ndays": g.close.size(), "last_day": g.t.max()}).reset_index()
mb["src"] = "bulten"
print("bulten aylik:", mb.shape, mb.k.nunique(), mb.ym.min(), mb.ym.max())

me = pd.read_csv(D / "bt_long" / "me_monthly.csv", usecols=["k", "ym", "raw", "shares", "me", "src"])
# pay adedi: me_monthly (hayatta kalanlar icin ca zinciri + ps kontrolu); kottan cikanlar icin dl_px_monthly
dl = pd.read_csv(D / "ext" / "dl_px_monthly.csv", usecols=["k", "ym", "raw", "sermaye", "pd"])
dl = dl.rename(columns={"sermaye": "shares", "pd": "me"})
sh = pd.concat([me[["k", "ym", "shares", "me"]], dl[["k", "ym", "shares", "me"]]]).dropna(subset=["shares"])
sh = sh.drop_duplicates(["k", "ym"], keep="first")

late = me[(me.ym >= 202301) & me.raw.notna()][["k", "ym", "raw"]].copy()
late["src"] = "fintables"
px = pd.concat([mb[mb.ym <= 202212], late], ignore_index=True)
px = px.merge(sh, on=["k", "ym"], how="left")
# bulten doneminde me yoksa shares * raw
px["me2"] = px.shares * px.raw
px["me"] = px.me.fillna(px.me2); px = px.drop(columns="me2")
px = px.sort_values(["k", "ym"]).reset_index(drop=True)
px.to_parquet(W / "px_m.parquet", index=False)
print("px_m:", px.shape, px.k.nunique(), "shares eksik oran:", px.shares.isna().mean().round(3))
# kontrol: bulten ham kapanisi ile me_monthly raw (2018-2022 arasi ortak aylar)
chk = mb[(mb.ym >= 201801) & (mb.ym <= 202212)].merge(me[["k", "ym", "raw"]].rename(columns={"raw": "raw_f"}), on=["k", "ym"])
r = (chk.raw / chk.raw_f)
print("bulten/fintables ham kapanis orani: medyan", r.median().round(4), " |sapma|<%1 oran", (r.sub(1).abs() < 0.01).mean().round(3), "n", len(r))
