"""Elle secim ekrani icin veri: giris tarihinde bilinen oranlar, son 12 ay satis/FAVOK/net kar serileri,
yillik temettu gecmisi ve duzeltilmis fiyat. Cikti: elle_secim/web/aday_{E}.json (kayit basina bir satir).

Kullanim (klasor kokunden):  python analiz/secim_ekrani.py 201812
"""
import sys, json, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from screen import Data, screen
from common import *

def num(v, d=2):
    if v is None: return None
    try: v = float(v)
    except (TypeError, ValueError): return None
    return None if (math.isnan(v) or math.isinf(v)) else round(v, d)

def main(E):
    dat = Data(); Ed = ym_end(E)
    r = screen(dat, E); x = r["all"].copy()
    u = pd.read_csv(D / "bt_long" / "univ.csv").set_index("k").s
    key = pd.read_csv(W / f"kor_anahtar_{E}.csv").set_index("Kod").No
    F = dat.fund[dat.fund.pbd <= Ed]
    ca = dat.ca[dat.ca.date <= Ed]
    px = dat.px[(dat.px.ym <= E) & (dat.px.ym >= ym_add(E, -71))]
    pxd = {k: g.set_index("ym") for k, g in px.groupby("k")}
    me_cut = x.me.quantile([1 / 3, 2 / 3]).values
    yms = [ym_add(E, -i) for i in range(59, -1, -1)]
    out = []
    for _, s in x.iterrows():
        k = s.k; p = pxd.get(k)
        c = ca[ca.kod == k]
        # duzeltilmis fiyat (bedelsiz/bedelli/temettu duzeltmeli, son deger = giris fiyati)
        adj = []
        for ym in yms:
            raw = p.raw.get(ym) if p is not None else None
            if raw is None or pd.isna(raw) or raw <= 0: adj.append(None); continue
            later = c[c.date > ym_end(ym)]
            adj.append(num(raw / np.prod(later.split.values) if len(later) else raw, 3))
        def ret(n):
            a, b = adj[-1 - n], adj[-1]
            return None if a is None or b is None else num((b / a - 1) * 100, 1)
        last36 = [v for v in adj[-36:] if v is not None]
        dd = num((adj[-1] / max(last36) - 1) * 100, 1) if last36 and adj[-1] else None
        # son 12 ceyrek, son 12 ay toplamlari
        f = F[F.k == k].sort_values("q").drop_duplicates("q", keep="last").tail(12)
        qs = [f"{q // 10}/{(q % 10) * 3}" for q in f.q]
        mn = lambda col: [num(v / 1e6, 2) for v in f[col]]
        # yillik temettu (brut): toplam tutar, verim, dagitim orani
        dv = []
        for y in range(E // 100 - 9, E // 100 + 1):
            e = c[(c.date.dt.year == y) & (c.dps > 0)]
            tot, yl, ok = 0.0, 0.0, True
            for _, ev in e.iterrows():
                pm = ym_add(int(ev.ym), -1)
                sh = p.shares.get(pm) if p is not None else None
                rw = p.raw.get(pm) if p is not None else None
                if sh is None or pd.isna(sh) or sh <= 0: ok = False
                else: tot += ev.dps * sh
                if rw is not None and pd.notna(rw) and rw > 0: yl += ev.dps / rw
            fy = F[(F.k == k) & (F.q == (y - 1) * 10 + 4)]
            nk = fy.nk.iloc[0] if len(fy) else np.nan
            pay = tot / nk * 100 if (ok and tot > 0 and pd.notna(nk) and nk > 0) else None
            dv.append([y, num(tot / 1e6, 2) if ok else None, num(yl * 100, 1), num(pay, 0)])
        nb = (0 if pd.isna(s.fb) else s.fb) - (0 if pd.isna(s.cash) else s.cash)
        out.append(dict(
            k=k, no=key.get(k), s=u.get(k, "Holding" if k in HOLD else "Diğer"),
            bg="Küçük" if s.me <= me_cut[0] else ("Orta" if s.me <= me_cut[1] else "Büyük"),
            px=num(s.raw, 2), me=num(s.me / 1e6, 0),
            fk=num(1 / s.ep, 1) if s.ep > 0 else None,
            pddd=num(s.me / s.oz, 2) if pd.notna(s.oz) and s.oz > 0 else None,
            fdf=num(1 / s.ebitda_ev, 1) if pd.notna(s.ebitda_ev) and s.ebitda_ev > 0 else None,
            nbf=num(s.nd_ebitda, 2), roe=num(s.roe * 100, 1), dy=num(s.dy * 100, 1), yp=int(s.yrs_paid),
            gs=num(s.g_sales * 100, 1), gf=num(s.g_ebitda * 100, 1), fcf=num(s.fcfy * 100, 1),
            kar=bool(s.f_profit), liq=num(s.liq / 1e6, 2), r1=ret(12), r3=ret(36), dd=dd,
            sat_t=num(s.sat / 1e6, 1), fv_t=num(s.ebitda / 1e6, 1), nk_t=num(s.nk / 1e6, 1),
            oz=num(s.oz / 1e6, 1), nb=num(nb / 1e6, 1),
            q=f"{int(s.q) // 10}/{(int(s.q) % 10) * 3}",
            qs=qs, sat=mn("sat"), fv=mn("ebitda"), nk=mn("nk"), dv=dv, pa=adj))
    dst = ROOT / "elle_secim" / "web"; dst.mkdir(parents=True, exist_ok=True)
    with open(dst / f"aday_{E}.json", "w", encoding="utf-8") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in out) + "\n]\n")
    print(len(out), "kayit ->", dst / f"aday_{E}.json", f"{(dst / f'aday_{E}.json').stat().st_size / 1024:.0f} KB")
    print("fiyat ay basi:", yms[0], "son:", yms[-1])

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 201812)
