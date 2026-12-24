# Transfer Desk

What is a footballer worth, and which clubs overpay? A SQL, econometrics and machine-learning
study of transfers into eight European leagues: Premier League, La Liga, Serie A, Bundesliga,
Ligue 1, Eredivisie, Liga Portugal and the Belgian Pro League.

**[Open the interactive site](https://danboy909.github.io/transfer-desk/)**, with a squad builder that finds the best XI for any budget. The two-page write-up is in
[docs/research_brief.md](docs/research_brief.md).

## What it found

| Question | Answer |
| --- | --- |
| Who makes money on players? | Counting real sale fees only, Premier League clubs got back 54 cents per €1 spent on players bought from 2013/14 to 2020/21. Dutch clubs got €1.70, Belgian €1.34 and Portuguese €1.29. |
| Do Spanish clubs spend better than English clubs? | They pay about 45% less for a comparable player (95% CI 32% to 56%), and 43% less for the *same* player bought at different times. But so do German clubs, and Spanish signings gain 15% less value. England is the outlier. |
| How much does age matter? | A lot. For equal performance, a 20-year-old attacker costs about 1.9 times what a 24-year-old does, and a 30-year-old 40% less. Clubs got back €1.45 per €1 spent on under-21s and €0.18 on players of 30 or older. |
| What is a year of contract worth? | One to two years left means a 45% higher fee than the final year. More than three years left means about double. |
| Is there a homegrown premium? | None detected (−6%, 95% CI −19% to +10%). A premium under about 24% could go unnoticed. |

## What it does with that

| Test | Result |
| --- | --- |
| Predict 2025/26 fees, unseen | Typical miss of 30%, against 35% for Transfermarkt's own price. |
| Buy the model's 20 favourite under-24s every summer, 2020 to 2025 | Their market value rose 74% a year on average, against 35% for all similar players. Ahead in 6 of 6 years, though 2024 was a dead heat. |
| Does that show up in real fees? | Not proven. In 786 later sales, the third the model liked most sold for 18% above their earlier price and the third it liked least for 8%, but luck can't be ruled out. |
| What is a move to a big league worth? | Dutch, Portuguese and Belgian clubs get about 52% more from a big-five buyer for a player of the same age, form, contract and market value (95% CI 31% to 77%). |

The fund uses Transfermarkt prices and ignores wages, agents and whether a player would move. It is a test of the model, not a strategy anyone could run.

## Transfer myths, tested

Same buying club, same kind of player, same contract and market value: is the fee any higher? Verdicts are corrected for running nine tests.

| People say | Result |
| --- | --- |
| Clubs pay extra for Brazilians | Looks true: +15%. Argentines show the same, and it fades above €5m. |
| Clubs overpay for a hot streak | Maybe: +13%, but it weakens when only known contracts are used. |
| Sell a star and everyone raises their price | Half true: +12% after a €20m+ sale, but also +5% *before* one. |
| January is a seller's market | No sign of it (−3%, 95% CI −11% to +5%). A cruder contract control had shown −17%, because January sales have half a year less left. |
| Replacing a sold star, deadline week, league rivals, left-footers, English players at English clubs | No sign of any premium: all between −1% and +1%. |

## What would you have to believe?

A discounted cash flow for 1,048 Premier League signings: prize money from extra points, plus resale, minus extra wages, over three seasons. It uses only what was known on the day and no Transfermarkt values.

- An extra league point earned about €4m in prize and European money. For the fees to pay off it would need to earn about €13m, and the gap stays between two and four times under every assumption tried.
- **It doesn't pick bargains.** The rules were published before the test. On 906 signings, the ones that looked cheap did no better than similar signings that looked expensive (rank correlation 0.02, 95% range −0.04 to 0.08).
- **Fame couldn't be priced.** Wikipedia views and commercial income both follow the size of the club, so the planned estimate was dropped.

The site turns it into sliders for twelve well-known deals. Rules and failures: [`data/ref/worth_rules.md`](data/ref/worth_rules.md).

## Sporting directors, graded

39 well-known people who ran recruitment, each signing compared with at least 15 similar ones at other clubs. The list and rules were [committed](data/ref/README.md) before any result was computed. The group comparisons, the random-stretch test and the playing-time score were added after seeing the first results.

| Question | Result |
| --- | --- |
| Are they better than average? | As a group, slightly. Their signings beat 53% of similar ones on money returned; random stretches at random clubs match that less than 1% of the time. |
| Is it them or their clubs? | The same 34 clubs scored 54% with them and 48% without (gap 6 points, 95% CI 3 to 9). Partly circular: people become well known because their signings worked. |
| Who is the best? | Can't be told. The highest score is 68%, and the highest of 39 random stretches is typically 64%. Nobody stands out from random stretches after correcting for 39 tests. |
| Do clubs keep it up? | No sign of it. Results up to 2018 say nothing about the next three years (correlation −0.01, 95% CI −0.20 to 0.18). |

## Forecasts for January 2027

Before the January 2027 window opened, this project fixed a fee forecast for all 2,370 players, along with the scoring rules. They will be scored in February, whatever the result: [predictions/](predictions/README.md).

A running score is on the [website](https://danboy909.github.io/transfer-desk/#january), using press fees until then: [predictions/live/](predictions/live/README.md). Replayed on January 2026's 41 deals, the model was closer than the June price in 28, with a typical error of 37% against 60%. (The figure published with the forecasts was 36%; a few records have been cleaned since.)

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/build.py          # download (~370 MB, once) and build the database
.venv/bin/python src/econometrics.py   # the three questions
.venv/bin/python src/models.py         # valuation models and backtests (~30 s)
.venv/bin/python src/market.py         # fund backtest, club trading, money flows
.venv/bin/python src/myths.py          # nine transfer myths
.venv/bin/python src/directors.py      # sporting directors, skill or luck
.venv/bin/python src/worth.py && .venv/bin/python src/worth_check.py && .venv/bin/python src/worth_sense.py   # cash-flow value, its test, other assumptions
.venv/bin/python src/worth_fame.py && .venv/bin/python src/worth_page.py   # needs src/fame.py first, which takes hours: Wikipedia limits anonymous scripts
.venv/bin/python src/live_january.py rehearse && .venv/bin/python src/live_january.py build   # January scoreboard
.venv/bin/python src/export_site.py    # refresh the website's data
.venv/bin/python -m pytest             # data and result checks
```

LightGBM on a Mac may need `brew install libomp`.

## Layout

| Path | What it does |
| --- | --- |
| `sql/01_raw.sql` | Loads the source files untouched |
| `sql/02_warehouse.sql` | Normalised tables: leagues, clubs, club_seasons, players, player_seasons, valuations, transfers |
| `src/sources.py` | Fetches and tidies the second transfer log, past contract dates, EA ratings and squad lists |
| `sql/02b_links.sql` | Matches players across sources by date of birth and name |
| `sql/03_features.sql` | What was known before each transfer: form, contract, rating, league strength, homegrown status |
| `sql/04_outcomes.sql` | What happened after: value one and two years later |
| `sql/05_player_model.sql` | One row per player per season for the valuation model |
| `sql/06_january.sql` | Past deals seen through six-month-old data, to match the January forecast |
| `sql/07_market.sql` | What became of every paid signing, and money flows between leagues |
| `src/econometrics.py` | Regressions on ln(fee), clustered by buying club, with robustness checks |
| `src/models.py` | LightGBM valuation, season-by-season testing, SHAP breakdowns, club ranking |
| `src/myths.py` | Nine transfer myths, each tested the same way |
| `sql/08_signing_value.sql` | What each signing cost, brought back and played |
| `src/peers.py`, `src/directors.py` | Compares each signing with similar ones, then grades sporting directors against luck |
| `src/worth*.py`, `src/fame.py` | Cash-flow value of a signing, its test, and the numbers behind the sliders |
| `data/ref/` | Hand-made reference files with sources: directors and their dates, players who died under contract |
| `src/market.py` | Fund backtest against random picks, resale check, club trading, big-league premium |
| `src/predict_january.py`, `src/score_january.py` | Makes the January 2027 forecasts, then scores them |
| `src/live_january.py` | Spots January deals on Wikipedia, logs their fees with a source, and keeps the running score |
| `site/` | Static website, no server needed |
| `tests/` | Known deals, no future information, honest ranges, stable results |

## Data decisions and limits

- **Main source:** [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets), frozen in July 2026. Complete through season 2025/26. Market values are Transfermarkt estimates, not sale prices.
- **Retired players.** The main source has almost no transfer history for players who stopped before 2023: no Hazard to Real Madrid, no Özil to Arsenal. A second log, [football-datasets](https://github.com/salimt/football-datasets), fills this in. Coverage of regular players in 2013/14 went from 24% to 91%, and the study from 1,936 deals to 4,694. The two logs give the same fee 97% of the time, and the main source wins any conflict.
- **Contract length** comes from records dated before each deal: 26 past versions of the main source (December 2022 on) and the yearly EA Sports FC files (2014 on). Known for 68% of deals, mostly missing before 2015. Where both exist they agree within six months 91% of the time.
- **Player ratings** from EA Sports FC, always an edition published before the deal. They cut the typical valuation error from 32% to 27% over seven test seasons, and helped most for goalkeepers. They are opinions, and may follow reputation. A defensive measure built from match results (goals conceded with and without the player) was tested and added nothing, so it isn't used.
- **Homegrown status** follows training, not passport. It uses the Premier League's official squad lists for four seasons and an estimate from career history elsewhere. The estimate matches the lists 99% of the time.
- **Transfermarkt's price follows the fee.** After a deal it moves about 38% of the way toward what was paid. The headline returns therefore use real sale fees. The year-later values and the fund still rely on its prices.
- **Main regression changed.** Contract length was added after the first version was published. Without it, the gap between Spain and England is 49% instead of 45%.
- **Not redistributed.** The raw files from other projects are downloaded by the build, not copied into this repository.
- **League price levels drift.** La Liga values stood still after 2021 while Premier League values rose about 40%. The player model is calibrated to each league's current level, otherwise it calls most of La Liga undervalued.
- **A leak found and fixed.** The 2019/20 season ran into August because of COVID, so matches after 30 June were leaking into that year's features. It inflated the first fund year from +94% to +136%. All features now stop at 30 June, and a test guards it. The January 2027 forecasts were published before this fix and stay as they were.
- **Loans** are recorded as a fee of 0. The second log names them; otherwise a zero-fee move that is later reversed is labelled a loan.
- **Prior market value** is the last valuation at least 30 days before the deal.
- **Performance data is minutes, goals and assists**, plus the ratings above. There is no expected-goals or tackling data.
- **Players who died while under contract** (five signings) are left out of every measure of what a club got back.
- **Undisclosed fees** are excluded, and are more common in the smaller leagues.
- **These are associations, not causal effects.**
