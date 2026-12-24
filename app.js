"use strict";
const { econ, models, clubs, players, january, market, myths, directors, believe } = window.DATA;
const LEAGUE = { GB1: "Premier League", ES1: "La Liga", IT1: "Serie A", L1: "Bundesliga", FR1: "Ligue 1", NL1: "Eredivisie", PO1: "Liga Portugal", BE1: "Belgian Pro League" };
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const m = (x) => "€" + (x >= 100 ? x.toFixed(0) : x >= 10 ? x.toFixed(1) : x.toFixed(x < 1 ? 2 : 1)).replace(/\.0$/, "") + "m";
const sgn = (x, d = 0) => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d) + "%";
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const C = { ink: css("--ink"), soft: css("--soft"), grid: css("--grid"), up: css("--up"), down: css("--down"), card: css("--card"), paper: css("--paper") };

/* ---------- small SVG helpers ---------- */
const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" fill="${o.fill || C.ink}" font-size="${o.size || 14}" font-weight="${o.weight || 400}" text-anchor="${o.anchor || "start"}" dominant-baseline="${o.base || "middle"}"${o.halo ? ` stroke="${o.halo}" stroke-width="6" stroke-linejoin="round" paint-order="stroke"` : ""}>${esc(s)}</text>`;
const L = (x1, y1, x2, y2, o = {}) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${o.stroke || C.grid}" stroke-width="${o.w || 1}" ${o.dash ? `stroke-dasharray="${o.dash}"` : ""} stroke-linecap="${o.cap || "butt"}"/>`;
const hit = (x, y, w, h, tip) => `<rect x="${x}" y="${y}" width="${Math.max(0, w)}" height="${h}" fill="transparent" tabindex="0" role="img" aria-label="${esc(tip.replace(/<[^>]+>/g, " "))}" data-tip="${esc(tip)}"/>`;
const svg = (w, h, body) => `<svg viewBox="0 0 ${w} ${h}" height="${h}">${body}</svg>`;
const charts = [];
const chart = (sel, draw) => { const el = $(sel); const go = () => { el.innerHTML = draw(Math.max(280, el.clientWidth)); }; charts.push(go); go(); return go; };
let lastW = innerWidth, timer;
addEventListener("resize", () => { if (innerWidth === lastW) return; lastW = innerWidth; clearTimeout(timer); timer = setTimeout(() => charts.forEach((f) => f()), 120); });

const tip = $("#tip");
const showTip = (t, x, y) => { tip.innerHTML = t.dataset.tip; tip.hidden = false; const r = tip.getBoundingClientRect(); tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - r.width - 8)) + "px"; tip.style.top = (y + r.height + 24 > innerHeight ? y - r.height - 12 : y + 16) + "px"; };
addEventListener("pointermove", (e) => { const t = e.target.closest?.("[data-tip]"); if (t) showTip(t, e.clientX, e.clientY); else tip.hidden = true; });
addEventListener("focusin", (e) => { const t = e.target.closest?.("[data-tip]"); if (t && t.matches(":focus-visible")) { const r = t.getBoundingClientRect(); showTip(t, r.left + r.width / 2, r.top + r.height / 2); } else tip.hidden = true; });
addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

/* estimate + confidence interval rows, shared by three charts */
function intervals(w, rows, { min, max, ticks, labelW, fmt = sgn, zero = "", row = 38 }) {
  const lw = Math.min(labelW, w * 0.42), right = 52, x = (v) => lw + ((Math.max(min, Math.min(max, v)) - min) / (max - min)) * (w - lw - right), h = rows.length * row + 34;
  let s = ticks.map((t) => (t === 0 ? "" : L(x(t), 0, x(t), h - 28)) + T(x(t), h - 12, t === 0 && zero && w > 520 ? zero : fmt(t), { size: 12.5, fill: C.soft, anchor: "middle" })).join("");
  s += L(x(0), 0, x(0), h - 28, { stroke: C.soft, w: 1.5, dash: "6 4" });
  rows.forEach((r, i) => {
    const y = i * row + row / 2, words = r.label.split(" "), long = r.label.length * 7.4 > lw - 10, cut = Math.ceil(words.length / 2);
    s += long && words.length > 1 ? T(0, y - 8, words.slice(0, cut).join(" "), { size: 13 }) + T(0, y + 8, words.slice(cut).join(" "), { size: 13 }) : T(0, y, r.label);
    s += L(x(r.lo), y, x(r.hi), y, { stroke: r.color, w: 2, cap: "round" }) + `<circle cx="${x(r.pct)}" cy="${y}" r="6" fill="${r.color}" stroke="${r.bg || C.paper}" stroke-width="2"/>`;
    s += T(w, y, fmt(r.pct), { anchor: "end", weight: 600 }) + hit(0, y - row / 2, w, row, r.tip);
  });
  return svg(w, h, s);
}

/* ---------- opening: the pitch ---------- */
const kept = econ.q1_value_kept["12"], cash = market.cash_back;
$("#headline").textContent = `Premier League clubs get back ${Math.round(cash.by_league.GB1.per_euro * 100)} cents of every €1 they spend on players.`;
$("#pitch-note").textContent = `${cash.signings.toLocaleString("en")} signings from 2013/14 to 2020/21, all of players who have since left. Undisclosed fees count as zero. Wages, prize money and what the player did on the pitch aren’t counted, so this is about trading, not success.`;
chart("#c-pitch", (w) => {
  const rows = Object.keys(LEAGUE).map((k) => ({ k, ...cash.by_league[k], v: cash.by_league[k].per_euro })).sort((a, b) => a.v - b.v);
  const row = 42, pad = 20, h = rows.length * row + pad * 2, x = (v) => w / 2 + ((v - 1) / 0.75) * (w / 2 - 78), y = (i) => pad + i * row + row / 2;
  const chalk = 'fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="2"', bx = Math.min(130, w * 0.13);
  let s = `<rect x="1" y="1" width="${w - 2}" height="${h - 2}" ${chalk}/><circle cx="${w / 2}" cy="${h / 2}" r="${Math.min(84, w * 0.13)}" ${chalk}/>`;
  if (w > 620) s += `<path d="M1 ${h * 0.2}H${bx}V${h * 0.8}H1M${w - 1} ${h * 0.2}H${w - bx}V${h * 0.8}H${w - 1}" ${chalk}/>`;
  s += L(w / 2, 1, w / 2, h - 1, { stroke: "#fff", w: 2.5 });
  rows.forEach((r, i) => {
    const X = x(r.v), left = r.v < 0.995, near = Math.abs(r.v - 1) < 0.005, col = r.k === "GB1" ? C.card : "#fff";
    if (!near) s += L(w / 2, y(i), X, y(i), { stroke: col, w: 4 });
    s += `<circle cx="${X}" cy="${y(i)}" r="8" fill="${col}" stroke="#0b6140" stroke-width="2"/>`;
    s += left ? T(X - 16, y(i), "€" + r.v.toFixed(2), { fill: "#fff", weight: 700, anchor: "end", size: 16 }) + T(w / 2 + 14, y(i), LEAGUE[r.k], { fill: "#fff", size: 15, weight: 500, halo: "#0d6644" })
      : T(X + 16, y(i), "€" + r.v.toFixed(2), { fill: "#fff", weight: 700, size: 16, halo: "#0d6644" }) + T(w / 2 - 14, y(i), LEAGUE[r.k], { fill: "#fff", anchor: "end", size: 15, weight: 500, halo: "#0d6644" });
    s += hit(0, y(i) - row / 2, w, row, `<b>${LEAGUE[r.k]}</b><br>€${r.v.toFixed(2)} back per €1 (95% interval €${r.lo.toFixed(2)} to €${r.hi.toFixed(2)})<br>${r.signings} signings: ${r.sold_pct.toFixed(0)}% sold for a fee, ${r.made_profit_pct.toFixed(0)}% at a profit`);
  });
  return svg(w, h, s);
});

/* ---------- question 1 ---------- */
const es = econ.q1_spain_vs_england["main: same fundamentals"], keep = kept.ES1_vs_GB1_value_per_euro, grow = kept.ES1_vs_GB1_player_growth, vsPL = econ.q1_main_all_leagues_vs_pl;
$("#q1-text").textContent = `For a comparable player, a La Liga club pays about ${Math.abs(es.pct).toFixed(0)}% less than a Premier League club. A year on, Spanish signings hold ${keep.pct.toFixed(0)}% more value per euro spent.`;
$("#q1-text2").textContent = `But that’s a discount on price, not better picking: the players themselves gain ${Math.abs(grow.pct).toFixed(0)}% less value than those bought by English clubs. German clubs get about the same discount. England is the outlier, and has been since at least 2013.`;
const chk = econ.q1_spain_vs_england, twin = econ.q1_same_player;
$("#q1b-note").textContent = `La Liga against the Premier League. “The same player” uses only the ${twin.players.toLocaleString("en")} players bought more than once and compares what different leagues paid for each of them, so nothing fixed about a player can explain the gap.`;
chart("#c-q1b", (w) => intervals(w, [["Main estimate", chk["main: same fundamentals"]], ["Same EA rating too", chk["same EA rating and potential too"]], ["Same market value too", chk["same prior market value too"]], ["Since 2021/22 only", chk["2021/22 onwards only"]], ["The same player", twin["same player"].ES1]]
  .map(([label, r]) => ({ label, ...r, color: C.up, tip: `<b>${label}</b><br>${sgn(r.pct)} (${sgn(r.lo)} to ${sgn(r.hi)})` })), { min: -90, max: 5, ticks: w < 420 ? [-80, -40, 0] : [-80, -60, -40, -20, 0], labelW: 170, zero: "Premier League" }));
chart("#c-q1", (w) => intervals(w, Object.entries(vsPL).sort((a, b) => b[1].pct - a[1].pct).map(([k, r]) => ({
  label: LEAGUE[k], ...r, color: C.up, tip: `<b>${LEAGUE[k]}</b><br>${sgn(r.pct)} vs a Premier League buyer<br>95% interval: ${sgn(r.lo)} to ${sgn(r.hi)}` })),
  { min: -90, max: 5, ticks: w < 420 ? [-80, -40, 0] : [-80, -60, -40, -20, 0], labelW: 150, zero: "Premier League" }));

/* ---------- question 2 ---------- */
const age = econ.q2_fee_by_age_index_24, chg = econ.q2_value_change_next_year, at = (p, a) => age[p].find((d) => d.age === a).index;
$("#q2-text").textContent = `Hold performance equal and a 20-year-old attacker costs about ${(at("Attack", 20) / 100).toFixed(1)} times what a 24-year-old does. At 30, the price is ${(100 - at("Attack", 30)).toFixed(0)}% lower. Buyers are paying for the years ahead, not the season just played.`;
$("#q2-text2").textContent = `Adding age lifts the share of fee differences the model explains from ${Math.round(econ.q2_r2.without_age * 100)}% to ${Math.round(econ.q2_r2.with_age * 100)}%. Very few 18 and 19-year-olds are sold, so ignore the exact height of the curve there.`;
let pos = "Attack";
$("#pos-toggle").innerHTML = [["Attack", "Attackers"], ["Midfield", "Midfielders"], ["Defender", "Defenders"]].map(([k, n]) => `<button type="button" data-p="${k}" aria-pressed="${k === pos}">${n}</button>`).join("");
const drawAge = chart("#c-q2", (w) => {
  const d = age[pos].filter((r) => r.age <= 33), h = 300, l = 40, b = 30, top = 10, max = 500;
  const x = (a) => l + ((a - 18) / 15) * (w - l - 16), y = (v) => top + (1 - Math.min(v, max) / max) * (h - top - b);
  let s = [0, 100, 200, 300, 400, 500].map((t) => L(l, y(t), w, y(t)) + T(l - 8, y(t), t, { size: 12.5, fill: C.soft, anchor: "end" })).join("");
  s += [18, 21, 24, 27, 30, 33].map((a) => T(x(a), h - 10, a, { size: 12.5, fill: C.soft, anchor: "middle" })).join("");
  s += `<path d="M${d.map((r) => `${x(r.age)} ${y(r.hi)}`).join("L")}L${[...d].reverse().map((r) => `${x(r.age)} ${y(r.lo)}`).join("L")}Z" fill="${C.up}" fill-opacity=".12"/>`;
  s += `<path d="M${d.map((r) => `${x(r.age)} ${y(r.index)}`).join("L")}" fill="none" stroke="${C.up}" stroke-width="2" stroke-linejoin="round"/>`;
  [20, 24, 30].forEach((a) => { const r = d.find((q) => q.age === a); s += `<circle cx="${x(a)}" cy="${y(r.index)}" r="5" fill="${C.up}" stroke="#fff" stroke-width="2"/>` + T(x(a) + 10, y(r.index) - 12, Math.round(r.index), { weight: 600 }); });
  const step = (w - l - 16) / 15;
  return svg(w, h, s + d.map((r) => hit(x(r.age) - step / 2, 0, step, h - b, `<b>Age ${r.age}</b><br>Fee index ${r.index.toFixed(0)} (${r.lo.toFixed(0)} to ${r.hi.toFixed(0)})<br>${r.n} deals at this age`)).join(""));
});
$("#pos-toggle").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; pos = b.dataset.p; document.querySelectorAll("#pos-toggle button").forEach((q) => q.setAttribute("aria-pressed", q === b)); drawAge(); });
$("#q2b-note").textContent = `Median of ${chg.reduce((a, r) => a + r.n, 0).toLocaleString("en")} player-seasons since 2012/13, regular starters in the eight leagues. Zero at 23 to 26 means the typical player’s value didn’t move.`;
chart("#c-q2b", (w) => {
  const h = 240, l = 46, b = 26, x = (a) => l + ((a - 17.5) / 18) * (w - l), y = (v) => 8 + ((50 - v) / 100) * (h - b - 8), bw = Math.min(24, ((w - l) / 18) - 2);
  let s = [50, 25, -25, -50].map((t) => L(l, y(t), w, y(t)) + T(l - 8, y(t), sgn(t), { size: 12.5, fill: C.soft, anchor: "end" })).join("") + T(l - 8, y(0), "0%", { size: 12.5, fill: C.soft, anchor: "end" });
  chg.forEach((r) => {
    const v = r.median_pct, H = Math.abs(y(v) - y(0)), X = x(r.age) - bw / 2, k = Math.min(4, H), Y = y(v);
    if (v > 0) s += `<path d="M${X} ${y(0)}V${Y + k}Q${X} ${Y} ${X + k} ${Y}H${X + bw - k}Q${X + bw} ${Y} ${X + bw} ${Y + k}V${y(0)}Z" fill="${C.up}"/>`;
    if (v < 0) s += `<path d="M${X} ${y(0)}V${Y - k}Q${X} ${Y} ${X + k} ${Y}H${X + bw - k}Q${X + bw} ${Y} ${X + bw} ${Y - k}V${y(0)}Z" fill="${C.down}"/>`;
    if (r.age % 3 === 0) s += T(x(r.age), h - 8, r.age, { size: 12.5, fill: C.soft, anchor: "middle" });
    s += hit(x(r.age) - (w - l) / 36, 0, (w - l) / 18, h - b, `<b>Age ${r.age}</b><br>Typical change: ${sgn(v)}<br>Middle half: ${sgn(r.p25)} to ${sgn(r.p75)}<br>${r.share_rising.toFixed(0)}% went up (${r.n.toLocaleString("en")} players)`);
  });
  return svg(w, h, s + L(l, y(0), w, y(0), { stroke: C.soft }));
});

const byAge = Object.entries(cash.by_age);
chart("#c-q2c", (w) => {
  const lw = Math.min(120, w * 0.34), row = 40, max = 1.7, x = (v) => lw + (v / max) * (w - lw), h = byAge.length * row + 28;
  let s = byAge.map(([k, r], i) => { const y = i * row + row / 2, X = x(r.per_euro); return T(0, y, k[0].toUpperCase() + k.slice(1)) + `<path d="M${lw} ${y - 10}H${X - 4}Q${X} ${y - 10} ${X} ${y - 6}V${y + 6}Q${X} ${y + 10} ${X - 4} ${y + 10}H${lw}Z" fill="${r.per_euro >= 1 ? C.up : C.down}"/>`; }).join("");
  s += L(x(1), 0, x(1), h - 24, { stroke: C.ink, w: 1.5, dash: "6 4" }) + T(x(1), h - 10, "Money back: €1.00", { size: 12.5, fill: C.soft, anchor: "middle" });
  s += byAge.map(([k, r], i) => { const y = i * row + row / 2; return T(x(r.per_euro) + 8, y, "€" + r.per_euro.toFixed(2), { weight: 600, halo: C.paper }) + hit(0, y - row / 2, w, row, `<b>${k[0].toUpperCase() + k.slice(1)} when bought</b><br>€${r.per_euro.toFixed(2)} back per €1<br>${r.signings} signings, ${r.sold_pct.toFixed(0)}% later sold for a fee`); }).join("");
  return svg(w, h, s);
});

/* ---------- contracts ---------- */
const ce = econ.contract_effect["same fundamentals"], cv = econ.contract_effect["same prior market value too"];
$("#q4-head").textContent = `One more year of contract adds about ${Math.round(ce["1 to 2"].pct / 5) * 5}% to the fee.`;
$("#q4-text").textContent = `A player with one to two years left costs ${ce["1 to 2"].pct.toFixed(0)}% more than a similar player in the final year. With more than three years left, the fee is about ${(1 + ce["over 3"].pct / 100).toFixed(1)} times as high. A club that lets a contract run down can’t say no for long.`;
$("#q4-text2").textContent = `Transfermarkt’s price doesn’t fully capture this. Even for players with the same market value, one to two years left still means a ${cv["1 to 2"].pct.toFixed(0)}% higher fee.`;
$("#q4-note").textContent = `${ce["1 to 2"].n.toLocaleString("en")} deals where the contract is known from a record dated before the transfer. A renewal between that record and the sale can be missed.`;
chart("#c-q4", (w) => intervals(w, [["1 to 2 years left", ce["1 to 2"]], ["2 to 3 years left", ce["2 to 3"]], ["Over 3 years left", ce["over 3"]]].map(([label, r]) => ({ label, ...r, color: C.up, tip: `<b>${label}</b><br>${sgn(r.pct)} (${sgn(r.lo)} to ${sgn(r.hi)})<br>${r.deals} deals` })),
  { min: -5, max: 145, ticks: w < 420 ? [0, 60, 120] : [0, 30, 60, 90, 120], labelW: 150, row: 48, zero: "Final year" }));

/* ---------- question 3 ---------- */
const hg = econ.q3_homegrown, passport = econ.q3_english_passport["main: same fundamentals"], hgMain = hg["main: same fundamentals"];
$("#q3-text").textContent = `Premier League clubs pay about the same for homegrown players as for anyone else. For players of the same age, form, contract and selling league, the difference is ${sgn(hgMain.pct)}, with a range from ${sgn(hgMain.lo)} to ${sgn(hgMain.hi)}.`;
$("#q3-text2").textContent = `A small premium could still hide in there. With ${econ.q3_counts.homegrown} homegrown signings, one of about ${Math.round(econ.q3_smallest_detectable_premium_pct)}% or more would reliably show up. Homegrown means trained in England or Wales, checked against the league’s own squad lists where they exist, not holding an English passport.`;
chart("#c-q3", (w) => intervals(w, [["Raw average gap", hg["raw gap"]], ["Comparable players", hgMain], ["Same market value too", hg["same prior market value too"]], ["Bought from English clubs", hg["sold by another PL club only"]], ["English passport instead", passport]]
  .map(([label, r]) => ({ label, ...r, color: r.lo > 0 || r.hi < 0 ? C.up : C.soft, tip: `<b>${label}</b><br>${sgn(r.pct)} (${sgn(r.lo)} to ${sgn(r.hi)})<br>${r.n} deals, p = ${r.p.toFixed(2)}` })),
  { min: -40, max: 60, ticks: [-40, -20, 0, 20, 40, 60], labelW: 180, row: 44 }));

/* ---------- player screen ---------- */
const P = players.players.map((p) => ({ ...p, gap: 100 * (p.model / p.value - 1), key: (p.name + " " + p.club).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase() }));
const sl = models.screen_like_for_like, tops = Object.values(sl.top_fifth_excess_pct);
$("#screen-text").textContent = `Tested on six past seasons, the fifth of players the model liked most gained ${Math.min(...tops).toFixed(0)}% to ${Math.max(...tops).toFixed(0)}% more value over the next year than players of the same age and price. Treat it as a list to scout, not a list to buy: only ${sl.share_rising_top.toFixed(0)}% of those picks actually went up, ${Math.abs(sl.share_rising_top - sl.share_rising_all) < 1 ? "the same as everyone else" : `against ${sl.share_rising_all.toFixed(0)}% of everyone`}.`;
const opts = Object.entries(LEAGUE).map(([k, n]) => `<option value="${k}">${n}</option>`).join("");
$("#f-league").innerHTML = `<option value="">All</option>` + opts;
let shown = 25, current = null;
const num = (id, d) => { const v = parseFloat($(id).value); return Number.isFinite(v) ? v : d; };
function list() {
  const q = $("#f-q").value.trim().normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(), lg = $("#f-league").value, ps = $("#f-pos").value, sort = $("#f-sort").value;
  const r = P.filter((p) => q ? p.key.includes(q) : (!lg || p.league === lg) && (!ps || p.pos === ps) && Math.floor(p.age) <= num("#f-age", 99) && p.value >= num("#f-min", 0) && p.value <= num("#f-max", 1e9) && (!$("#f-contract").checked || (p.contract && p.contract > "2027-06-30")));
  return r.sort((a, b) => sort === "gap" ? b.gap - a.gap : sort === "value" ? b.value - a.value : a.age - b.age);
}
function render() {
  const r = list();
  $("#count").textContent = r.length ? `${r.length.toLocaleString("en")} ${r.length === 1 ? "player" : "players"}${$("#f-q").value.trim() ? " match your search (other filters are off while you search)" : ""}` : "No players match. Try a higher age or a wider price range.";
  $("#t-players tbody").innerHTML = r.slice(0, shown).map((p) => `<tr data-id="${p.id}" aria-current="${current === p.id}"><td><button type="button">${esc(p.name)}</button><small>${esc(p.club)}, ${esc(p.sub.toLowerCase())}</small></td><td class="n">${Math.floor(p.age)}</td><td class="n">${m(p.value)}</td><td class="n">${m(p.model)}</td><td class="n">${sgn(p.gap)}</td></tr>`).join("");
  $("#more").hidden = r.length <= shown;
  return r;
}
let redrawDossier = () => {};
const PART = [["Club strength", 0.35], ["Playing time", 0.25], ["Goals and assists", 0.2], ["European football", 0.15], ["EA rating", 0.25], ["League", 0.5]].map(([n, s]) => [players.factors.indexOf(n), s]);
const similar = (p) => P.filter((q) => q.sub === p.sub && q.id !== p.id).map((q) => [PART.reduce((a, [i, s]) => a + ((q.parts[i] - p.parts[i]) / s) ** 2, ((q.age - p.age) / 2) ** 2), q]).sort((a, b) => a[0] - b[0]).slice(0, 5).map((r) => r[1]);
function open(id) {
  const p = P.find((q) => q.id === id); if (!p) return; current = id;
  const years = p.contract ? +p.contract.slice(0, 4) : null, rs = models.resale_by_age[String(Math.max(18, Math.min(34, Math.floor(p.age))))];
  const fmtDate = p.contract ? new Date(p.contract + "T12:00").toLocaleDateString("en-GB", { month: "long", year: "numeric" }) : "not listed";
  $("#dossier").innerHTML = `<h3>${esc(p.name)}</h3><p class="sub">${esc(p.sub)}, ${Math.floor(p.age)}, ${esc(p.nat)}<br>${esc(p.club)}, ${LEAGUE[p.league]}</p>
    <div class="pair"><div><b>${m(p.value)}</b>Transfermarkt price</div><div><b>${m(p.model)}</b>Model value</div></div>
    <p class="sub">Likely range ${m(p.lo)} to ${m(p.hi)} (80%). ${p.min.toLocaleString("en")} minutes, ${p.g} ${p.g === 1 ? "goal" : "goals"}, ${p.a} ${p.a === 1 ? "assist" : "assists"} in 2025/26. Contract: ${fmtDate}.</p>
    ${years && years <= 2027 ? `<p class="sub"><b>Short contract.</b> One year left typically lowers the price about ${Math.abs(models.contract_effect_on_value_vs_3_years["1"].pct).toFixed(0)}% against three years, and the model can’t see that.</p>` : ""}
    <h4>How the model gets there</h4><div id="c-steps" class="chart"></div>
    <h4>What players his age were worth later</h4><table><thead><tr><th>After</th><th class="n">Typical</th><th class="n">Middle half</th></tr></thead><tbody>${rs.map((r) => `<tr><td>${r.h} ${r.h === 1 ? "year" : "years"}</td><td class="n">${m(p.value * r.p50)}</td><td class="n">${m(p.value * r.p25)} to ${m(p.value * r.p75)}</td></tr>`).join("")}</tbody></table>
    <p class="note">Based on today’s price and what happened to past ${Math.floor(p.age)}-year-olds.</p>
    <h4>Most similar players</h4><table><tbody>${similar(p).map((q) => `<tr><td><button type="button" class="link" data-sim="${q.id}">${esc(q.name)}</button><small>${esc(q.club)}, ${Math.floor(q.age)}</small></td><td class="n">${m(q.value)}</td></tr>`).join("")}</tbody></table>
    <p class="note">Same position, closest on age, minutes, output, EA rating, club strength and European football. Price isn’t used to match them.</p>`;
  redrawDossier = () => {
    const el = $("#c-steps"); if (!el) return; const w = Math.max(260, el.clientWidth), lw = 132, row = 28;
    let v = players.base_m; const steps = [["Average player", 0, v, null]];
    players.factors.forEach((f, i) => { const n = v * Math.exp(p.parts[i]); steps.push([f, v, n, n - v]); v = n; });
    steps.push(["Model value", 0, p.model, null]);
    const max = Math.max(...steps.map((s) => Math.max(s[1], s[2])), p.value), x = (q) => lw + (q / max) * (w - lw - 58), h = steps.length * row + 24;
    let s = "";
    steps.forEach(([n, a, b, d], i) => {
      const y = i * row + row / 2, x1 = x(Math.min(a, b)), x2 = x(Math.max(a, b));
      s += T(0, y, n, { size: 13, weight: d === null ? 600 : 400 }) + `<rect x="${x1}" y="${y - 7}" width="${Math.max(2, x2 - x1)}" height="14" rx="2" fill="${d === null ? C.soft : d >= 0 ? C.up : C.down}"/>`;
      s += T(x2 + 6, y, d === null ? m(b) : (d >= 0 ? "+" : "−") + m(Math.abs(d)), { size: 12.5, weight: d === null ? 600 : 400 });
      s += hit(0, y - row / 2, w, row, d === null ? `<b>${n}</b><br>${m(b)}` : `<b>${n}</b><br>${sgn(100 * (b / a - 1))}, taking it to ${m(b)}`);
    });
    s += L(x(p.value), 0, x(p.value), h - 22, { stroke: C.soft, w: 1.5, dash: "6 4" }) + T(Math.min(Math.max(x(p.value), lw + 40), w - 50), h - 9, `Price ${m(p.value)}`, { size: 12.5, fill: C.soft, anchor: "middle" });
    el.innerHTML = svg(w, h, s);
  };
  redrawDossier();
  document.querySelectorAll("#t-players tbody tr").forEach((t) => t.setAttribute("aria-current", +t.dataset.id === id));
}
charts.push(() => redrawDossier());
$("#dossier").addEventListener("click", (e) => { const b = e.target.closest("[data-sim]"); if (b) { open(+b.dataset.sim); $("#dossier h3").scrollIntoView({ block: "center" }); } });
$("#filters").addEventListener("input", () => { shown = 25; render(); });
$("#filters").addEventListener("submit", (e) => e.preventDefault());
$("#more").addEventListener("click", () => { shown += 25; render(); });
$("#t-players").addEventListener("click", (e) => { const t = e.target.closest("tr[data-id]"); if (!t) return; open(+t.dataset.id); if (innerWidth <= 900) $("#dossier").scrollIntoView({ block: "start" }); });
const first = render()[0]; if (first) open(first.id);

/* ---------- money flows ---------- */
const flows = market.flows, OTHER = "Other", lname = (k) => LEAGUE[k] || "Everywhere else", total = flows.reduce((a, f) => a + f.eur_m, 0);
const into = (k) => flows.filter((f) => f.to === k).reduce((a, f) => a + f.eur_m, 0), outOf = (k) => flows.filter((f) => f.from === k).reduce((a, f) => a + f.eur_m, 0);
const bn = (x) => (x >= 1000 ? "€" + (x / 1000).toFixed(1) + "bn" : "€" + x.toFixed(0) + "m");
$("#money-head").textContent = `Of every €1 spent, ${Math.round(100 * into("GB1") / total)} cents came from the Premier League.`;
$("#money-text").textContent = `English clubs spent ${bn(into("GB1"))} of the ${bn(total)} total. ${bn(flows.find((f) => f.from === "GB1" && f.to === "GB1").eur_m)} of that stayed in England, and the rest funded everyone else. Pick a league to see where its money went.`;
const su = market.step_up;
$("#step-text").textContent = `Smaller leagues live off this. For players with the same age, form and market value, Dutch, Portuguese and Belgian clubs get ${su.big5_vs_local_buyer_same_value.pct.toFixed(0)}% more when the buyer is from a big-five league. Portuguese clubs also sell well: they get ${su.portugal_vs_netherlands_same_value.pct.toFixed(0)}% more than Dutch clubs for equivalent players (95% interval ${sgn(su.portugal_vs_netherlands_same_value.lo)} to ${sgn(su.portugal_vs_netherlands_same_value.hi)}).`;
$("#m-league").innerHTML = opts;
const drawFlow = chart("#c-flow", (w) => {
  const pick = $("#m-league").value, sell = [...Object.keys(LEAGUE), OTHER].sort((a, b) => outOf(b) - outOf(a)), buy = Object.keys(LEAGUE).sort((a, b) => into(b) - into(a));
  const h = w < 560 ? 560 : 620, gap = 12, bar = 12, lab = w < 560 ? 96 : 150, k = (h - gap * (sell.length - 1)) / total, x1 = lab + bar, x2 = w - lab - bar, small = w < 560;
  const top = {}, tot2 = {}; let y = 0; sell.forEach((l) => { top[l] = y; y += outOf(l) * k + gap; });
  const kb = k, freeSpace = h - total * kb, gb = freeSpace / (buy.length - 1), bt = {}; y = 0; buy.forEach((l) => { bt[l] = y; y += into(l) * kb + gb; });
  const so = { ...top }, bo = { ...bt }; let back = "", front = "", labels = "";
  const name = (l) => small ? { GB1: "England", ES1: "Spain", IT1: "Italy", L1: "Germany", FR1: "France", NL1: "Netherl.", PO1: "Portugal", BE1: "Belgium", Other: "Elsewhere" }[l] : lname(l);
  sell.forEach((f) => buy.forEach((t) => {
    const r = flows.find((q) => q.from === f && q.to === t); if (!r) return; const H = r.eur_m * k, a = so[f], b = bo[t]; so[f] += H; bo[t] += H;
    const mx = (x1 + x2) / 2, on = t === pick, tip = `<b>${lname(f)} to ${lname(t)}</b><br>${bn(r.eur_m)} for ${r.deals} players`;
    const d = `<path d="M${x1} ${a}C${mx} ${a} ${mx} ${b} ${x2} ${b}V${b + H}C${mx} ${b + H} ${mx} ${a + H} ${x1} ${a + H}Z" fill="${on ? C.up : "#8f9a94"}" fill-opacity="${on ? 0.55 : 0.16}" data-tip="${esc(tip)}"/>`;
    if (on) front += d; else back += d;
  }));
  sell.forEach((l) => { const H = outOf(l) * k; labels += `<rect x="${lab}" y="${top[l]}" width="${bar}" height="${Math.max(1.5, H)}" fill="${C.soft}"/>` + T(lab - 8, top[l] + H / 2, name(l), { anchor: "end", size: small ? 12.5 : 14 }); });
  buy.forEach((l) => { const H = into(l) * k; labels += `<rect x="${x2}" y="${bt[l]}" width="${bar}" height="${Math.max(1.5, H)}" fill="${l === pick ? C.up : C.soft}"/>` + T(w - lab + 8, bt[l] + H / 2, name(l), { size: small ? 12.5 : 14, weight: l === pick ? 700 : 400 }) + (H > 34 || l === pick ? T(w - lab + 8, bt[l] + H / 2 + 17, bn(into(l)), { size: 12.5, fill: C.soft }) : ""); });
  return svg(w, h + 14, `<g transform="translate(0 4)">${back}${front}${labels}</g>`);
});
$("#m-league").addEventListener("change", drawFlow);

/* ---------- myths ---------- */
const MY = Object.fromEntries(myths.myths.map((r) => [r.id, r])), mc = myths.checks, ab = (r) => Math.abs(r.pct).toFixed(0), real = (r) => r.p_corrected < 0.05, size = (r) => `An effect of about ${Math.round(r.detectable_pct)}% or more would have shown up.`;
const verdict = (r) => (!real(r) ? "No sign of it" : r.pct < 0 ? "The opposite" : r.id === "sold_star" ? "Half true" : r.id === "hot" && mc.hot_known_contracts.lo < 0 ? "Maybe" : "Looks true");
const NOTE = {
  sold_star: `Clubs pay ${ab(MY.sold_star)}% more in the 75 days after a €20m+ sale. But they also pay ${ab(myths.placebo_sells_later)}% more in the 75 days before one, so it may be a club in the middle of a big rebuild rather than sellers smelling cash.`,
  replaces_star: `Buying in the same position as the star you sold adds nothing on top. ${size(MY.replaces_star)}`,
  deadline: `The ${MY.deadline.deals.toLocaleString("en")} deals done in deadline week cost the same as any others. ${size(MY.deadline)}`,
  january: `${real(MY.january) ? `January fees are ${ab(MY.january)}% lower` : `The gap is ${sgn(MY.january.pct)}, well within chance`}. January fees do look low at first, but mostly because those players have about six months less left on their contracts.`,
  hot: `Scoring at twice your usual rate over the last eight games comes with a ${ab(MY.hot)}% higher fee${real(MY.hot) ? (mc.hot_known_contracts.lo < 0 ? ". The evidence is thinner than for the others: using only deals with a known contract, it could be luck." : ".") : ", but once you allow for testing nine myths at once, that could be luck."}`,
  rival: `Clubs pay their league rivals the going rate. ${size(MY.rival)}`,
  brazilian: `${real(MY.brazilian) ? `They pay ${ab(MY.brazilian)}% more` : `The gap is ${ab(MY.brazilian)}%, which could be chance`}. Argentines show the same (${sgn(mc.argentines.pct)}), and it shrinks to ${sgn(mc.brazilians_over_5m.pct)} for players worth over €5m.`,
  left_footed: `Right-footers with the same position and market value cost the same. ${size(MY.left_footed)}`,
  english: `Not once you compare players with the same market value. ${size(MY.english)}`,
};
$("#myth-head").textContent = `Nine things people say about transfers. ${["None", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "All"][myths.myths.filter((r) => verdict(r) === "No sign of it").length]} don’t hold up.`;
$("#myth-n").textContent = myths.deals.toLocaleString("en");
$("#myth-list").innerHTML = [...myths.myths].sort((a, b) => real(b) - real(a) || Math.abs(b.pct) - Math.abs(a.pct)).map((r) => `<li><div><h3>${esc(r.saying)}</h3><p>${esc(NOTE[r.id])}</p></div><div class="myth-r"><b class="${real(r) ? (r.pct > 0 ? "yes" : "opp") : "no"}">${verdict(r)}</b><div class="chart" id="my-${r.id}"></div></div></li>`).join("");
myths.myths.forEach((r) => chart(`#my-${r.id}`, (w) => {
  const x = (v) => 8 + ((v + 30) / 60) * (w - 74), col = real(r) ? (r.pct > 0 ? C.up : C.down) : C.soft, cl = (v) => Math.max(-30, Math.min(30, v));
  return svg(w, 44, L(x(-30), 20, x(30), 20) + L(x(0), 6, x(0), 34, { stroke: C.soft, w: 1.5 }) + L(x(cl(r.lo)), 20, x(cl(r.hi)), 20, { stroke: col, w: 3, cap: "round" }) + `<circle cx="${x(cl(r.pct))}" cy="20" r="7" fill="${col}" stroke="#fff" stroke-width="2"/>` + T(w, 20, Math.abs(r.pct) < 0.5 ? "0%" : sgn(r.pct), { anchor: "end", weight: 700, size: 16 })
    + hit(0, 0, w, 44, `<b>${esc(r.saying)}</b><br>${sgn(r.pct, 1)} (${sgn(r.lo, 1)} to ${sgn(r.hi, 1)})<br>${r.deals.toLocaleString("en")} deals<br>p = ${r.p_corrected < 0.001 ? "under 0.001" : r.p_corrected.toFixed(3)} after correction`));
}));

/* ---------- sporting directors ---------- */
const DP = directors.people, DG = directors.group, p100 = (v) => Math.round(v * 100) + "%", who = Object.fromEntries(DP.map((r) => [r.name, r]));
const nextYears = directors.persistence.next_three_years;
const DC = directors.same_clubs;
$("#dir-head").textContent = `${DP.length} famous sporting directors, graded. They’re a bit better than average, but nobody can say which one is best.`;
$("#dir-intro").textContent = `Each signing is compared with at least 15 similar ones: the same season or close to it, a similar age, price and level of league, but another club. If a signing brought back more per euro than 70% of them, it scores 70%. The average is 50%.`;
$("#dir-edge").textContent = `Together they score ${p100(DG.average)}, which random stretches match ${DG.p_average < 0.01 ? "less than 1%" : Math.round(DG.p_average * 100) + "%"} of the time. Their clubs also did better with them (${p100(DC.with)}) than without them (${p100(DC.without)}). Part of that is circular, though: directors become famous because their signings worked.`;
$("#dir-luck").textContent = `Picking a winner is another matter. The highest score is ${p100(DG.best)}. Take ${DP.length} random stretches at random clubs, with the same number of signings, and the highest is typically ${p100(DG.best_of_fakes)}. In ${Math.round(DG.p_best * 100)}% of tries it matches or beats the best real director.`;
$("#dir-last").textContent = `Clubs don’t keep it up either. Those that bought best up to 2018 were ${Math.abs(nextYears.r) < 0.1 ? "no more likely than anyone else" : "slightly more likely"} to buy well over the next three years.`;
const swarm = (vals, x, r, gap) => { const put = []; [...vals].sort((a, b) => a.v - b.v).forEach((d) => { const X = x(d.v); let k = 0, y; do { y = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * gap; k++; } while (put.some((q) => Math.hypot(q.X - X, q.y - y) < r * 2 + 1)); put.push({ ...d, X, y }); }); return put; };
chart("#c-luck", (w) => {
  const top = w < 620, l = top ? 8 : 190, r = w < 480 ? 5 : 7, x = (v) => l + ((v - 0.3) / 0.42) * (w - l - 12), rowH = top ? 104 : 96, h = rowH * 2 + 30;
  let s = [0.4, 0.5, 0.6, 0.7].map((t) => L(x(t), 0, x(t), h - 26, { stroke: t === 0.5 ? C.soft : C.grid, dash: t === 0.5 ? "6 4" : "" }) + T(x(t), h - 10, p100(t), { size: 12.5, fill: C.soft, anchor: t === 0.7 ? "end" : "middle" })).join("");
  [["The directors", DP.map((d) => ({ v: d.score, name: d.name })), C.up], ["Random stretches", DG.example.map((v) => ({ v })), "#8b968f"]].forEach(([label, vals, col], i) => {
    const y = i * rowH + rowH / 2 + (top ? 10 : 0);
    s += top ? T(0, i * rowH + 10, label, { weight: 600, halo: C.paper }) : T(0, y, label, { weight: 600 });
    const mean = vals.reduce((a, d) => a + d.v, 0) / vals.length;
    s += L(x(mean), y - 36, x(mean), y + 36, { stroke: C.ink, w: 2.5 });
    swarm(vals, x, r, r).forEach((d) => { s += `<circle cx="${d.X}" cy="${y + d.y}" r="${r}" fill="${col}"${d.name ? ` tabindex="0" role="img" aria-label="${esc(d.name)} ${p100(d.v)}" data-tip="${esc(`<b>${esc(d.name)}</b><br>Beat ${p100(d.v)} of similar signings<br>${who[d.name].signings} signings`)}"` : ""}/>`; });
  });
  return svg(w, h, s);
});
let dirNow = "Monchi";
const LABELLED = ["Markus Krösche", "Giovanni Sartori", "Monchi", "Luís Campos", "Michael Edwards", "Giuseppe Marotta", "Piero Ausilio", "Andrea Berta", "Sven Mislintat", "Sebastian Kehl", "Víctor Orta", "Fabio Paratici", "Max Eberl", "Ed Woodward", "Dan Ashworth", "Txiki Begiristain", "Walter Sabatini", "Simon Rolfes"];
const drawDir = chart("#c-dir", (w) => {
  const h = Math.min(560, w * 0.86), l = 8, b = 40, X = (v) => l + ((v - 0.43) / 0.17) * (w - l - 12), Y = (v) => h - b - ((v - 0.34) / 0.26) * (h - b - 24), used = [], hitBox = (a) => used.some((q) => a[0] < q[2] && a[2] > q[0] && a[1] < q[3] && a[3] > q[1]);
  let s = L(X(0.5), 20, X(0.5), h - b, { stroke: C.soft, dash: "6 4" }) + L(l, Y(0.5), w, Y(0.5), { stroke: C.soft, dash: "6 4" });
  s += T(l, 8, "↑ Signings played more", { size: 12.5, fill: C.soft }) + T(w, h - 14, "Signings brought back more money →", { size: 12.5, fill: C.soft, anchor: "end" });
  DP.forEach((d) => used.push([X(d.est) - 8, Y(d.play_est) - 8, X(d.est) + 8, Y(d.play_est) + 8]));
  let names = "", dots = "";
  [dirNow, ...LABELLED.filter((n) => n !== dirNow)].forEach((n) => {
    const d = who[n], cx = X(d.est), cy = Y(d.play_est), t = n.split(" ").pop(), tw = t.length * 7.4;
    const spot = [[cx + 12, cy, "start"], [cx - 12, cy, "end"], [cx, cy - 17, "middle"], [cx, cy + 17, "middle"]].find(([x, y, a]) => { const x0 = a === "start" ? x : a === "end" ? x - tw : x - tw / 2, box = [x0, y - 7, x0 + tw, y + 7]; return x0 > 0 && x0 + tw < w && !hitBox(box) && used.push(box); });
    if (spot) names += T(spot[0], spot[1], t, { size: 13, anchor: spot[2], weight: n === dirNow ? 700 : 400, halo: C.paper });
  });
  DP.filter((d) => d.name !== dirNow).concat(who[dirNow]).forEach((d) => { const on = d.name === dirNow; dots += `<circle class="pick" data-dir="${esc(d.name)}" cx="${X(d.est)}" cy="${Y(d.play_est)}" r="${on ? 9 : 7}" fill="${on ? C.card : C.up}" stroke="${on ? C.ink : C.paper}" stroke-width="2" data-tip="${esc(`<b>${esc(d.name)}</b><br>Money: beat ${p100(d.est)}<br>Playing time: beat ${p100(d.play_est)}`)}"/>`; });
  return svg(w, h, s + names + dots);
});
const deals = (list) => `<ul>${list.map((p) => `<li><span>${esc(p.player)} <small>${p.season}</small></span><span class="n">${m(p.cost)} to ${p.back ? m(p.back) : "nothing"}</span></li>`).join("")}</ul>`;
function openDir(name) {
  const d = who[dirNow = name], pd = d.paid, rnd = Math.round(d.beats_stretches * 100);
  $("#d-pick").value = name; drawDir();
  $("#d-card").innerHTML = `<h3>${esc(name)}</h3><p class="sub">${d.spells.map((s) => `${esc(s.club)} ${Math.max(2013, s.from)} to ${s.to && s.to <= 2026 ? s.to : "now"}`).join(", ")}</p>
    <div class="pair"><div><b>${p100(d.est)}</b>beaten on money<br>(${p100(d.lo)} to ${p100(d.hi)})</div><div><b>${p100(d.play_est)}</b>beaten on playing time<br>(${p100(d.play_lo)} to ${p100(d.play_hi)})</div></div>
    <p>${d.signings} signings for ${m(d.spent_m)}, worth ${m(d.back_m)} in sales and players still there. Similar signings would have brought back ${m(d.similar_m)}.</p>
    <p>${rnd >= 50 ? `Better on money than ${Math.min(99, rnd)}% of random stretches at other clubs.` : `Worse on money than ${Math.min(99, 100 - rnd)}% of random stretches at other clubs.`} ${d.lo > 0.5 || d.hi < 0.5 ? `That stands out, but among ${DP.length} people one or two will by chance.` : "That’s within what luck can do."}</p>
    ${pd ? `<p>Fees were ${Math.abs(pd.pct) < 1 ? "about the same as" : `${Math.abs(pd.pct).toFixed(0)}% ${pd.pct > 0 ? "above" : "below"}`} the usual price for the same kind of player${pd.lo < 0 && pd.hi > 0 ? ", which could be chance" : ""} (${pd.n} deals).</p>` : ""}
    <h4>Best returns</h4>${deals(d.best)}<h4>Weakest returns</h4>${deals(d.worst)}`;
}
$("#d-pick").innerHTML = [...DP].sort((a, b) => a.name.localeCompare(b.name)).map((d) => `<option>${esc(d.name)}</option>`).join("");
$("#d-pick").addEventListener("change", (e) => openDir(e.target.value));
$("#c-dir").addEventListener("click", (e) => { const t = e.target.closest("[data-dir]"); if (t) openDir(t.dataset.dir); });
openDir(dirNow);

/* ---------- fund ---------- */
const F = market.fund, rc = market.resale_check, beat = F.years.filter((y) => y.model_pct > y.pool_pct).length;
$("#fund-text").textContent = `Every summer, buy the 20 players under 24 that the model rates furthest above their price (€2m to €30m), put equal money in each, and check back a year later. The picks gained ${F.avg_model_pct.toFixed(0)}% a year on average, against ${F.avg_pool_pct.toFixed(0)}% for all similar players, and did better in ${beat} of ${F.years.length} years. Each year’s picks use only what was known that June.`;
$("#fund-keys").innerHTML = `<span><i class="k-dot"></i>Model’s 20 picks</span><span><i class="k-tick"></i>All similar players</span><span><i class="k-band"></i>90% of random 20-player picks</span>`;
chart("#c-fund", (w) => {
  const Y = F.years, row = 46, l = 56, x = (v) => l + ((v + 20) / 130) * (w - l - 64), h = Y.length * row + 30;
  let s = (w < 480 ? [0, 50, 100] : [0, 25, 50, 75, 100]).map((t) => L(x(t), 0, x(t), h - 26, { stroke: t ? C.grid : C.soft }) + T(x(t), h - 10, t ? sgn(t) : "0%", { size: 12.5, fill: C.soft, anchor: "middle" })).join("");
  Y.forEach((r, i) => {
    const y = i * row + row / 2;
    s += T(0, y, r.bought, { weight: 600 }) + `<rect x="${x(r.random_p5)}" y="${y - 9}" width="${x(r.random_p95) - x(r.random_p5)}" height="18" rx="4" fill="#c9d5cd"/>` + L(x(r.pool_pct), y - 13, x(r.pool_pct), y + 13, { stroke: C.ink, w: 2.5 });
    s += `<circle cx="${x(r.model_pct)}" cy="${y}" r="7" fill="${C.up}" stroke="#fff" stroke-width="2"/>` + T(w, y, sgn(r.model_pct), { anchor: "end", weight: 600 });
    s += hit(0, y - row / 2, w, row, `<b>Summer ${r.bought}</b><br>Model’s picks: ${sgn(r.model_pct)}<br>All ${r.pool} similar players: ${sgn(r.pool_pct)}<br>Random picks: ${sgn(r.random_p5)} to ${sgn(r.random_p95)}<br>${r.winners} of 20 went up`);
  });
  return svg(w, h, s);
});
const g3 = rc.median_fee_gain_by_gap_third_pct;
const worst = [...F.years].sort((a, b) => (a.model_pct - a.pool_pct) - (b.model_pct - b.pool_pct))[0];
$("#fund-real").textContent = `Not proven. Those gains use Transfermarkt’s prices, so I also looked at ${rc.sales} similar players who were later sold for a real fee. The third the model liked most went for ${g3.high.toFixed(0)}% more than their earlier price, against ${g3.low.toFixed(0)}% for the third it liked least. That points the right way, but it’s ${rc.lo > 0 ? "a small effect" : "too weak to rule out luck"}.`;
$("#fund-limits").textContent = `You can’t buy 20 players at list price and sell them all a year later. Wages, agents, signing bonuses and players refusing to move are all left out. A few big winners do much of the work, and the ${worst.bought} picks barely beat the average (${sgn(worst.model_pct)} against ${sgn(worst.pool_pct)}). The rules were set before the first test, but the model has been improved since.`;
$("#fund-picks").innerHTML = [...F.years].reverse().map((y) => `<div><h3>${y.bought}</h3><ul>${y.picks.map((p) => `<li><span>${esc(p.name)}</span><span class="n">${m(p.from)} to ${p.to === null ? "no price" : m(p.to)}</span></li>`).join("")}</ul></div>`).join("");

/* ---------- squad builder: exact knapsack, solved in the browser ---------- */
const SLOTS = [["Goalkeeper", ["Goalkeeper"], [[50, 91]]], ["Right-back", ["Right-Back"], [[86, 70]]], ["Centre-back", ["Centre-Back"], [[63, 75], [37, 75]]], ["Left-back", ["Left-Back"], [[14, 70]]],
  ["Midfield", ["Defensive Midfield", "Central Midfield", "Attacking Midfield"], [[50, 54], [77, 44], [23, 44]]], ["Right wing", ["Right Winger", "Right Midfield"], [[83, 20]]], ["Left wing", ["Left Winger", "Left Midfield"], [[17, 20]]], ["Striker", ["Centre-Forward", "Second Striker"], [[50, 11]]]];
function bestOf(c, k, B) {   // best k players from one position, for every possible budget
  const W = B + 1, dp = new Float64Array((k + 1) * W).fill(-Infinity), keep = c.map(() => new Uint8Array((k + 1) * W)); dp.fill(0, 0, W);
  c.forEach((p, i) => { const cost = Math.ceil(p.value * 2 - 1e-9); for (let j = k; j; j--) for (let b = B; b >= cost; b--) { const v = dp[(j - 1) * W + b - cost] + p.model; if (v > dp[j * W + b]) { dp[j * W + b] = v; keep[i][j * W + b] = 1; } } });
  return { val: dp.subarray(k * W), pick(b) { const out = []; for (let i = c.length - 1, j = k; i >= 0 && j; i--) if (keep[i][j * W + b]) { out.push(c[i]); b -= Math.ceil(c[i].value * 2 - 1e-9); j--; } return out; } };
}
function solveXI(pool, budget) {
  const B = Math.round(budget * 2), groups = SLOTS.map(([, subs, spots]) => bestOf(pool.filter((p) => subs.includes(p.sub)), spots.length, B));
  let tot = new Float64Array(B + 1); const choice = [];
  for (const g of groups) { const next = new Float64Array(B + 1).fill(-Infinity), ch = new Uint16Array(B + 1); for (let b = 0; b <= B; b++) for (let s = 0; s <= b; s++) { const v = tot[b - s] + g.val[s]; if (v > next[b]) { next[b] = v; ch[b] = s; } } tot = next; choice.push(ch); }
  if (!Number.isFinite(tot[B])) return null;
  const xi = []; let b = B; for (let i = groups.length - 1; i >= 0; i--) { xi[i] = groups[i].pick(choice[i][b]); b -= choice[i][b]; } return xi;
}
const banned = new Set(); $("#b-league").innerHTML = `<option value="">All eight leagues</option>` + opts;
function buildXI() {
  const budget = +$("#b-budget").value, maxAge = +$("#b-age").value, lg = $("#b-league").value, long = $("#b-contract").checked;
  $("#b-out").textContent = `€${budget}m`; $("#b-ageout").textContent = maxAge; $("#b-reset").hidden = !banned.size;
  const xi = solveXI(P.filter((p) => !banned.has(p.id) && Math.floor(p.age) <= maxAge && (!lg || p.league === lg) && (!long || (p.contract && p.contract > "2027-06-30"))), budget);
  if (!xi) { $("#b-field").innerHTML = `<p class="none">No full team fits. Raise the budget or the age limit.</p>`; $("#b-totals").innerHTML = ""; return; }
  const all = xi.flat(), sum = (f) => all.reduce((a, p) => a + f(p), 0);
  $("#b-field").innerHTML = `<svg viewBox="0 0 100 130" preserveAspectRatio="none" aria-hidden="true"><g fill="none" stroke="#fff" stroke-opacity=".45" stroke-width=".5"><rect x=".5" y=".5" width="99" height="129"/><path d="M.5 65H99.5M22 .5V20H78V.5M22 129.5V110H78V129.5M37 .5V7H63V.5M37 129.5V123H63V129.5"/><ellipse cx="50" cy="65" rx="13" ry="13"/></g></svg>` +
    xi.map((g, i) => g.map((p, j) => { const [x, y] = SLOTS[i][2][j]; return `<div class="man" style="left:${x}%;top:${y}%"><div class="chip"><button type="button" data-open="${p.id}"><b>${esc(p.name.split(" ").length > 1 ? p.name.split(" ").slice(1).join(" ") : p.name)}</b><span>${m(p.value)}</span></button><button type="button" class="x" data-ban="${p.id}" aria-label="Rule out ${esc(p.name)}">×</button></div></div>`; }).join("")).join("");
  $("#b-totals").innerHTML = `<div><b>${m(sum((p) => p.value))}</b>Price</div><div><b>${m(sum((p) => p.model))}</b>Model value</div><div><b>${(sum((p) => p.age) / 11).toFixed(1)}</b>Average age</div>`;
}
$("#b-form").addEventListener("input", buildXI); $("#b-form").addEventListener("submit", (e) => e.preventDefault());
$("#b-reset").addEventListener("click", () => { banned.clear(); buildXI(); });
$("#b-field").addEventListener("click", (e) => { const o = e.target.closest("[data-open]"), x = e.target.closest("[data-ban]"); if (x) { banned.add(+x.dataset.ban); buildXI(); } else if (o) { open(+o.dataset.open); $("#dossier").scrollIntoView({ block: "center" }); } });
buildXI();

/* ---------- January forecasts ---------- */
const jr = january.replay, [jlo, jhi] = jr.range_80_multipliers;
const LV = january.live, RH = january.rehearsal, longDate = (d) => new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
$("#jan-text").textContent = `On ${january.fixed_on} we fixed a price for ${january.players.toLocaleString("en")} players. As they’re sold, each real fee goes up against that forecast and against Transfermarkt’s price from last June. Closest wins. The forecasts know nothing about this season, so expect big misses: the typical error over the last four Januaries was ${jr.model.typical_error_pct.toFixed(0)}%, against ${jr.transfermarkt_june_value.typical_error_pct.toFixed(0)}% for the June prices.`;
let janView = LV.deals || LV.waiting.length ? "live" : "rehearsal", janAll = false;
const JAN_FIRST = 12, janRows = () => { const rows = janView === "live" ? [...LV.rows].reverse() : [...RH.rows].sort((x, y) => y.fee - x.fee); return janAll ? rows : rows.slice(0, JAN_FIRST); };
const drawJan = chart("#c-jan", (w) => {
  const rows = janRows(), small = w < 620, l = small ? 0 : 290, right = small ? 0 : 74, row = small ? 78 : 50, h = rows.length * row + 30, max = Math.log(6), k = (v) => Math.max(-max, Math.min(max, Math.log(v))), x = (v) => l + 12 + ((k(v) + max) / (2 * max)) * (w - l - right - 24);
  let s = [[0.25, "¼"], [0.5, "½"], [1, "Real fee"], [2, "2×"], [4, "4×"]].map(([v, t]) => L(x(v), 0, x(v), h - 26, { stroke: v === 1 ? C.ink : C.grid, w: v === 1 ? 2 : 1 }) + T(x(v), h - 10, t, { size: 12.5, fill: v === 1 ? C.ink : C.soft, anchor: "middle", weight: v === 1 ? 600 : 400 })).join("");
  rows.forEach((r, i) => {
    const top = i * row, y = top + (small ? 58 : row / 2), a = r.forecast / r.fee, b = r.june / r.fee, move = `${r.club} to ${r.buyer}`.replaceAll("Società Sportiva Lazio S.p.A.", "Lazio").replaceAll("Associazione Sportiva Roma", "AS Roma"), room = small ? w - 60 : l - 10, cut = move.length * 6.3 > room ? move.slice(0, Math.floor(room / 6.3) - 1).trim() + "…" : move;
    s += small ? T(0, top + 14, r.name, { weight: 600, halo: C.paper }) + T(0, top + 33, cut, { size: 12.5, fill: C.soft, halo: C.paper }) + T(w, top + 14, m(r.fee), { anchor: "end", weight: 700, halo: C.paper })
      : T(0, y - 9, r.name, { weight: 600 }) + T(0, y + 10, cut, { size: 12.5, fill: C.soft }) + T(w, y, m(r.fee), { anchor: "end", weight: 700, size: 16 });
    s += L(x(a), y, x(b), y, { stroke: "#c9d5cd", w: 4 });
    [[b, "#8b968f"], [a, C.up]].forEach(([v, col]) => { const off = Math.abs(Math.log(v)) > max; s += `<circle cx="${x(v)}" cy="${y}" r="7" fill="${off ? C.paper : col}" stroke="${off ? col : C.paper}" stroke-width="${off ? 3 : 2}"/>`; });
    s += hit(0, top, w, row, `<b>${esc(r.name)}</b>, ${esc(move)}<br>Real fee: ${m(r.fee)}<br>Model: ${m(r.forecast)}<br>June price: ${m(r.june)}<br>${r.closer === "tie" ? "A tie" : r.closer === "model" ? "The model was closer" : "The June price was closer"}`);
  });
  return svg(w, h, s);
});
function showJan(v) {
  janView = v; const live = v === "live", D = live ? LV : RH, now = new Date(), opens = new Date(LV.opens + "T00:00:00Z"), closed = now > new Date(LV.closes + "T23:59:59Z");
  document.querySelectorAll("#jan-toggle button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === v));
  $("#jan-status").textContent = !live ? `A rehearsal: the same model and the same handicap, trained only on earlier seasons, tried on last January’s ${RH.deals} deals.`
    : `${now < opens && !D.deals ? `No deals yet. The window opens on ${longDate(LV.opens)}.` : !D.deals ? "No deal has counted yet." : `${closed ? "The window is closed. " : ""}${D.deals} ${D.deals === 1 ? "deal" : "deals"} so far.`} Last updated ${longDate(LV.updated)}. Fees come from the press, so this score is provisional. The final one uses Transfermarkt’s fees on 15 February.`;
  $("#jan-board").innerHTML = `<div><span>Model closer</span><b>${D.model_wins ?? 0}</b><small>${D.deals ? `typical error ${D.model_error_pct.toFixed(0)}%` : "&nbsp;"}</small></div><div><span>June price closer</span><b>${D.june_wins ?? 0}</b><small>${D.deals ? `typical error ${D.june_error_pct.toFixed(0)}%` : "&nbsp;"}</small></div>`;
  $("#jan-deals").hidden = !D.deals; if (D.deals) drawJan();
  $("#jan-more").hidden = D.deals <= JAN_FIRST; $("#jan-more").textContent = janAll ? "Show fewer" : `Show all ${D.deals}`;
  $("#jan-src").hidden = !live; $("#jan-src ul").innerHTML = live ? [...LV.rows].reverse().map((r) => `<li>${esc(r.name)}, ${m(r.fee)}: <a href="${esc(r.source)}" rel="noopener">${esc(new URL(r.source).hostname.replace("www.", ""))}</a>${r.note ? ` (${esc(r.note)})` : ""}</li>`).join("") : "";
  $("#jan-wait").innerHTML = live ? LV.waiting.map((r) => `<li><b>${esc(r.name)}</b>, ${esc(r.club)} to ${esc(r.buyer)}: fee not known yet. Forecast ${m(r.forecast)}. <a href="${esc(r.source)}" rel="noopener">Source</a></li>`).join("") : "";
}
$("#jan-toggle").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { janAll = false; showJan(b.dataset.v); } });
$("#jan-more").addEventListener("click", () => { janAll = !janAll; showJan(janView); });
showJan(janView);
$("#t-jan tbody").innerHTML = january.watchlist.map((p) => `<tr><td><b>${esc(p.name)}</b><small>${esc(p.club)}</small></td><td>${esc(p.linked)}<small><a href="${esc(p.source)}" rel="noopener">${esc(p.outlet)}</a></small></td><td class="n"><b>${m(p.fee)}</b></td><td class="n">${m(p.fee * jlo)} to ${m(p.fee * jhi)}</td><td class="n">${m(p.june)}</td></tr>`).join("");
$("#jan-note").innerHTML = `Players the press has linked with a January move. These are rumours, and most reports don’t say whether it would be a sale or a loan. The forecast is the fee if the player is sold, not a prediction that he will be. All ${january.players.toLocaleString("en")} forecasts and the scoring rules are <a href="${january.repo}/tree/main/predictions">on GitHub</a>.`;

/* ---------- clubs ---------- */
$("#c-league").innerHTML = opts;
const cs = models.club_signal, TR = market.trading, TL = market.trading_by_league;
let clubView = "back";
const drawClubs = chart("#c-clubs", (w) => {
  const lg = $("#c-league").value;
  if (clubView === "paid") {
    $("#club-text").textContent = `Each signing is priced by a model that knows the player and his market value but not who is buying. This shows how far each club’s fees sit above or below that price. Most of it is noise: the model’s typical miss on a single deal is ${models.fee_test_2025_26["LightGBM, plus prior value"].median_abs_pct_error.toFixed(0)}%, while clubs in the same league really differ by only about ${cs.between_club_sd_pct.toFixed(0)}%. Trust the big gaps, not the exact order.`;
    $("#club-note").textContent = "Clubs with at least 8 paid signings since 2021/22. Small samples are pulled toward their league’s average, and lines are 95% ranges.";
    return intervals(w, clubs.filter((c) => c.league === lg).map((c) => ({ label: c.club, pct: c.premium_pct, lo: c.lo, hi: c.hi, color: c.lo > 0 ? C.down : c.hi < 0 ? C.up : C.soft,
      tip: `<b>${esc(c.club)}</b><br>${sgn(c.premium_pct)} against model price (${sgn(c.lo)} to ${sgn(c.hi)})<br>${c.deals} signings, €${c.spend_m.toFixed(0)}m spent` })),
      { min: -65, max: 95, ticks: w < 520 ? [-50, 0, 50] : [-50, -25, 0, 25, 50, 75], labelW: 210, row: 34, zero: "Model price" });
  }
  $("#club-text").textContent = `Take every player a club paid for from 2021/22 to 2024/25. Add up what it sold them for, plus what those still there are worth, and count players who left for free as zero. ${LEAGUE[lg]} clubs together have €${TL[lg].multiple.toFixed(2)} to show for every €1 spent. For comparison: ${Object.keys(LEAGUE).filter((k) => k !== lg && ["GB1", "ES1", "PO1", "BE1"].includes(k)).map((k) => `${LEAGUE[k]} €${TL[k].multiple.toFixed(2)}`).join(", ")}.`;
  $("#club-note").textContent = "Clubs with at least 8 paid signings in those four seasons, valued in June 2026. Wages, agents, academy players and trophies aren’t counted. A few big deals can swing a small club.";
  const rows = TR.filter((c) => c.league === lg), row = 34, lw = Math.min(210, w * 0.42), max = Math.max(2, ...rows.map((r) => r.multiple)), x = (v) => lw + (v / max) * (w - lw - 60), h = rows.length * row + 30;
  let s = "", tags = "", hits = "";
  rows.forEach((r, i) => { const y = i * row + row / 2, X = x(r.multiple), long = r.club.length * 7.4 > lw - 10, words = r.club.split(" "), cut = Math.ceil(words.length / 2);
    s += long && words.length > 1 ? T(0, y - 8, words.slice(0, cut).join(" "), { size: 13 }) + T(0, y + 8, words.slice(cut).join(" "), { size: 13 }) : T(0, y, r.club);
    s += `<path d="M${lw} ${y - 8}H${X - 4}Q${X} ${y - 8} ${X} ${y - 4}V${y + 4}Q${X} ${y + 8} ${X - 4} ${y + 8}H${lw}Z" fill="${r.multiple >= 1 ? C.up : C.down}"/>`; tags += T(X + 8, y, "€" + r.multiple.toFixed(2), { weight: 600 });
    hits += hit(0, y - row / 2, w, row, `<b>${esc(r.club)}</b><br>${r.signings} signings for €${r.cost_m.toFixed(0)}m<br>Worth €${r.back_m.toFixed(0)}m now, €${r.cash_m.toFixed(0)}m of it from ${r.sold} sales<br>${r.free} left for free`); });
  s += L(x(1), 0, x(1), h - 24, { stroke: C.ink, w: 1.5, dash: "6 4" }) + T(x(1), h - 10, "Money back: €1.00", { size: 12.5, fill: C.soft, anchor: "middle" });
  return svg(w, h, s + `<g stroke="#fff" stroke-width="5" stroke-linejoin="round" style="paint-order:stroke">${tags}</g>` + hits);
});
$("#club-toggle").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; clubView = b.dataset.v; document.querySelectorAll("#club-toggle button").forEach((q) => q.setAttribute("aria-pressed", q === b)); drawClubs(); });
$("#c-league").addEventListener("change", drawClubs);

/* ---------- method ---------- */
/* ---------- what would you have to believe? ---------- */
const signed = believe.deals, disc = (k) => 1 / (1 + believe.rate) ** k, annuity = disc(1) + disc(2) + disc(3);
const belief = { i: Math.max(0, signed.findIndex((d) => d.player === "Virgil van Dijk")), rating: 0, share: 0, resale: 0, income: 0 };
const deal = () => signed[belief.i];
const pays = (d, b) => {
  const at = Math.min(d.gain.length - 1, (Math.max(0, b.rating - d.backup) * b.share * d.rate) / believe.step), lo = Math.floor(at), hi = Math.min(d.gain.length - 1, lo + 1);
  const results = (d.gain[lo] + (d.gain[hi] - d.gain[lo]) * (at - lo)) * annuity, income = d.income * (b.income / 100) * annuity, resale = b.resale * disc(3);
  return { points: at * believe.step, results, income, resale, wages: d.wages, worth: results + income + resale - d.wages };
};
const needs = (d, b) => {   // move one belief, keep the others
  const short = d.fee - pays(d, b).worth, top = pays(d, { ...b, rating: 99 }).worth >= d.fee;
  let lo = 40, hi = 99;
  for (let k = 0; k < 40; k++) { const mid = (lo + hi) / 2; if (pays(d, { ...b, rating: mid }).worth >= d.fee) hi = mid; else lo = mid; }
  return { resale: b.resale + short / disc(3), income: b.income + (100 * short) / (d.income * annuity), rating: top ? hi : null };
};
const num1 = (x) => x.toFixed(1).replace(/\.0$/, "");
const money0 = (x) => (Math.round(x) < 0 ? "−" : "") + "€" + Math.abs(Math.round(x)) + "m";
const drawBelief = chart("#c-believe", (w) => {
  const d = deal(), v = pays(d, belief), lw = Math.min(150, w * 0.4), right = 52, row = 34;
  const rows = [["Prize money", 0, v.results, C.up], ["Commercial", v.results, v.results + v.income, C.up], ["Resale today", v.results + v.income, v.results + v.income + v.resale, C.up], ["Extra wages", v.worth, v.worth + v.wages, C.down], ["Total worth", Math.min(0, v.worth), Math.max(0, v.worth), C.ink]];
  const min = Math.min(0, v.worth) * 1.05, max = Math.max(d.fee * 1.12, (v.worth + v.wages) * 1.04), x = (q) => lw + ((q - min) / (max - min)) * (w - lw - right), h = rows.length * row + 26;
  let s = L(x(0), 0, x(0), h - 24, { stroke: C.soft });
  rows.forEach(([name, a, b, color], i) => {
    const y = i * row + row / 2, value = i === 3 ? -v.wages : i === 4 ? v.worth : b - a;
    s += T(0, y, name, { weight: i === 4 ? 700 : 400 }) + (b - a > 0.005 ? `<rect x="${x(a)}" y="${y - 9}" width="${Math.max(1.5, x(b) - x(a))}" height="18" fill="${color}"/>` : "") + T(w, y, money0(value), { anchor: "end", weight: 600 });
  });
  s += L(x(d.fee), 0, x(d.fee), h - 24, { stroke: C.ink, w: 2, dash: "5 4" }) + T(x(d.fee), h - 10, `Fee ${money0(d.fee)}`, { anchor: x(d.fee) > w - 60 ? "end" : "middle", size: 13, weight: 600 });
  return svg(w, h, s);
});
const seasonName = (s) => `${s}/${String((s + 1) % 100).padStart(2, "0")}`;
function showBelief() {
  const d = deal(), v = pays(d, belief), n = needs(d, belief), over = v.worth - d.fee;
  $("#w-rating-out").textContent = num1(belief.rating); $("#w-share-out").textContent = Math.round(belief.share * 100) + "%"; $("#w-resale-out").textContent = money0(belief.resale); $("#w-income-out").textContent = `+${num1(belief.income)}%`;
  document.querySelectorAll("#w-preset button").forEach((b) => b.setAttribute("aria-pressed", ["rating", "share", "resale"].every((k) => belief[k] === d[b.dataset.v][k]) && belief.income === 0));
  $("#w-verdict").textContent = Math.abs(over) < 0.5 ? "The fee just breaks even" : over > 0 ? `The fee pays off, with ${money0(over)} to spare` : `The fee falls ${money0(-over)} short`;
  $("#w-live").textContent = $("#w-verdict").textContent;
  $("#w-sum").textContent = `${d.player} adds ${num1(v.points)} league points a season in this version, worth ${money0(v.results)} in prize money over three years.`;
  $("#w-need-head").textContent = over >= 0 ? "Change just one, and it still pays off down to" : "Change just one, and to pay off you need";
  const pct = Math.max(0, n.income);
  $("#w-need").innerHTML = [["Resale price", n.resale <= 0 ? "nothing at all" : money0(n.resale)], ["EA rating", n.rating === null ? "no rating is enough" : over >= 0 && n.rating <= d.backup ? "any rating" : num1(n.rating)], ["Extra commercial income", `+${num1(pct)}% a year`]].map(([a, b]) => `<li><span>${a}</span><b>${b}</b></li>`).join("");
  const r = d.real;
  $("#w-about").textContent = `Joined ${d.club} in ${d.winter ? "the winter of " : ""}${seasonName(d.season)} for ${money0(d.fee)}, aged ${Math.floor(d.age)}. Points only count above the club’s usual backup, rated ${Math.round(d.backup)}. “What really happened” is his average rating and minutes over ${r.seasons}, and ${r.sold ? `the ${money0(r.resale)} he was sold for` : `the ${money0(r.resale)} Transfermarkt valued him at three years on, as he hadn’t been sold`}.`;
  drawBelief();
}
const preset = (k) => { Object.assign(belief, { rating: deal()[k].rating, share: deal()[k].share, resale: deal()[k].resale, income: 0 }); $("#w-rating").value = belief.rating; $("#w-share").value = belief.share * 100; $("#w-resale").value = belief.resale; $("#w-income").value = 0; showBelief(); };
$("#w-pick").innerHTML = signed.map((d, i) => `<option value="${i}">${esc(d.player)}, ${esc(d.club)}, ${seasonName(d.season)} (${money0(d.fee)})</option>`).join("");
$("#w-pick").value = belief.i;
$("#w-pick").addEventListener("change", (e) => { belief.i = +e.target.value; preset("expected"); });
$("#w-preset").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) preset(b.dataset.v); });
for (const k of ["rating", "share", "resale", "income"]) $(`#w-${k}`).addEventListener("input", (e) => { belief[k] = k === "share" ? e.target.value / 100 : +e.target.value; showBelief(); });
$("#w-form").addEventListener("submit", (e) => e.preventDefault());
preset("expected");
const paidOff = signed.filter((d) => pays(d, { ...d.real, income: 0 }).worth >= d.fee).map((d) => d.player.split(" ").pop()), WORDS = ["None", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"];
$("#w-point").textContent = `Across the league’s signings from 2016/17 to 2024/25, an extra point earned about €${believe.point.earned.toFixed(0)}m. For the fees to pay off it would need to earn about €${believe.point.needed.toFixed(0)}m. The gap stayed between ${Math.round(believe.point.ratio[0])} and ${Math.round(believe.point.ratio[1])} times whichever assumptions we tried. Even with hindsight, ${WORDS[paidOff.length].toLowerCase()} of these ${WORDS[signed.length].toLowerCase()} deals paid off: ${paidOff.slice(0, -1).join(", ")} and ${paidOff.at(-1)}.`;
$("#w-test").textContent = `We wrote down the rules, then tested the starting values on ${believe.signings} signings. The ones that looked cheap did no better than similar signings that looked expensive. So use this to question a fee, not to choose a player.`;
$("#w-note").innerHTML = `Future money is discounted at ${believe.rate * 100}% a year. Ticket sales and sponsorship that grow with winning are left out, so real deals are worth somewhat more than shown. Wages are estimates scaled to clubs’ accounts and stay as expected on the day. Some prize and European money is averaged. Commercial income is known for 2016/17 and scaled up from there. The twelve deals were picked for being famous, so they aren’t typical. <a href="${january.repo}/blob/main/data/ref/worth_rules.md">Full rules, and what failed</a>.`;

const ft = models.fee_test_2025_26, pt = models.player_tests["2025/26"];
$("#t-acc tbody").innerHTML = [["Market value: league average", pt.league_average], ["Market value: this model", pt.lightgbm], ["Transfer fee: performance only", ft["LightGBM, performance only"]], ["Transfer fee: Transfermarkt’s price", ft["Prior market value, as it is"]], ["Transfer fee: model using both", ft["LightGBM, plus prior value"]]]
  .map(([n, r]) => `<tr><td>${n}</td><td class="n">${r.median_abs_pct_error.toFixed(0)}%</td><td class="n">${r.within_25pct.toFixed(0)}%</td></tr>`).join("");
const tmErr = ft["Prior market value, as it is"].median_abs_pct_error, bothErr = ft["LightGBM, plus prior value"].median_abs_pct_error;
$("#acc-text").textContent = `Transfermarkt’s own price misses real fees by ${tmErr.toFixed(0)}% in a typical deal. Adding contract length, ratings and form cuts that to ${bothErr.toFixed(0)}%. Performance data without Transfermarkt’s price does slightly worse than it.`;
$("#limits").innerHTML = [`Contract length is known for ${Math.round(100 * econ.contract_share_known)}% of deals, all from records dated before the transfer. The rest are kept and marked unknown.`,
  "Defenders and goalkeepers are judged partly on EA Sports FC ratings. They help a lot, but they’re opinions and may follow a player’s reputation.",
  `Transfermarkt’s price moves about ${market.tm_follows_fee.share_of_gap_closed_pct.toFixed(0)}% of the way toward the fee after a deal. The headline returns use real sale fees to avoid this. The year-later values and the fund still rely on its prices.`,
  "Real returns only cover fees that were made public, so they’re slightly too low.",
  "About one in eleven regular players in 2013/14 still has no transfer history. By 2020/21 it’s about one in a hundred.",
  "Comparing the same player across moves is as close as this gets to an experiment. Players still move for reasons the data doesn’t show."].map((t) => `<li>${t}</li>`).join("");
document.fonts?.ready.then(() => charts.forEach((f) => f()));
