"""Exercise the display entry point on invented results, never the project's data."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def run_show(tmp_path):
    script = tmp_path / "analiz" / "show.py"
    script.parent.mkdir()
    shutil.copyfile(Path(__file__).resolve().parents[1] / "analiz" / "show.py", script)
    results = tmp_path / "sonuc"
    results.mkdir()
    # A throwaway, invented row only for the script's final groupby/pivot.
    (results / "kademeli.csv").write_text(
        "win,E,p,h,drip_real,drip_usd,price_real,pvdiv_cpi,pvdiv_tl,pvdiv_usd,"
        "mkt_real,mkt_usd,dep_bench_real\n2018,201812,A,5y,1,1,1,0,0,0,1,1,1\n",
        encoding="utf-8",
    )
    units = {"nom": 3.0, "real": 1.35, "usd": 1.05}
    pv = {"tl": 0.30, "cpi": 0.15, "usd": 0.10}
    horizon = {
        "values": dict.fromkeys(["V_drip", "V_price", "V_dep"], units),
        "pv_div": pv,
        "locked_share": dict.fromkeys(pv, 0.0),
    }

    def run(scenario):
        port = {
            "codes": ["SYN"],
            "entry_dy": 0.0,
            "drawdown": {},
            "yearly_div": [],
            "no_div_years": {},
            "horizons": {"1y": horizon, "5y": {**horizon, "noRR_pe": scenario}},
        }
        entry = {
            "stats": {},
            "port": dict.fromkeys("ABC", port),
            "bench": {},
            "bench_dd": {},
        }
        (results / "ozet.json").write_text(
            json.dumps(dict.fromkeys(["201812", "201401"], entry)), encoding="utf-8"
        )
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(script)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    return run


# Starting capital 100, fixed-multiple price 200 vs observed 300.
# Discounting 200 by 0.60 / 0.45 / 0.35 gives terminal PV factors of 1.20 / 0.90 / 0.70.
# Add net cash-flow PV factors 0.30 / 0.15 / 0.10 for the three total PV figures.
SCENARIO = {
    "price_nom": 2.0,
    "actual_price_nom": 3.0,
    "other_share": 0.0,
    "pvtotal_tl": 1.50,
    "pvtotal_cpi": 1.05,
    "pvtotal_usd": 0.80,
    "pvterm_tl": 1.20,
    "pvterm_cpi": 0.90,
    "pvterm_usd": 0.70,
}


def test_show_reads_current_scenario_schema(run_show):
    result = run_show(SCENARIO)
    assert result.returncode == 0, result.stderr
    row = next(
        line for line in result.stdout.splitlines() if line.lstrip().startswith("5y ")
    )
    assert "PV toplam (TL/TÜFE/USD) 1.50/1.05/0.80" in row
    assert "PV terminal (TL/TÜFE/USD) 1.20/0.90/0.70" in row
    assert "fiyat nominal: sabit F/K 2.00, gözlenen 3.00" in row


def test_show_marks_horizon_without_scenario(run_show):
    result = run_show(SCENARIO)
    assert result.returncode == 0, result.stderr
    row = next(
        line for line in result.stdout.splitlines() if line.lstrip().startswith("1y ")
    )
    assert "noRR: senaryo yok" in row


def test_present_but_incomplete_scenario_is_not_displayed_as_nan(run_show):
    incomplete = {k: v for k, v in SCENARIO.items() if k != "pvterm_usd"}
    result = run_show(incomplete)
    assert result.returncode != 0
    assert "pvterm_usd" in result.stderr
