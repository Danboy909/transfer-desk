"""Checks on the published results. Run after src/econometrics.py and src/models.py."""
from pathlib import Path
import json
import math
import pytest

R = Path(__file__).resolve().parent.parent / "results"
econ, models, players, clubs = (json.loads((R / f"{n}.json").read_text()) for n in ["econometrics", "models", "players", "clubs"])


def test_valuation_breakdown_adds_up_to_the_model_value():
    for p in players["players"]:
        total = math.log(players["base_m"]) + sum(p["parts"])
        assert abs(math.exp(total) - p["model"]) <= 0.02 * p["model"] + 0.02, p["name"]


def test_no_league_is_systematically_mispriced():
    # guards against the stale league premium that once made all of La Liga look 40% cheap
    assert all(abs(v) < 2 for v in models["median_gap_by_league_2025_26_pct"].values())


def test_model_beats_simple_baselines_in_every_test_season():
    for season, t in models["player_tests"].items():
        assert t["lightgbm"]["median_abs_pct_error"] < t["ridge"]["median_abs_pct_error"] < t["league_average"]["median_abs_pct_error"], season


def test_80_percent_range_is_honest():
    assert 76 <= models["range_80_actual_coverage_pct"] <= 84


def test_screen_worked_in_every_season_and_price_bracket():
    s = models["screen_like_for_like"]
    assert min(s["top_minus_bottom_by_season_pct"].values()) > 0
    assert min(s["top_fifth_excess_pct"].values()) > 0


@pytest.mark.parametrize("check", list(econ["q1_spain_vs_england"]))
def test_spain_pays_less_in_every_specification(check):
    assert econ["q1_spain_vs_england"][check]["hi"] < 0


def test_no_homegrown_premium_once_players_are_comparable():
    for name, r in econ["q3_homegrown"].items():
        if name != "raw gap":
            assert r["lo"] < 0 < r["hi"], name


def test_clubs_have_enough_deals():
    assert min(c["deals"] for c in clubs) >= 8


def test_spain_gap_survives_comparing_the_same_player():
    r = econ["q1_same_player"]["same player"]
    assert all(r[k]["hi"] < 0 for k in ["ES1", "IT1", "L1", "FR1"])


def test_longer_contracts_cost_more():
    for spec in econ["contract_effect"].values():
        assert 0 < spec["1 to 2"]["lo"] and spec["1 to 2"]["pct"] < spec["2 to 3"]["pct"] < spec["over 3"]["pct"]


def test_results_contain_no_missing_numbers():
    assert not [f.name for f in R.glob("*.json") if "NaN" in f.read_text()]


def test_myth_verdicts_are_corrected_for_multiple_tests():
    m = json.loads((R / "myths.json").read_text())
    assert len(m["myths"]) == 9 and all(r["p_corrected"] >= r["p"] for r in m["myths"])
    assert all(r["lo"] <= r["pct"] <= r["hi"] for r in m["myths"])
