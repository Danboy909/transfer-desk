# Hand-made reference files

`directors.csv`: who ran recruitment, where and when, each with a public source.

Rules, fixed and committed before any result was computed:

1. Well-known people who ran recruitment at a club in the eight leagues, whatever their job title was.
2. A spell counts if it covers at least two summer windows between 2013 and 2024 and at least 8 signings that can be scored.
3. Every paid signing dated inside the spell counts, good or bad.
4. The main measure is the share of similar signings beaten (`src/peers.py`); money gained or lost is reported next to it.
5. Two people can share the same deals (Marotta and Ausilio at Inter, for example). Both get them.

An empty end date means still in the job when the data stops. Where a source gives only a month or a season, the start is
set to the first day of that month or to 1 July. Deals around a handover may have been agreed by the person before.
