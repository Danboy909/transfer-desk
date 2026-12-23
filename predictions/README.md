# January 2027 forecasts

Fee forecasts for the January 2027 transfer window, fixed before it opened. They will be scored in February against what clubs actually paid.

- `january_2027.csv`: a price for all 2,370 regular players from the eight leagues in 2025/26, not just the easy ones.
- `january_2027_meta.json`: a fingerprint (SHA-256) of that file. The scoring script refuses to run if a single number has changed.
- `watchlist.json`: players linked with a move in the press in December 2026. The list is for interest only. Scoring covers every eligible deal.

## The handicap

The data source stopped in mid-2026, so these forecasts know nothing about the 2026/27 season: no recent form, injuries, contract situations or price changes. Every past deal used for training and testing was given the same six-month-old view.

## What to expect

Replaying the last four January windows (176 deals), training only on earlier seasons:

| Forecast | Typical error | Within 25% of the fee |
| --- | --- | --- |
| This model | 47% | 26% |
| Transfermarkt's value from the June before | 59% | 23% |
| Transfermarkt's value at the time of the deal | 41% | 29% |

So the model should beat June prices, and will probably lose to up-to-date ones. An 80% range runs from about 0.3 to 2.6 times the forecast. Single fees are very hard to predict.

## Scoring rules, fixed in advance

1. **Counted:** every permanent January transfer into one of the eight leagues with a disclosed fee, if the player is in the file.
2. **Not counted:** loans (with or without an option or obligation to buy), free transfers, undisclosed fees and buyers outside the eight leagues.
3. **Fee:** the figure on Transfermarkt on 15 February 2027, excluding add-ons where it separates them.
4. **Price used:** each player has three prices. The buyer's league decides which one counts: Premier League, another big-five league, or Netherlands/Portugal/Belgium.
5. **Result:** typical (median) error, compared with the June 2026 value for the same deals.
6. **Success:** a lower typical error than the June 2026 value. The result is published either way.

```bash
.venv/bin/python src/score_january.py predictions/january_2027_results.csv
```
