# The English premium: who overpays in the transfer market?

**Summary.** Across 1,936 paid transfers into eight European leagues since 2021/22, Premier League clubs pay far more than anyone else for comparable players, and get the least value back per euro. Spanish clubs look efficient next to them, but so does nearly everyone. Age is one of the strongest drivers of price. We find no homegrown premium, though a modest one can't be ruled out.

## 1. England is the outlier, not Spain

A La Liga club pays about 58% less than a Premier League club for a player of the same age, position, form, selling league and season (95% CI: 46% to 67% less). The gap survives five robustness checks, including controlling for the player's prior market value (43% less) and removing Real Madrid, Barcelona and Atlético (66% less).

Spain isn't special, though. The Bundesliga discount is 57%, Serie A's 46% and Ligue 1's 43%.

| Buying league | Value after one year per €1 spent (median) | Deals |
| --- | --- | --- |
| Premier League | €0.91 | 322 |
| Serie A | €1.00 | 305 |
| Ligue 1 | €1.06 | 211 |
| La Liga | €1.16 | 148 |
| Bundesliga | €1.25 | 191 |
| Liga Portugal | €1.35 | 84 |
| Belgian Pro League | €1.39 | 96 |
| Eredivisie | €1.67 | 89 |

Spanish signings hold 37% more value per euro than comparable English ones (CI: 19% to 57%). Yet the players themselves gain 21% less value (CI: 8% to 32% less). **La Liga's edge is the price it pays, not the players it picks.**

## 2. Buyers pay for the years ahead

Holding performance equal, a 20-year-old attacker costs about 2.0 times what a 24-year-old does, and a 30-year-old about half (52%). Defenders and midfielders lose value faster after 24: by 30, the same performance costs 39% and 44% of the age-24 fee. Adding age lifts the share of fee variation explained from 51% to 63%.

Market values tell the same story across 28,827 player-seasons. The typical player's value rises until 22, holds from 23 to 26, falls 10% a year at 27 and 25% a year at 30.

## 3. No homegrown premium detected

Homegrown signings cost Premier League clubs 22% more on average. Compare like with like and the gap disappears: −6%, with a 95% interval of −21% to +13%. The result holds with prior market value added, within English-club sales, and when nationality replaces training.

This is an absence of evidence, not proof of absence. With 94 homegrown signings, only a premium of about 29% or more would reliably show up.

## Can a model find undervalued players?

Partly. A LightGBM model prices each player from age, output, minutes, club and league. On the unseen 2025/26 season its typical error was 33%, against 67% for guessing the league average.

In six past seasons, the fifth of players it rated furthest above their price gained 7% to 11% more value the next year than players of the same age and price. But only 31% of them rose in value, against 30% of all players. It narrows a scouting list. It doesn't pick winners.

It also doesn't replace market judgement. For predicting actual fees, Transfermarkt's own estimate (35% typical error) beats performance data alone (47%), and combining them helps only slightly (33%).

**Run as a fund.** Each summer from 2020 to 2025, we bought the 20 players under 24 (€2m to €30m) that the model rated furthest above their price. A year later they were worth 66% more on average, against 35% for all similar players. The picks were ahead in five of six years, but a few big winners did much of the work. Real sales partly back this up: among 767 players later sold, the third the model liked most went for 25% above their earlier price, and the third it liked least for no more than theirs.

## Who gets their money back?

Take every paid signing from 2021/22 to 2024/25, and add up sale fees plus the current value of players still there. Belgian clubs have €1.91 per €1 spent, Portuguese €1.74 and Dutch €1.73. Premier League clubs have €0.97. Manchester United have €0.53.

The small leagues' business is selling upward. For a player of the same age, form and market value, their clubs get 46% more from a big-five buyer (CI: 18% to 79%).

## What this can't tell you

- **Contract length** at the time of past transfers isn't in the data. If one league tends to buy players with shorter contracts, part of its discount is really that.
- **"Value" means Transfermarkt's estimate.** It may react to the fee itself or to a move into a more visible league.
- **Fees start in 2021/22**, because the source is missing most players who retired before 2023.
- **Performance data is thin** for defenders and goalkeepers.
- **These are comparisons, not experiments.**
