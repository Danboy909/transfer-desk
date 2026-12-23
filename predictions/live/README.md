# The running score

`deals.csv` is a log of January 2027 deals as they happen, scored against the forecasts fixed on 23 December 2026. Nothing here can change a forecast: the build stops if the forecast file's fingerprint is different.

- **What counts** is set by the [rules fixed in advance](../README.md): permanent moves into the eight leagues with a known fee, for players in the forecast file. No loans, free transfers or undisclosed fees.
- **Fees are provisional.** They come from the news source linked in each row, without add-ons where those are stated, converted at the European Central Bank rate for that day. Of nine press fees checked from last January, six were within 1% of Transfermarkt's and the worst was 14% off.
- **The final score** uses Transfermarkt's fees on 15 February 2027, as promised. It may differ from the running one.
- **Deals agreed early** get the date the player can join, so they appear from 1 January.
- **A deal without a fee yet** is listed as waiting and not scored.

```bash
.venv/bin/python src/live_january.py find     # moves on Wikipedia by players with a forecast
.venv/bin/python src/live_january.py add --player ID --buyer CLUB --league GB1 --fee 25 --currency GBP --date 2027-01-08 --source https://...
.venv/bin/python src/live_january.py build && .venv/bin/python src/export_site.py
```

`find` spotted 32 of last January's 35 counted deals in the leagues Wikipedia covered. Portugal has no list and Spain may not get one, so those need checking in the news.
