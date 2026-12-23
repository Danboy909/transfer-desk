"""Checks on the published January 2027 forecasts and the scoring script."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from score_january import score  # noqa: E402

P = ROOT / "predictions"
f = pd.read_csv(P / "january_2027.csv")


def test_forecasts_unchanged_since_publication():
    assert hashlib.sha256((P / "january_2027.csv").read_bytes()).hexdigest() == json.loads((P / "january_2027_meta.json").read_text())["sha256"]


def test_every_player_has_three_sensible_prices():
    fees = f[["fee_premier_league_m", "fee_other_big5_m", "fee_ned_por_bel_m"]]
    assert f.player_id.is_unique and fees.notna().all().all() and (fees > 0).all().all() and fees.max().max() < 300
    assert (f.fee_premier_league_m > f.fee_ned_por_bel_m).mean() > .95


def results(tmp_path, rows):
    path = tmp_path / "r.csv"
    pd.DataFrame(rows, columns=["player_id", "buyer", "buyer_league", "fee_m", "source_url"]).to_csv(path, index=False)
    return path


def test_scoring_uses_the_price_for_the_actual_buyer(tmp_path):
    a, b = f.iloc[0], f.iloc[1]
    table, s = score(results(tmp_path, [[a.player_id, "x", "GB1", a.fee_premier_league_m, ""], [b.player_id, "y", "NL1", b.fee_ned_por_bel_m, ""], [-1, "z", "ES1", 5, ""]]))
    assert s["deals_scored"] == 2 and s["not_in_forecast_file"] == 1 and s["model_typical_error_pct"] == 0


def test_scoring_refuses_edited_forecasts_and_bad_rows(tmp_path):
    good = results(tmp_path, [[f.iloc[0].player_id, "x", "GB1", 5, ""]])
    shutil.copy(P / "january_2027_meta.json", tmp_path)
    (tmp_path / "january_2027.csv").write_text((P / "january_2027.csv").read_text().replace("0", "1", 1))
    with pytest.raises(AssertionError, match="changed after"):
        score(good, tmp_path)
    with pytest.raises(AssertionError, match="outside"):
        score(results(tmp_path, [[1, "x", "SA1", 5, ""]]))
