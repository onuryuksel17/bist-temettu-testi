"""Elle secim: giris tarihindeki aday listesini uretir ve secilen portfoyu ayni motorla calistirir.

Kullanim (klasor kokunden):
  python analiz/elle_secim.py liste 201812              -> elle_secim/aday_listesi_201812.xlsx (isimli) ve kor_liste_201812.xlsx (kodlar gizli)
  python analiz/elle_secim.py calistir 201812 EREGL TUPRS ...   (veya kor listedeki numaralar: K012 K045 ...)
Listede yalniz giris tarihinde bilinen bilgiler var (o gune kadar yayimlanmis finansallar, o gunku fiyat).
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from screen import Data, screen
from engine import *

OUT = ROOT / "elle_secim"; OUT.mkdir(exist_ok=True)
T = 202610

def md(df):
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)

def aday_tablosu(dat, E):
    r = screen(dat, E); x = r["all"].copy()
    u = pd.read_csv(D / "bt_long" / "univ.csv").set_index("k").s
    x["Sektör"] = x.k.map(u).fillna(pd.Series(np.where(x.k.isin(HOLD), "Holding", "Diğer"), index=x.index))
    pct = lambda s: (s * 100).round(1)
    t = pd.DataFrame({
        "Kod": x.k, "Sektör": x["Sektör"],
        "Piyasa değeri (mn TL)": (x.me / 1e6).round(0),
        "F/K": (1 / x.ep).where(x.ep > 0).round(1),
        "FD/FAVÖK": (1 / x.ebitda_ev).where(x.ebitda_ev > 0).round(1),
        "Net borç/FAVÖK": x.nd_ebitda.round(2),
        "ROE %": pct(x.roe),
        "Temettü verimi % (son 12 ay)": pct(x.dy),
        "Son 5 yılda temettü ödenen yıl": x.yrs_paid,
        "Satış büyümesi USD % (3 yıl, yıllık)": pct(x.g_sales),
        "FAVÖK büyümesi USD % (3 yıl, yıllık)": pct(x.g_ebitda),
        "Serbest nakit akışı verimi %": pct(x.fcfy),
        "Son 3 yıl kesintisiz kâr": np.where(x.f_profit, "Evet", "Hayır"),
        "Günlük işlem hacmi (mn TL, 3 ay ort.)": (x.liq / 1e6).round(2),
        "Son finansal dönem": (x.q // 10).astype(str) + "/" + ((x.q % 10) * 3).astype(str),
    })
    return t.sort_values(["Sektör", "Piyasa değeri (mn TL)"], ascending=[True, False]).reset_index(drop=True)

def liste(dat, E):
    t = aday_tablosu(dat, E)
    t.to_excel(OUT / f"aday_listesi_{E}.xlsx", index=False)
    # kor liste: kod yerine rastgele numara, piyasa degeri yerine buyukluk grubu
    rng = np.random.default_rng(E)
    k = t.copy().sample(frac=1, random_state=int(E) % 9973).reset_index(drop=True)
    k.insert(0, "No", [f"K{i:03d}" for i in range(1, len(k) + 1)])
    k["Büyüklük"] = pd.qcut(k["Piyasa değeri (mn TL)"], 3, labels=["Küçük", "Orta", "Büyük"]).astype(str)
    (k[["No", "Kod"]]).to_csv(W / f"kor_anahtar_{E}.csv", index=False)
    kk = k.drop(columns=["Kod", "Piyasa değeri (mn TL)"])
    cols = ["No", "Sektör", "Büyüklük"] + [c for c in kk.columns if c not in ("No", "Sektör", "Büyüklük")]
    kk[cols].sort_values(["Sektör", "No"]).to_excel(OUT / f"kor_liste_{E}.xlsx", index=False)
    print(f"{len(t)} aday yazildi:", OUT / f"aday_listesi_{E}.xlsx", "ve", OUT / f"kor_liste_{E}.xlsx")

def calistir(dat, E, secim):
    ctx = Ctx(dat)
    if all(s.startswith("K") and s[1:].isdigit() for s in secim):
        key = pd.read_csv(W / f"kor_anahtar_{E}.csv").set_index("No").Kod
        codes = [key[s] for s in secim]
    else:
        codes = [s.upper() for s in secim]
    t = aday_tablosu(dat, E).set_index("Kod")
    eksik = [c for c in codes if c not in t.index]
    if eksik: raise SystemExit(f"Bu kodlar {E} evreninde yok ya da verisi eksik: {eksik}")
    res = run(dat, ctx, codes, E, T, label="elle"); m = res["m"].set_index("ym")
    s = json.load(open(ROOT / "sonuc" / "ozet.json", encoding="utf-8")).get(str(E))
    rows = []
    for h in [12, 36, 60, 84, 120, None]:
        ym = T if h is None else ym_add(E, h)
        if ym > T: continue
        r = m.loc[ym]; cf = m.loc[E, "cpi"] / r.cpi; name = "bugun" if h is None else f"{h // 12}y"
        div = r.pvdivonly_cpi / 100; term = (r.V_price * r.df_cpi + r.pvexit_cpi) / 100
        row = {"Ufuk": name, "Temettü reel (ana paranın %)": round(div * 100), "Kesinleşmiş pay %": round(div / (div + term) * 100),
               "Toplam reel getiri %": round((r.V_drip * cf / 100 - 1) * 100)}
        if s:
            for p in ["A", "B", "C"]:
                hz = s["port"][p]["horizons"].get(name)
                if hz:
                    row[f"{p} temettü %"] = round(hz["pv_divonly"]["cpi"] * 100)
                    row[f"{p} toplam %"] = round((hz["values"]["V_drip"]["real"] - 1) * 100)
            bz = s["bench"].get(name)
            if bz: row["Piyasa toplam %"] = round((bz["mkt_vw"]["real"] - 1) * 100)
        rows.append(row)
    o = pd.DataFrame(rows)
    giris = t.loc[codes, ["Sektör", "F/K", "FD/FAVÖK", "ROE %", "Temettü verimi % (son 12 ay)", "Son 5 yılda temettü ödenen yıl"]]
    print("Secilen hisseler (giris tarihindeki degerler):"); print(giris.to_string())
    print("\nOrtalama giris temettu verimi: %.1f%%" % giris["Temettü verimi % (son 12 ay)"].mean())
    print("\nSonuc (reel, TUFE ile giris gunune):"); print(o.to_string(index=False))
    with open(OUT / f"sonuc_{E}.md", "w", encoding="utf-8") as f:
        f.write(f"# Elle secim portfoyu, giris {E}\n\nHisseler: {', '.join(codes)}\n\n")
        f.write("## Giris tarihindeki degerler\n\n" + md(giris.reset_index()) + "\n\n")
        f.write("## Sonuc (reel; A/B/C ve piyasa ayni donemin mekanik portfoyleri)\n\n" + md(o) + "\n")
    res["CF"].to_csv(OUT / f"nakit_akislari_{E}.csv", index=False)
    print("\nYazildi:", OUT / f"sonuc_{E}.md")

if __name__ == "__main__":
    mode, E = sys.argv[1], int(sys.argv[2])
    dat = Data()
    if mode == "liste": liste(dat, E)
    else: calistir(dat, E, sys.argv[3:])
