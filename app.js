"use strict";
const { econ, models, clubs, players, january } = window.DATA;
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
const kept = econ.q1_value_kept["12"], kept2 = econ.q1_value_kept["24"];
$("#headline").textContent = `A year later, €1 spent by a Premier League club is worth ${Math.round(kept.GB1.median_value_per_euro * 100)} cents.`;
$("#pitch-note").textContent = `Median across ${Object.keys(LEAGUE).reduce((a, k) => a + kept[k].n, 0).toLocaleString("en")} paid transfers, 2021/22 to 2024/25. “Worth” means Transfermarkt’s estimate, not a resale price.`;
chart("#c-pitch", (w) => {
  const rows = Object.keys(LEAGUE).map((k) => ({ k, ...kept[k], v: kept[k].median_value_per_euro })).sort((a, b) => a.v - b.v);
  const row = 42, pad = 20, h = rows.length * row + pad * 2, x = (v) => w / 2 + ((v - 1) / 0.7) * (w / 2 - 78), y = (i) => pad + i * row + row / 2;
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
    s += hit(0, y(i) - row / 2, w, row, `<b>${LEAGUE[r.k]}</b><br>€${r.v.toFixed(2)} after one year (${r.n} deals)<br>€${kept2[r.k].median_value_per_euro.toFixed(2)} after two years (${kept2[r.k].n} deals)`);
  });
  return svg(w, h, s);
});

/* ---------- question 1 ---------- */
const es = econ.q1_spain_vs_england["main: same fundamentals"], keep = kept.ES1_vs_GB1_value_per_euro, grow = kept.ES1_vs_GB1_player_growth, vsPL = econ.q1_main_all_leagues_vs_pl;
$("#q1-text").textContent = `For a comparable player, a La Liga club pays about ${Math.abs(es.pct).toFixed(0)}% less than a Premier League club. A year on, Spanish signings hold ${keep.pct.toFixed(0)}% more value per euro spent.`;
$("#q1-text2").textContent = `But that’s a discount on price, not better picking: the players themselves gain ${Math.abs(grow.pct).toFixed(0)}% less value than those bought by English clubs. German clubs pay almost exactly what Spanish ones do. England is the outlier.`;
chart("#c-q1", (w) => intervals(w, Object.entries(vsPL).sort((a, b) => b[1].pct - a[1].pct).map(([k, r]) => ({
  label: LEAGUE[k], ...r, color: C.up, tip: `<b>${LEAGUE[k]}</b><br>${sgn(r.pct)} vs a Premier League buyer<br>95% interval: ${sgn(r.lo)} to ${sgn(r.hi)}` })),
  { min: -90, max: 5, ticks: w < 420 ? [-80, -40, 0] : [-80, -60, -40, -20, 0], labelW: 150, zero: "Premier League" }));

/* ---------- question 2 ---------- */
const age = econ.q2_fee_by_age_index_24, chg = econ.q2_value_change_next_year, at = (p, a) => age[p].find((d) => d.age === a).index;
$("#q2-text").textContent = `Hold performance equal and a 20-year-old attacker costs about ${(at("Attack", 20) / 100).toFixed(1)} times what a 24-year-old does. At 30, he costs about half. Buyers are paying for the years ahead, not the season just played.`;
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

/* ---------- question 3 ---------- */
const hg = econ.q3_homegrown, passport = econ.q3_english_passport["main: same fundamentals"], hgMain = hg["main: same fundamentals"];
$("#q3-text").textContent = `Homegrown players do cost ${hg["raw gap"].pct.toFixed(0)}% more on average. Compare players of the same age, form and selling league, and the gap disappears (${sgn(hgMain.pct)}, with a range from ${sgn(hgMain.lo)} to ${sgn(hgMain.hi)}).`;
$("#q3-text2").textContent = `This doesn’t prove there’s no premium. With ${econ.q3_counts.homegrown} homegrown signings, only one of about ${Math.round(econ.q3_smallest_detectable_premium_pct)}% or more would reliably show up. Homegrown here means trained in England or Wales, which is what the squad rule counts, not holding an English passport.`;
chart("#c-q3", (w) => intervals(w, [["Raw average gap", hg["raw gap"]], ["Comparable players", hgMain], ["Same market value too", hg["same prior market value too"]], ["Bought from English clubs", hg["sold by another PL club only"]], ["English passport instead", passport]]
  .map(([label, r]) => ({ label, ...r, color: r.lo > 0 || r.hi < 0 ? C.up : C.soft, tip: `<b>${label}</b><br>${sgn(r.pct)} (${sgn(r.lo)} to ${sgn(r.hi)})<br>${r.n} deals, p = ${r.p.toFixed(2)}` })),
  { min: -40, max: 60, ticks: [-40, -20, 0, 20, 40, 60], labelW: 180, row: 44 }));

/* ---------- player screen ---------- */
const P = players.players.map((p) => ({ ...p, gap: 100 * (p.model / p.value - 1), key: (p.name + " " + p.club).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase() }));
const sl = models.screen_like_for_like, tops = Object.values(sl.top_fifth_excess_pct);
$("#screen-text").textContent = `Tested on six past seasons, the fifth of players the model liked most gained ${Math.min(...tops).toFixed(0)}% to ${Math.max(...tops).toFixed(0)}% more value over the next year than players of the same age and price. Treat it as a list to scout, not a list to buy: only ${sl.share_rising_top.toFixed(0)}% of those picks actually went up, against ${sl.share_rising_all.toFixed(0)}% of everyone.`;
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
    <p class="note">Based on today’s price and what happened to past ${Math.floor(p.age)}-year-olds.</p>`;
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
$("#filters").addEventListener("input", () => { shown = 25; render(); });
$("#filters").addEventListener("submit", (e) => e.preventDefault());
$("#more").addEventListener("click", () => { shown += 25; render(); });
$("#t-players").addEventListener("click", (e) => { const t = e.target.closest("tr[data-id]"); if (!t) return; open(+t.dataset.id); if (innerWidth <= 900) $("#dossier").scrollIntoView({ block: "start" }); });
const first = render()[0]; if (first) open(first.id);

/* ---------- January forecasts ---------- */
const jr = january.replay, [jlo, jhi] = jr.range_80_multipliers;
$("#jan-text").textContent = `These prices were fixed on ${january.fixed_on} and will be scored in February against the real fees. They use nothing newer than June 2026, so expect big misses: replaying the last four Januaries with the same handicap, the typical error was ${jr.model.typical_error_pct.toFixed(0)}%. Transfermarkt’s June prices missed by ${jr.transfermarkt_june_value.typical_error_pct.toFixed(0)}%, and that is the mark to beat.`;
$("#t-jan tbody").innerHTML = january.watchlist.map((p) => `<tr><td><b>${esc(p.name)}</b><small>${esc(p.club)}</small></td><td>${esc(p.linked)}<small><a href="${esc(p.source)}" rel="noopener">${esc(p.outlet)}</a></small></td><td class="n"><b>${m(p.fee)}</b></td><td class="n">${m(p.fee * jlo)} to ${m(p.fee * jhi)}</td><td class="n">${m(p.june)}</td></tr>`).join("");
$("#jan-note").innerHTML = `Players the press has linked with a January move. These are rumours, and most reports don’t say whether it would be a sale or a loan. The forecast is the fee if the player is sold, not a prediction that he will be. All ${january.players.toLocaleString("en")} forecasts and the scoring rules are <a href="${january.repo}/tree/main/predictions">on GitHub</a>.`;

/* ---------- clubs ---------- */
$("#c-league").innerHTML = opts;
const cs = models.club_signal;
$("#club-text").textContent = `Each signing is priced by a model that knows the player and his market value but not who is buying. This shows how far each club’s fees sit above or below that price. Most of it is noise: the model’s typical miss on a single deal is ${models.fee_test_2025_26["LightGBM, plus prior value"].median_abs_pct_error.toFixed(0)}%, while clubs in the same league really differ by only about ${cs.between_club_sd_pct.toFixed(0)}%. Trust the big gaps, not the exact order.`;
const drawClubs = chart("#c-clubs", (w) => intervals(w, clubs.filter((c) => c.league === $("#c-league").value).map((c) => ({
  label: c.club, pct: c.premium_pct, lo: c.lo, hi: c.hi, color: c.lo > 0 ? C.down : c.hi < 0 ? C.up : C.soft,
  tip: `<b>${esc(c.club)}</b><br>${sgn(c.premium_pct)} against model price (${sgn(c.lo)} to ${sgn(c.hi)})<br>${c.deals} signings, €${c.spend_m.toFixed(0)}m spent${c.value_per_euro ? `<br>€${c.value_per_euro.toFixed(2)} of value per €1 after a year (${c.judged} deals)` : ""}` })),
  { min: -65, max: 95, ticks: w < 520 ? [-50, 0, 50] : [-50, -25, 0, 25, 50, 75], labelW: 210, row: 34, zero: "Model price" }));
$("#c-league").addEventListener("change", drawClubs);

/* ---------- method ---------- */
const ft = models.fee_test_2025_26, pt = models.player_tests["2025/26"];
$("#t-acc tbody").innerHTML = [["Market value: league average", pt.league_average], ["Market value: this model", pt.lightgbm], ["Transfer fee: performance only", ft["LightGBM, performance only"]], ["Transfer fee: Transfermarkt’s price", ft["Prior market value, as it is"]], ["Transfer fee: model using both", ft["LightGBM, plus prior value"]]]
  .map(([n, r]) => `<tr><td>${n}</td><td class="n">${r.median_abs_pct_error.toFixed(0)}%</td><td class="n">${r.within_25pct.toFixed(0)}%</td></tr>`).join("");
$("#acc-text").textContent = "Transfermarkt’s own price is hard to beat. Performance data alone predicts fees worse than it does, and combining the two helps only slightly.";
$("#limits").innerHTML = ["The source has little transfer history for players who retired before 2023, so fee results start in 2021/22.",
  "Contract length at the time of past transfers isn’t recorded, though it surely affects fees.",
  "Performance means minutes, goals and assists. Defenders and goalkeepers are judged with much less to go on.",
  "Transfermarkt’s estimates may move because of a big transfer itself, which could flatter leagues that attract attention.",
  "Homegrown status is rebuilt from career history, not taken from an official list.",
  "These are comparisons, not experiments. Similar players can differ in ways the data doesn’t show."].map((t) => `<li>${t}</li>`).join("");
document.fonts?.ready.then(() => charts.forEach((f) => f()));
