# Transfer Desk

What is a footballer worth, and which clubs overpay? A SQL, econometrics and machine-learning
study of transfers into eight European leagues: Premier League, La Liga, Serie A, Bundesliga,
Ligue 1, Eredivisie, Liga Portugal and the Belgian Pro League.

**[Open the interactive site](https://danboy909.github.io/transfer-desk/)**, with a squad builder that finds the best XI for any budget. The two-page write-up is in
[docs/research_brief.md](docs/research_brief.md).

## What it found

| Question | Answer |
| --- | --- |
| Do Spanish clubs spend better than English clubs? | They pay about 58% less for a comparable player and hold 37% more value per euro after a year. But their signings gain 21% less value, and German clubs pay just as little. England is the outlier. |
| How much does age matter? | A lot. For equal performance, a 20-year-old attacker costs about twice what a 24-year-old does, and a 30-year-old about half. Typical market value starts falling at 27. |
| Is there a homegrown premium? | None detected once players are comparable (−6%, 95% CI −21% to +13%). A premium under about 29% could go unnoticed in this sample. |

## What it does with that

| Test | Result |
| --- | --- |
| Buy the model's 20 favourite under-24s every summer, 2020 to 2025 | Their market value rose 66% a year on average, against 35% for all similar players. Ahead in 5 of 6 years. |
| Does that show up in real fees? | Partly. In 767 later sales, the third the model liked most sold for 25% above their earlier price (median), the third it liked least for 0%. |
| Which leagues get their money back? | Per €1 spent in 2021/22 to 2024/25, sales plus current value come to €1.91 in Belgium, €1.74 in Portugal and €0.97 in England. |
| What is a move to a big league worth? | Dutch, Portuguese and Belgian clubs get about 46% more from a big-five buyer for a player of the same age, form and market value (95% CI 18% to 79%). |

The first row uses Transfermarkt prices and ignores wages, agents and whether a player would move. It is a test of the model, not a strategy anyone could run.

## Forecasts for January 2027

Before the January 2027 window opened, this project fixed a fee forecast for all 2,370 players, along with the scoring rules. They will be scored in February, whatever the result: [predictions/](predictions/README.md).

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/build.py          # download (~65 MB, once) and build the database
.venv/bin/python src/econometrics.py   # the three questions
.venv/bin/python src/models.py         # valuation models and backtests (~30 s)
.venv/bin/python src/market.py         # fund backtest, club trading, money flows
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
| `sql/07_market.sql` | What became of every paid signing, and money flows between leagues |
| `src/econometrics.py` | Regressions on ln(fee), clustered by buying club, with robustness checks |
| `src/models.py` | LightGBM valuation, season-by-season testing, SHAP breakdowns, club ranking |
| `src/market.py` | Fund backtest against random picks, resale check, club trading, big-league premium |
| `src/predict_january.py`, `src/score_january.py` | Makes the January 2027 forecasts, then scores them |
| `site/` | Static website, no server needed |
| `tests/` | Known deals, no future information, honest ranges, stable results |

## Data decisions and limits

- **Source:** [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets), frozen in July 2026. Complete through season 2025/26. Market values are Transfermarkt estimates, not sale prices.
- **Survivorship bias.** The source has almost no transfer history for players who stopped before 2023. Coverage of regular players is 45% in 2016/17, 85% in 2021/22 and 91% or more from 2022/23. Fee results therefore start in 2021/22 (`in_model_sample`).
- **Contract length is not available historically.** It is missing from the fee model, and only today's contracts are shown in the player screen.
- **League price levels drift.** La Liga values stood still after 2021 while Premier League values rose about 40%. The player model is calibrated to each league's current level, otherwise it calls most of La Liga undervalued.
- **A leak found and fixed.** The 2019/20 season ran into August because of COVID, so matches after 30 June were leaking into that year's features. It inflated the first fund year from +94% to +136%. All features now stop at 30 June, and a test guards it. The January 2027 forecasts were published before this fix and stay as they were.
- **Homegrown is estimated** from career history (about 3 seasons at an English or Welsh club before 21). It follows training, not passport.
- **Loans** are recorded in the source as a fee of 0. A zero-fee move that is later reversed is labelled a loan.
- **Prior market value** is the last valuation at least 30 days before the deal.
- **Performance data is minutes, goals and assists.** It says little about defenders and goalkeepers.
- **Undisclosed fees** are excluded, and are more common in the smaller leagues.
- **These are associations, not causal effects.**
