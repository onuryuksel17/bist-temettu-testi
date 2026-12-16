"""Sonuc sayfasinin veri dosyalari (sonuc/web/*.csv)."""
import json, pandas as pd, numpy as np
from pathlib import Path
R = Path(__file__).resolve().parent.parent / "sonuc"; O = R / "web"; O.mkdir(exist_ok=True)
s = json.load(open(R / "ozet.json", encoding="utf-8"))
DON = {"201812": "2018", "201401": "2014"}
UF = {"1y": 1, "3y": 3, "5y": 5, "7y": 7, "10y": 10, "bugun": 99}

# 1. ufuk ozeti
rows = []
for E, dn in DON.items():
    for p in ["A", "B", "C"]:
        for h, v in s[E]["port"][p]["horizons"].items():
            nr = v.get("noRR_pe", {}); vv = v["values"]; bz = s[E]["bench"][h]
            rows.append(dict(donem=dn, portfoy=p, ufuk=h, ufuk_yil=UF[h], ay=v["ym"],
                             temettu_reel=round(v["pv_divonly"]["cpi"], 4), temettu_tl=round(v["pv_divonly"]["tl"], 4), temettu_usd=round(v["pv_divonly"]["usd"], 4),
                             bedelli_reel=round(v["pv_rights"]["cpi"], 4),
                             kesin_pay_reel=round(v["pv_divonly"]["cpi"] / (v["pv_divonly"]["cpi"] + v["pv_terminal"]["cpi"]), 4),
                             toplam_reel=round(vv["V_drip"]["real"], 4), toplam_usd=round(vv["V_drip"]["usd"], 4),
                             fiyat_reel=round(vv["V_price"]["real"], 4), mevduatli_reel=round(vv["V_dep"]["real"], 4),
                             sabitcarpan_toplam_reel=round(nr["pvtotal_cpi"], 4) if nr else None,
                             sabitcarpan_terminal_reel=round(nr["pvterm_cpi"], 4) if nr else None,
                             piyasa_reel=round(bz["mkt_vw"]["real"], 4), piyasa_usd=round(bz["mkt_vw"]["usd"], 4),
                             mevduat_reel=round(bz["mevduat"]["real"], 4), dolar_reel=round(bz["usd"]["real"], 4),
                             terminal_reel=round(v["pv_terminal"]["cpi"], 4)))
u = pd.DataFrame(rows)
# ekranda gosterilen tam sayi yuzdeler (sayfadaki rakamlar bu hucrelerle birebir)
for c in ["temettu_reel", "temettu_tl", "temettu_usd", "kesin_pay_reel", "sabitcarpan_toplam_reel", "terminal_reel", "bedelli_reel"]:
    u[c + "_pct"] = (u[c] * 100).round().astype("Int64")
for c in ["toplam_reel", "toplam_usd", "fiyat_reel", "piyasa_reel", "piyasa_usd", "mevduat_reel", "dolar_reel"]:
    u[c + "_pct"] = ((u[c] - 1) * 100).round().astype("Int64")
u.to_csv(O / "ufuk.csv", index=False)

# 2. aylik seriler
ser = []
for E, dn in DON.items():
    g = pd.read_csv(R / f"seri_{E}.csv")
    g["donem"] = dn; g["ay_no"] = range(len(g))
    g["tarih"] = (g.ym // 100).astype(str) + "-" + (g.ym % 100).astype(str).str.zfill(2)
    keep = ["donem", "ay_no", "tarih"] + [f"{p}_pvdiv_cpi" for p in "ABC"] + [f"{p}_pvdiv_tl" for p in "AB"] + [f"{p}_pvdiv_usd" for p in "AB"] \
        + [f"{p}_drip_real" for p in "ABC"] + ["A_fiyat_real", "mkt_vw_real", "mevduat_real", "usd_real", "xu100_real"]
    ser.append(g[keep].round(4))
pd.concat(ser).to_csv(O / "aylik.csv", index=False)

# 3. yillik temettu (reel, giris TL'si; 100 TL yatirim basina)
yr = []
for E, dn in DON.items():
    for p in ["A", "B", "C"]:
        for r in s[E]["port"][p]["yearly_div"]:
            yr.append(dict(donem=dn, portfoy=p, yil=int(r["yr"]), reel=round(r["real"], 3), usd=round(r["usd"], 3)))
pd.DataFrame(yr).to_csv(O / "yillik.csv", index=False)

# 4. kademeli girisler
k = pd.read_csv(R / "kademeli.csv")
k["giris"] = (k.E // 100).astype(str) + "-" + (k.E % 100).astype(str).str.zfill(2)
k = k[["win", "giris", "p", "h", "pvdiv_cpi", "drip_real", "mkt_real", "dep_bench_real"]].rename(columns={"win": "donem", "p": "portfoy", "h": "ufuk"})
k.round(4).to_csv(O / "kademeli.csv", index=False)

# 5. giris portfoyleri
hl = []
for E, dn in DON.items():
    for p in ["A", "B", "C"]:
        for r in s[E]["port"][p]["entry_table"]:
            nd = s[E]["port"][p]["no_div_years"].get(r["k"], [])
            hl.append(dict(donem=dn, portfoy=p, hisse=r["k"], fk=round(1 / r["ep"], 1) if r["ep"] and r["ep"] > 0 else None,
                           fd_favok=round(1 / r["ebitda_ev"], 1) if r["ebitda_ev"] and r["ebitda_ev"] > 0 else None,
                           netborc_favok=round(r["nd_ebitda"], 2) if r["nd_ebitda"] is not None else None,
                           roe=round(r["roe"], 3) if r["roe"] is not None else None, temettu_verimi=round(r["dy"], 3),
                           temettu_yili_5y=r["yrs_paid"], temettusuz_yil=len(nd)))
pf = pd.DataFrame(hl)
tr = lambda v, d: None if v is None or pd.isna(v) else (f"{v:.{d}f}").replace(".", ",")
pf["fk_g"] = [tr(v, 1) for v in pf.fk]; pf["fdf_g"] = [tr(v, 1) for v in pf.fd_favok]; pf["nd_g"] = [tr(v, 1) for v in pf.netborc_favok]
pf["roe_pct"] = (pf.roe * 100).round().astype("Int64"); pf["dy_pct"] = (pf.temettu_verimi * 100).round().astype("Int64")
pf.to_csv(O / "portfoyler.csv", index=False)

# 6. bugunun fotografi
sn = pd.read_csv(R.parent / "analiz" / "snapshot_monthly.csv")
def g(ym, c): return float(sn.loc[sn.ym == ym, c].iloc[0])
snap = [
    dict(gosterge="USD bazli XU100, 36 aylik zirveden", bugun=round(g(202612, "dd36"), 3), ara2018=round(g(201812, "dd36"), 3), oca2014=round(g(201401, "dd36"), 3), birim="oran"),
    dict(gosterge="Medyan F/K (karli sirketler)", bugun=round(g(202610, "pe_med_pos"), 1), ara2018=round(g(201812, "pe_med_pos"), 1), oca2014=round(g(201401, "pe_med_pos"), 1), birim="kat"),
    dict(gosterge="Medyan PD/DD", bugun=round(g(202610, "pb_med"), 2), ara2018=round(g(201812, "pb_med"), 2), oca2014=round(g(201401, "pb_med"), 2), birim="kat"),
    dict(gosterge="Piyasanin 12 aylik temettu verimi", bugun=round(g(202610, "dy_vw"), 3), ara2018=round(g(201812, "dy_vw"), 3), oca2014=round(g(201401, "dy_vw"), 3), birim="oran"),
]
fx = pd.read_csv(R.parent / "data" / "bt_long" / "fx_monthly.csv").set_index("ym").dep3m_pct
snap.append(dict(gosterge="3 aylik mevduat faizi", bugun=round(fx[202610] / 100, 3), ara2018=round(fx[201812] / 100, 3), oca2014=round(fx[201401] / 100, 3), birim="oran"))
sd = pd.DataFrame(snap)
for c in ["bugun", "ara2018", "oca2014"]:     # ekranda: oranlar tam sayi %, katlar 1 ondalik
    sd[c + "_g"] = [str(int(round(v * 100))) + "%" if b == "oran" else str(v).replace(".", ",") for v, b in zip(sd[c], sd.birim)]
sd.to_csv(O / "bugun.csv", index=False)
k2 = pd.read_csv(O / "kademeli.csv"); k2["pvdiv_pct"] = (k2.pvdiv_cpi * 100).round().astype(int); k2.to_csv(O / "kademeli.csv", index=False)
for f in sorted(O.glob("*.csv")):
    print(f.name, f.stat().st_size, "bayt")
