import json
from pathlib import Path

import pandas as pd


def format_no_rr(scenario):
    if scenario is None:
        return "noRR: senaryo yok"

    def pv_line(prefix, label):
        amounts = "/".join(f"{scenario[f'{prefix}_{basis}']:.2f}" for basis in ("tl", "cpi", "usd"))
        return f"PV {label} (TL/TÜFE/USD) {amounts}"

    return (
        f"noRR {pv_line('pvtotal', 'toplam')} | {pv_line('pvterm', 'terminal')} | "
        f"fiyat nominal: sabit F/K {scenario['price_nom']:.2f}, gözlenen {scenario['actual_price_nom']:.2f}"
    )


R = Path(__file__).resolve().parent.parent / "sonuc"
with (R / "ozet.json").open(encoding="utf-8") as file:
    s = json.load(file)
for E in ["201812", "201401"]:
    print("=====", E, s[E]["stats"])
    for p in ["A", "B", "C"]:
        P = s[E]["port"][p]
        print("--", p, " ".join(P["codes"]), f"giris verimi {P['entry_dy']:.3f}")
        for h, v in P["horizons"].items():
            vv = v["values"]
            print(f"  {h:5} drip nom {vv['V_drip']['nom']:.2f} real {vv['V_drip']['real']:.2f} usd {vv['V_drip']['usd']:.2f} | fiyat real {vv['V_price']['real']:.2f} usd {vv['V_price']['usd']:.2f} | dep real {vv['V_dep']['real']:.2f} | "
                  f"PVdiv tl {v['pv_div']['tl']:.3f} cpi {v['pv_div']['cpi']:.3f} usd {v['pv_div']['usd']:.3f} | kesin tl {v['locked_share']['tl']:.2f} cpi {v['locked_share']['cpi']:.2f} usd {v['locked_share']['usd']:.2f} | "
                  f"{format_no_rr(v.get('noRR_pe'))}")
        print("  dd", {k: (round(v['real'][0], 3), v['real'][1], round(v['usd'][0], 3), v['usd'][1]) for k, v in P["drawdown"].items()})
        print("  yillik", [(r["yr"], round(r["real"], 2), round(r["usd"], 2)) for r in P["yearly_div"]])
        print("  temettusuz yillar", {k: v for k, v in P["no_div_years"].items() if v})
    for h, v in s[E]["bench"].items():
        print("  BENCH", h, {c: (round(x["real"], 2), round(x["usd"], 2)) for c, x in v.items()})
    print("  BENCH dd", s[E]["bench_dd"])
k = pd.read_csv(R / "kademeli.csv")
print(k.groupby(["win", "p", "h"])[["drip_real", "drip_usd", "price_real", "pvdiv_cpi", "pvdiv_tl", "pvdiv_usd", "mkt_real", "mkt_usd", "dep_bench_real"]].median().round(2).to_string())
print(k[k.h == "5y"].pivot_table(index=["win", "E"], columns="p", values=["drip_real", "pvdiv_cpi"]).round(2).to_string())
