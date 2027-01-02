/* Does it pencil? A development calculator. pencil() is the whole model: plain numbers in, plain numbers out. */
const CITY_BUYER = 0.0075;    // Chicago transfer tax, buyer's part: $3.75 per $500
const SELLER_TAX = 0.0045;    // seller's part: $1.50 per $500 city (CTA), $0.50 state, $0.25 county
const SURCHARGE = homes => homes > 0 ? Math.max(60000, 20000 * homes) : 0;     // tearing down homes in the 606 and Pilsen areas

/* Month by month: your cash goes in first, then the loan. Interest is added to the loan until homes close.
   Homes close evenly over the selling months, and their proceeds pay the loan down. */
function pencil(i) {
  const pct = k => i[k] / 100, whole = k => Math.max(0, Math.round(i[k]));
  const homes = Math.max(1, whole("homes")), build = whole("build"), permit = whole("permit"), sell = Math.max(1, whole("sell"));
  const area = homes * i.sf * (1 + pct("shared")), hard = area * i.hard;
  const buy = i.land * (1 + CITY_BUYER), clear = i.clear + SURCHARGE(whole("teardown"));
  const soft = hard * pct("soft"), spare = hard * pct("spare"), months = permit + build + sell;
  const gross = homes * i.price, selling = gross * (pct("commission") + SELLER_TAX + pct("closing"));
  const closed = m => m <= permit + build ? 0 : Math.floor(homes * (m - permit - build) / sell + 1e-9);
  const spend = Array(months + 1).fill(0);        // spend[m]: paid at the start of month m + 1
  let holding = 0;
  spend[0] += buy;
  for (let m = 0; m < Math.max(1, permit); m++) spend[m] += soft / Math.max(1, permit);
  spend[permit] += clear;
  for (let m = 0; m < Math.max(1, build); m++) spend[permit + m] += (hard + spare) / Math.max(1, build);
  for (let m = 0; m < months; m++) { const c = i.carry * (1 - closed(m) / homes); spend[m] += c; holding += c; }
  const base = spend.reduce((a, b) => a + b, 0), net = (gross - selling) / homes, r = pct("rate") / 12;
  let interest = 0, points = 0, cash = 0, peak = 0;
  for (let k = 0; k < 60; k++) {                  // your cash is a share of the total cost, which includes the interest: repeat until it settles
    const total = base + interest + points, was = total;
    cash = total * (1 - pct("ltc")); points = total * pct("ltc") * pct("points");
    let mine = cash, loan = 0, bank = 0; interest = 0; peak = 0;
    for (let m = 0; m < months; m++) {
      let need = spend[m] + (m ? 0 : points);
      for (const pay of ["bank", "mine"]) { const x = Math.min(need, pay === "bank" ? bank : mine); need -= x; if (pay === "bank") bank -= x; else mine -= x; }
      loan += need; const owed = loan * r; interest += owed; loan += owed; peak = Math.max(peak, loan);
      const got = net * (closed(m + 1) - closed(m)), back = Math.min(loan, got); loan -= back; bank += got - back;
    }
    if (Math.abs(base + interest + points - was) < .01) break;
  }
  const financing = interest + points, cost = base + financing, profit = gross - selling - cost;
  return { area, gross, buy, clear, hard, soft, spare, holding, interest, points, financing, selling, cost, profit, cash, peak, months,
    margin: gross ? profit / gross : -1, onCash: cash > 1 ? profit / cash : null };
}

/* The value of one input that hits the target margin, holding the rest. up: a higher value helps. null: nothing in range works. */
function solve(i, key, up, max) {
  const ok = v => pencil({ ...i, [key]: v }).margin >= i.target / 100;
  let lo = 0, hi = max;
  if (!ok(up ? hi : lo)) return null;
  for (let k = 0; k < 40; k++) { const mid = (lo + hi) / 2; if (ok(mid) === up) hi = mid; else lo = mid; }
  return up ? hi : lo;
}
if (typeof module !== "undefined") module.exports = { pencil, solve };

if (typeof document !== "undefined") (async () => {
  const $ = s => document.querySelector(s), D = await fetch("data/pencil.json").then(r => r.json());
  const money = v => (v < 0 ? "−$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-US");
  const round = v => money(Math.abs(v) >= 100000 ? Math.round(v / 1000) * 1000 : Math.round(v / 100) * 100);
  const short = v => { const a = Math.abs(v), s = v < 0 ? "−$" : "$"; return a >= 999500 ? s + (a / 1e6).toFixed(2) + "M" : s + Math.round(a / 1000) + "K"; };
  const pc = (v, d = 0) => (v < 0 && Math.abs(v * 100) >= .5 / 10 ** d ? "−" : "") + Math.abs(v * 100).toFixed(d) + "%";
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const month = s => new Date(s + "-15").toLocaleDateString("en-US", { month: "long", year: "numeric" });

  const TYPES = {
    house: { name: "House", kind: "house", what: "new house", homes: 1, shared: 40, build: 12, sell: 4 },
    three: { name: "3 condos", kind: "condo", what: "new condo", homes: 3, sf: 1500, shared: 10, build: 12, sell: 5 },
    six: { name: "6 condos", kind: "condo", what: "new condo", homes: 6, sf: 1200, shared: 15, build: 14, sell: 6 },
  };
  const RATE = D.prime.rate + 1;
  const COMMON = { hard: 225, clear: 30000, teardown: 0, soft: 10, spare: 5, permit: 4, carry: 1500, ltc: 75, rate: RATE, points: 1, commission: 5, closing: .5, target: 15 };
  // key, label, before, after, group, hint
  const FIELDS = [
    ["land", "Land price", "$", "", "main"],
    ["hard", "Build cost per square foot", "$", "", "main", "Labor, materials and your contractor's fee."],
    ["price", "Sale price per home", "$", "", "main"],
    ["homes", "Homes", "", "", "size"],
    ["sf", "Square feet per home", "", "sq ft", "size"],
    ["shared", "Basement, halls and stairs", "", "%", "size", "Built space beyond the figure above. A full basement under a two-story house adds up to half."],
    ["clear", "Clearing the site and utility hookups", "$", "", "cost"],
    ["soft", "Design, permits and legal", "", "% of build", "cost"],
    ["spare", "Cushion for surprises", "", "% of build", "cost"],
    ["carry", "Property tax and insurance", "$", "a month", "cost"],
    ["teardown", "Homes torn down in the 606 or Pilsen areas", "", "homes", "cost", "The city charges $20,000 a home there, and at least $60,000 a building. Leave at 0 elsewhere."],
    ["ltc", "Loan covers", "", "% of cost", "loan"],
    ["rate", "Interest rate", "", "%", "loan"],
    ["points", "Upfront loan fee", "", "%", "loan"],
    ["permit", "Months to get permits", "", "months", "time"],
    ["build", "Months to build", "", "months", "time"],
    ["sell", "Months to sell them all", "", "months", "time"],
    ["commission", "Broker commissions", "", "% of sale", "sale"],
    ["closing", "Title and closing costs", "", "% of sale", "sale", "Transfer taxes are added for you: 0.45% of the sale, and 0.75% of the land when you buy."],
    ["target", "Profit you need", "", "% of sales", "sale", "US home builders averaged about 17% in 2024, before paying for their own office."],
  ];
  const WHOLE = new Set(["homes", "teardown", "permit", "build", "sell"]), PCT = new Set(["soft", "spare", "ltc", "commission", "closing", "target", "points", "rate"]), BLANKABLE = new Set(["land", "price"]);
  const field = ([k, label, pre, post, , hint]) => `<div class="field"><label for="f-${k}">${label}</label>
    <span class="box">${pre ? `<i>${pre}</i>` : ""}<input id="f-${k}" data-k="${k}" type="text" inputmode="decimal" autocomplete="off" aria-describedby="h-${k}">${post ? `<i>${post}</i>` : ""}</span><small id="h-${k}">${hint || ""}</small></div>`;
  document.querySelectorAll("[data-group]").forEach(g => g.innerHTML = FIELDS.filter(f => f[4] === g.dataset.group).map(field).join(""));
  const boxes = Object.fromEntries(FIELDS.map(([k]) => [k, $("#f-" + k)]));
  $("#types").innerHTML = Object.entries(TYPES).map(([k, t]) => `<button type="button" data-t="${k}">${t.name}</button>`).join("");
  $("#hood").innerHTML = Object.entries(D.hoods).map(([k, h]) => `<option value="${k}">${esc(h.name)}</option>`).join("") + `<option value="0">Somewhere else</option>`;

  let type = "three", hood = "22", vals = {}, notes = {};
  const defaults = () => {
    const t = TYPES[type], h = D.hoods[hood] || {}, s = h[t.kind], where = h.name || "this area", d = { ...COMMON };
    for (const k of ["homes", "shared", "build", "sell"]) d[k] = t[k];
    d.sf = t.sf || (s && s.sf) || D.city.house.sf;
    d.land = h.land ? h.land.price : null; d.price = s ? s.price : null;
    notes = {
      land: h.land ? `Middle price of ${h.land.n} empty lots sold in ${where}. Yours may be bigger or better placed.` : `Too few empty lots have sold in ${where} to suggest a price. Enter yours.`,
      price: s ? `Middle price of ${s.n} ${t.what}s sold in ${where}.` : `Too few ${t.what}s have sold in ${where} to suggest a price. Enter yours.`,
      sf: type === "house" ? (s ? `Middle size of those new houses, not counting the basement.` : "Not counting the basement.") : "Inside each condo.",
    };
    return d;
  };
  const show = k => { const v = vals[k]; boxes[k].value = v == null ? "" : v.toLocaleString("en-US", { maximumFractionDigits: 2 }); };
  const fill = keys => { const d = defaults(); for (const k of keys || Object.keys(d)) vals[k] = d[k]; FIELDS.forEach(([k]) => show(k)); };
  const parse = (k, s) => {
    const n = parseFloat(String(s).replace(/[^\d.]/g, ""));
    if (!isFinite(n)) return BLANKABLE.has(k) ? null : defaults()[k];
    let v = Math.min(n, PCT.has(k) ? (k === "ltc" ? 100 : 60) : k === "homes" ? 100 : k === "shared" ? 200 : WHOLE.has(k) ? 60 : 1e9);
    if (WHOLE.has(k)) v = Math.round(v);
    return k === "homes" || k === "sell" ? Math.max(1, v) : v;
  };

  const link = () => {
    const d = defaults(), q = new URLSearchParams({ type, area: hood });
    for (const [k] of FIELDS) if (vals[k] !== d[k]) q.set(k, vals[k] == null ? "" : vals[k]);
    return location.origin + location.pathname + "?" + q;
  };
  const load = () => {
    const q = new URLSearchParams(location.search);
    if (Object.hasOwn(TYPES, q.get("type"))) type = q.get("type");
    if (q.has("area")) hood = Object.hasOwn(D.hoods, q.get("area")) ? q.get("area") : "0";
    fill();
    for (const [k] of FIELDS) if (q.has(k)) { vals[k] = parse(k, q.get(k)); show(k); }
  };

  function draw() {
    document.querySelectorAll("#types button").forEach(b => b.setAttribute("aria-pressed", b.dataset.t === type));
    $("#hood").value = hood;
    for (const k of ["land", "price", "sf"]) $("#h-" + k).textContent = notes[k];
    const t = TYPES[type], one = vals.homes === 1, each = one ? "" : " a home", tgt = pc(vals.target / 100);
    const lacks = ["land", "price"].filter(k => vals[k] == null), full = { ...vals, land: vals.land || 0, price: vals.price || 0 };
    const r = pencil(full);
    const maxLand = vals.price == null ? null : solve(full, "land", false, 5e7), minPrice = vals.land == null ? null : solve(full, "price", true, 5e7), maxHard = lacks.length ? null : solve(full, "hard", false, 5000);
    let state, head, say;
    if (lacks.length) {
      state = "wait"; head = lacks.length === 2 ? "Add a land price and a sale price" : lacks[0] === "land" ? "Add a land price" : "Add a sale price";
      say = lacks.length === 2 ? "Fill in both and the answer shows up here." : lacks[0] === "land"
        ? (maxLand == null ? "At these costs and prices, it wouldn't reach your target even with free land." : `To make ${tgt}, the most you could pay for the land is about <b>${round(maxLand)}</b>.`)
        : minPrice == null ? "" : `To make ${tgt}, you'd need to sell for about <b>${round(minPrice)}</b>${each}.`;
    } else {
      state = r.margin * 100 >= vals.target - 1e-6 ? "yes" : r.profit > 0 ? "tight" : "no";
      head = { yes: "It pencils", tight: "It's tight", no: "It doesn't pencil" }[state];
      const m = pc(r.margin, 1);
      say = state === "yes" ? `You'd keep ${m} of sales, at or above the ${tgt} you need.`
        : state === "tight" ? `You'd make money, but only ${m} of sales. You need ${tgt}.` : `You'd lose money: it costs more to build and sell than it brings in.`;
    }
    const ready = !lacks.length;
    $("#verdict").className = "verdictbox " + state;
    $("#verdict").innerHTML = `<h2>${head}</h2>${ready ? `<p class="big">${round(r.profit)}</p><p class="under">${r.profit < 0 ? "loss" : "profit"} on ${short(r.gross)} of sales, over ${r.months} months</p>` : ""}<p class="say">${say}</p>`;
    $("#dock").className = state; $("#dock").innerHTML = `<b>${head}</b>${ready ? `<span>${short(r.profit)} ${r.profit < 0 ? "loss" : "profit"}</span>` : ""}`;
    $("#rest").hidden = !ready;
    if (!ready) return;

    const row = (a, b, n) => `<tr><td>${a}${n ? `<small>${n}</small>` : ""}</td><td>${b}</td></tr>`;
    $("#levers").innerHTML = row("Most you can pay for the land", maxLand == null ? "None" : round(maxLand), maxLand == null ? "Even free land doesn't reach your target." : "") +
      row(`Lowest sale price${each}`, minPrice == null ? "None" : round(minPrice)) +
      row("Most you can spend to build", maxHard == null ? "None" : `$${Math.floor(maxHard)} a sq ft`);
    $("#levers-h").textContent = `To make ${tgt}, changing one thing at a time`;
    $("#cash").innerHTML = row("Cash you put in", round(r.cash)) + row("Loan at its largest", round(r.peak)) + row("Total cost before selling costs", round(r.cost)) +
      row("Return on your cash", r.onCash == null ? "No cash in" : pc(r.onCash), r.onCash == null ? "" : `Over the whole ${r.months} months, not per year.`);

    const parts = [["Land", r.buy, "with the city's transfer tax"], ["Building", r.hard + r.spare, `${Math.round(r.area).toLocaleString("en-US")} sq ft, with the cushion`], ["Site, design and permits", r.clear + r.soft],
      ["Interest and loan fee", r.financing], ["Property tax and insurance", r.holding], ["Commissions and closing", r.selling], [r.profit < 0 ? "Loss" : "Profit", r.profit]];
    const top = Math.max(...parts.map(p => Math.abs(p[1])));
    $("#split").innerHTML = parts.map(([a, v, n], i) => `<tr class="${i === 6 ? "last" : ""}"><td>${a}${n ? `<small>${n}</small>` : ""}</td><td class="barcell" aria-hidden="true"><i style="width:${(Math.abs(v) / top * 100).toFixed(1)}%"></i></td><td>${round(v)}</td><td>${pc(v / r.gross)}</td></tr>`).join("");

    const steps = [-.1, -.05, 0, .05, .1], sign = v => v ? (v > 0 ? "+" : "−") + Math.abs(v * 100) + "%" : "As is";
    $("#whatif").innerHTML = `<thead><tr><td></td><th colspan="5" scope="colgroup">Sale price</th></tr><tr><th scope="col">Build cost</th>${steps.map(s => `<th scope="col">${sign(s)}</th>`).join("")}</tr></thead><tbody>` +
      steps.map(h => `<tr><th scope="row">${sign(h)}</th>${steps.map(p => { const x = pencil({ ...full, hard: full.hard * (1 + h), price: full.price * (1 + p) }).margin; return `<td class="${x * 100 >= vals.target - 1e-6 ? "yes" : x > 0 ? "tight" : "no"}${h || p ? "" : " now"}">${pc(x)}</td>`; }).join("")}</tr>`).join("") + "</tbody>";
    $("#whatif-n").textContent = `Profit as a share of sales. Green reaches your ${tgt}; red loses money.`;
  }

  $("#types").onclick = e => { const b = e.target.closest("button"); if (!b) return; type = b.dataset.t; fill(["homes", "sf", "shared", "build", "sell", "price"]); draw(); };
  $("#hood").onchange = e => { hood = e.target.value; fill(type === "house" ? ["land", "price", "sf"] : ["land", "price"]); draw(); };
  $("#form").addEventListener("input", e => { const k = e.target.dataset.k; if (k) { vals[k] = parse(k, e.target.value); draw(); } });
  $("#form").addEventListener("change", e => { const k = e.target.dataset.k; if (k) show(k); });
  $("#form").addEventListener("submit", e => e.preventDefault());
  $("#reset").onclick = () => { fill(); draw(); };
  $("#share").onclick = async () => {
    const u = link(); history.replaceState(null, "", u);
    try { await navigator.clipboard.writeText(u); $("#shared").textContent = "Link copied. It opens with your numbers."; } catch { $("#shared").textContent = "Copy the link from the address bar. It opens with your numbers."; }
  };
  $("#from-rate").textContent = `Prime rate (${D.prime.rate}%) plus 1 point. Builders paid 7.72% on average for loans on homes built to sell in the third quarter of 2026, plus fees.`;
  $("#from-sales").textContent = `Cook County Assessor records of deeds from ${month(D.since)} to ${month(D.through)}. New homes are those built in roughly the last four years. A neighborhood needs at least 5 sales to get a number. The newest sales take a few months to show up. Some neighborhoods include homes sold below cost through housing programs.`;
  new IntersectionObserver(([x]) => $("#dock").classList.toggle("off", x.isIntersecting)).observe($("#verdict"));
  load(); draw();
})().catch(e => { console.error(e); document.querySelector("#verdict").innerHTML = "<h2>The calculator didn't load</h2><p class='say'>Please refresh the page.</p>"; });
