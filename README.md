# Transfer Desk

What is a footballer worth, and which clubs overpay? A SQL, econometrics and machine-learning
study of transfers into eight European leagues: Premier League, La Liga, Serie A, Bundesliga,
Ligue 1, Eredivisie, Liga Portugal and the Belgian Pro League.

**Open `site/index.html` for the interactive version.** The two-page write-up is in
[docs/research_brief.md](docs/research_brief.md).

## What it found

| Question | Answer |
| --- | --- |
| Do Spanish clubs spend better than English clubs? | They pay about 58% less for a comparable player and hold 37% more value per euro after a year. But their signings gain 21% less value, and German clubs pay just as little. England is the outlier. |
| How much does age matter? | A lot. For equal performance, a 20-year-old attacker costs about twice what a 24-year-old does, and a 30-year-old about half. Typical market value starts falling at 27. |
| Is there a homegrown premium? | None detected once players are comparable (−6%, 95% CI −21% to +13%). A premium under about 29% could go unnoticed in this sample. |

## Forecasts for January 2027

Before the January 2027 window opened, this project fixed a fee forecast for all 2,370 players, along with the scoring rules. They will be scored in February, whatever the result: [predictions/](predictions/README.md).

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/build.py          # download (~65 MB, once) and build the database
.venv/bin/python src/econometrics.py   # the three questions
.venv/bin/python src/models.py         # valuation models and backtests (~30 s)
.venv/bin/python src/export_site.py    # refresh the website's data
.venv/bin/python -m pytest             # data and result checks
```

LightGBM on a Mac may need `brew install libomp`.

## Layout

| Path | What it does |
| --- | --- |
| `sql/01_raw.sql` | Loads the source files untouched |
| `sql/02_warehouse.sql` | Normalised tables: leagues, clubs, club_seasons, players, player_seasons, valuations, transfers |
| `sql/03_features.sql` | What was known before each transfer: form, league strength, homegrown status |
| `sql/04_outcomes.sql` | What happened after: value one and two years later |
| `sql/05_player_model.sql` | One row per player per season for the valuation model |
| `sql/06_january.sql` | Past deals seen through six-month-old data, to match the January forecast |
| `src/econometrics.py` | Regressions on ln(fee), clustered by buying club, with robustness checks |
| `src/models.py` | LightGBM valuation, season-by-season testing, SHAP breakdowns, club ranking |
| `src/predict_january.py`, `src/score_january.py` | Makes the January 2027 forecasts, then scores them |
| `site/` | Static website, no server needed |
| `tests/` | Known deals, no future information, honest ranges, stable results |

## Data decisions and limits

- **Source:** [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets), frozen in July 2026. Complete through season 2025/26. Market values are Transfermarkt estimates, not sale prices.
- **Survivorship bias.** The source has almost no transfer history for players who stopped before 2023. Coverage of regular players is 45% in 2016/17, 85% in 2021/22 and 91% or more from 2022/23. Fee results therefore start in 2021/22 (`in_model_sample`).
- **Contract length is not available historically.** It is missing from the fee model, and only today's contracts are shown in the player screen.
- **League price levels drift.** La Liga values stood still after 2021 while Premier League values rose about 40%. The player model is calibrated to each league's current level, otherwise it calls most of La Liga undervalued.
- **Homegrown is estimated** from career history (about 3 seasons at an English or Welsh club before 21). It follows training, not passport.
- **Loans** are recorded in the source as a fee of 0. A zero-fee move that is later reversed is labelled a loan.
- **Prior market value** is the last valuation at least 30 days before the deal.
- **Performance data is minutes, goals and assists.** It says little about defenders and goalkeepers.
- **Undisclosed fees** are excluded, and are more common in the smaller leagues.
- **These are associations, not causal effects.**
