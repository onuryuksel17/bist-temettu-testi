"""Motor dogrulamasi: stopajsiz, yeniden yatirimli (DRIP) toplam getiri vs QMJ setindeki aylik toplam getiri zinciri."""
import engine
from screen import Data
from engine import *
engine.tax_rate = lambda d: 0.0
dat = Data(); ctx = Ctx(dat)
me = pd.read_csv(D / "bt_long" / "me_monthly.csv", usecols=["k", "ym", "ret"]).set_index(["k", "ym"]).ret
rows = []
for k in ["TUPRS", "EREGL", "TOASO", "AYGAZ", "TTRAK", "CIMSA", "EGEEN", "VESBE", "ALKIM", "ISDMR", "PETUN", "ADEL"]:
    for E, T in [(201401, 201812), (201812, 202212), (201812, 202610)]:
        p, c = simulate_stock(ctx, k, E, T, 100.0, reinvest=True)
        tr_eng = p.val.iloc[-1] / 100
        r = [me.get((k, ym), np.nan) for ym in p.ym]
        tr_me = np.prod([1 + x for x in r if pd.notna(x)]); nn = sum(pd.isna(x) for x in r)
        rows.append((k, E, T, round(tr_eng, 3), round(tr_me, 3), round(tr_eng / tr_me - 1, 4), nn))
v = pd.DataFrame(rows, columns=["k", "E", "T", "motor", "qmj_ret", "fark", "eksik_ay"])
print(v.to_string(index=False))
print("mutlak fark medyan:", v.fark.abs().median(), " >%3:", (v.fark.abs() > 0.03).sum(), "/", len(v))
# birlesme kontrolu
for tgt, acq in [("TRKCM", "SISE"), ("SODA", "SISE"), ("BOLUC", "OYAKC"), ("UNYEC", "OYAKC")]:
    print(tgt, acq, ctx.merge_ratio(tgt, acq))
