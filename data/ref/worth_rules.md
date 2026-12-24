# What was he worth to them? Rules for the cash-flow valuation

Written and committed on 24 December 2026, before comparing any valuation with how the signing turned out. The valuations themselves had been looked at, and three faults were fixed on the way (below).

## The question

What is the most this club should have paid, given what was known on the day?

**Value = three seasons of (money from extra points + money from fame − extra wages) + resale, discounted at 10% a year.**

## Pieces

| Piece | How |
| --- | --- |
| Quality | EA rating before the move, moved on by the season just played, then aged year by year with past players' paths |
| Minutes | From past signings: rating against the club's first eleven, minutes before the move, age |
| Points | Rating above the club's backups (12th to 18th by minutes) × share of minutes ÷ 11 × goals per rating point × points per goal. Never negative: if he is worse than the backup, the backup plays |
| Euros per point | The club's expected points and their spread, run through real past tables: prize money by place, European money for the next season, and the cost of relegation |
| Wages | EA's wage estimates, scaled so that the league adds up to the clubs' real staff costs, 80% of which is taken to be players' pay. The fringe player he replaces comes off |
| Resale | Sold after three seasons with two years left on the contract, at what clubs paid for such players in the season before the move, times the chance that a player that age leaves for a fee |
| Fame | English Wikipedia views in the twelve months before the move, as a share of the squad's, times the club's commercial income, times how strongly commercial income follows squad fame across clubs. Famous clubs also make players famous, so this is a **ceiling**. It is shown on its own and is not in the main figure |

No Transfermarkt valuation is used. Each season's models are trained on earlier seasons only, except that the rating-path and minutes models for 2016/17 and 2017/18 use data up to 2017/18, because ratings start in 2014/15.

## Left out

Ticket and sponsorship income that grows with success, cup runs, agents' fees, signing bonuses, tax, and the value of keeping a player from a rival. These mostly make a signing worth more than shown, except the fees and bonuses.

A player's own with-and-without record was tested and dropped: it did not predict the following season in any useful way.

## Faults fixed before the test

1. Signings worse than the backups were credited with "saving" wages.
2. Ratings were a year old at the time of a summer move.
3. Resale prices for young stars were almost twice what such players really sold for.

## The test

- **Who:** paid signings by Premier League clubs, 2016/17 to 2024/25, with a rating and at least 15 similar signings to compare with.
- **Edge:** (value − fee) ÷ fee.
- **Main test:** does the edge go with money back per euro, against similar signings of the same age and price (`score` in `src/peers.py`)? Rank correlation, 95% range from resampling clubs. It passes if the whole range is above zero.
- **Second test:** the same against minutes played (`play`).
- **Yardsticks:** Transfermarkt's value ÷ fee, and resale alone ÷ fee. If resale alone does as well, the points and wages parts add nothing to the forecast, and we say so.

## The twelve examples

Chosen for being well known, both hits and misses, not for their valuation: Pogba (2016), Salah and Van Dijk (2017), Pépé and Bruno Fernandes (2019), Grealish and Lukaku (2021), Haaland and Antony (2022), Caicedo, Rice and Palmer (2023).

## Result, added after the test

**It failed.** On 906 signings the rank correlation between the edge and money back against similar signings was 0.02 (95% range −0.04 to 0.08). Transfermarkt's value divided by the fee did no better (0.02), and nor did resale alone. The value is useful for showing where the money in a deal has to come from. It does not pick bargains.

After the test, two things changed that do not affect the method: ties are now broken the same way on every run, and `src/worth_sense.py` was added to vary the assumptions.

**Fame: the planned ceiling is unusable.** Across the 20 clubs of 2016/17, commercial income rises almost with the square of squad fame (elasticity 1.9, 95% range 1.4 to 2.5). That is club size, not the players: big clubs have both. Taken at face value it would make Haaland's fame worth EUR 1.5bn to Manchester City, and all signings' fame worth more than their fees. Views also jump in the months of transfer rumours and tournaments, and views under an article's former title are lost (Bruno Fernandes shows 620 a month). So fame has no euro value in this study. Instead, `results/worth.json` gives the yearly growth in the club's commercial income that would have closed the gap between fee and value.

**What really happened (added for the website).** For the twelve examples the page also shows hindsight: the average EA rating and league minutes in the first three full seasons, and the sale fee, or Transfermarkt's value three years after the move if the player had not been sold. This is the only place a Transfermarkt value appears. Wages stay as expected on the day.
