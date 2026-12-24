"""Checks on the cash-flow value of a signing."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import worth as W

need_data = pytest.mark.skipif(not (ROOT / "data" / "transfers.duckdb").exists() or not (ROOT / "data" / "worth.csv").exists(), reason="needs the built database")


@pytest.fixture(scope="module")
def table():
    return W.tables(W.con())


@pytest.fixture(scope="module")
def money():
    return pd.read_csv(ROOT / "data/ref/pl_money.csv").assign(i=lambda d: d.season).set_index("i")


@need_data
def test_tables_match_real_seasons(table):
    assert (table.groupby("season").size() == 20).all()
    top = table[table.pos == 1].set_index("season").pts
    assert top[2017] == 100 and top[2018] == 98 and top[2015] == 81      # Man City, Man City, Leicester


@need_data
def test_more_points_never_cost_money(table, money):
    x, y = W.money_curve(table, money.loc[2018])
    assert (np.diff(y) >= 0).all()
    # by hand, champions: 20 places x GBP 1.92m x 1.16 + EUR 96m from the next Champions League, a year later
    assert y[100] == pytest.approx(20 * 1.92 * 1.16 + 96 / 1.1, abs=1.5)
    assert W.expected_money(np.array([50.0]), 8.0, (x, y))[0] < W.expected_money(np.array([51.0]), 8.0, (x, y))[0]


@need_data
def test_relegation_costs_tens_of_millions(table, money):
    assert 60 < W.relegation_cost(table, money.loc[2018]) < 180


@need_data
def test_value_adds_up_and_uses_no_transfermarkt_value():
    d = pd.read_csv(ROOT / "data" / "worth.csv")
    assert np.allclose(d.worth, d.results + d.resale - d.wages, atol=0.01)
    assert (d.results >= 0).all() and (d.wages >= 0).all() and (d.points >= 0).all()
    assert ((d.lo <= d.worth) | (d.worth < d.lo + 5)).all() and (d.lo <= d.hi).all()
    assert d.transfer_id.is_unique
    code = (ROOT / "src" / "worth.py").read_text()
    assert "pre_value_eur" not in code and "valuations" not in code.replace("Transfermarkt valuation", "")


@need_data
def test_models_only_see_earlier_seasons():
    """Changing everything from a season on must not change that season's values."""
    c = W.con()
    L, d = W.load(c), W.signings(c)
    d = d[(d.season == 2019) & d.ov.notna() & d.club_id.isin(L["tables"].club)].head(20).reset_index(drop=True)
    a = W.value_season(2019, d, L)
    cut = {**L, "fees": L["fees"].assign(y=lambda x: x.y.where(x.season < 2019, 999.0)), "exits": L["exits"].assign(paid=lambda x: x.paid.where(x.season < 2019, 0)),
           "steps": L["steps"].assign(d=lambda x: x.d.where(x.season + 1 < 2019, 50.0)), "minutes": L["minutes"].assign(share=lambda x: x.share.where(x.s2 < 2019, 0.0))}
    b = W.value_season(2019, d, cut)
    assert np.allclose(a.worth, b.worth)


def test_published_test_result_is_honest():
    f = ROOT / "results" / "worth_test.json"
    r = json.loads(f.read_text())
    e = r["edge"]["money_back"]
    assert e["lo"] <= e["r"] <= e["hi"]
    assert r["totals_m"]["worth"] == pytest.approx(r["totals_m"]["results"] + r["totals_m"]["resale"] - r["totals_m"]["wages"], abs=3)


def test_fame_ceiling_is_marked_unusable_and_growth_adds_up():
    r = json.loads((ROOT / "results" / "worth.json").read_text())
    assert r["ceiling_usable"] is False and len(r["showcase"]) == 12
    for x in r["showcase"]:
        paid = x["growth_needed_pct"] / 100 * x["income"] * (1 / 1.1 + 1 / 1.1 ** 2 + 1 / 1.1 ** 3)
        assert paid == pytest.approx(max(x["fee"] - x["worth"], 0), abs=0.6)


def test_page_numbers_match_the_full_model():
    """The sliders use one average path instead of 400 random ones. They must land close to the full model."""
    r = json.loads((ROOT / "results" / "worth_page.json").read_text())
    ann = sum(1 / (1 + r["rate"]) ** k for k in (1, 2, 3))
    assert len(r["deals"]) == 12 and r["years"] == 3
    for x in r["deals"]:
        e = x["expected"]
        gain = np.interp(max(0, e["rating"] - x["backup"]) * e["share"] * x["rate"], np.arange(len(x["gain"])) * r["step"], x["gain"])
        assert gain * ann - x["wages"] + e["resale"] / 1.1 ** 3 == pytest.approx(x["model"]["worth"], abs=2)
        assert x["gain"][0] == 0 and (np.diff(x["gain"]) >= 0).all()
        assert 0 <= x["real"]["share"] <= 1 and 60 < x["real"]["rating"] < 95
