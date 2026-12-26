// One focusable range control drives both charts. The SVG follows the actual
// panel width, keeping labels at a readable size on smaller screens.
"use strict";
window.drawAuthorityChart = function ({ root, years, selected, year, get, name, dollars }) {
  const q = (s) => root.querySelector(s);
  const compare = selected.length === 2;
  const scale = window.LihtcAuthorityData.scale;
  function nominal(v) {
    const [unit, suffix] =
      v >= 1e9 ? [1e9, "B"] : v >= 1e6 ? [1e6, "M"] : v >= 1000 ? [1e3, "K"] : [1, ""];
    return "$" + Number((v / unit).toFixed(2)) + suffix;
  }
  if (!q(".plot").clientWidth) return;
  const w = q(".plot").clientWidth,
    h = root.clientWidth > 648 ? (compare ? 273 : 291) : compare ? 220 : 242,
    l = w < 370 ? 48 : 55,
    right = compare ? 14 : 20,
    top = 18,
    base = h - 29;
  const start = years[0],
    end = years.at(-1);
  const yrs = years,
    cs = selected;
  const inRange = year >= start && year <= end;
  const centered = compare || start === end;
  const step = (w - l - right) / (yrs.length - (centered ? 0 : 1)),
    x = (y) => l + (y - start + (centered ? 0.5 : 0)) * step;
  const { formulaCode } = window.LihtcAuthorityData;
  const value = (c, t) => get(formulaCode(c, t), t).amount;
  const amounts = yrs.flatMap((y) => cs.map((c) => value(c, y)));
  const mx = Math.max(scale, ...amounts) / scale;
  const magnitude = 10 ** Math.floor(Math.log10(mx / 4)),
    inc =
      ([1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((i) => i * magnitude >= mx / 4) || 10) * magnitude;
  const hi = inc * 4,
    py = (m) => base - ((base - top) * m) / scale / hi;
  const txt = (u, v, t, align = "middle", color = "var(--muted)", bold = false) =>
    `<text x="${u}" y="${v}" font-size="11.5" text-anchor="${align}" fill="${color}" font-weight="${bold ? 650 : 400}">${t}</text>`;
  const y = year,
    slide = q(".scrub");
  slide.hidden = amounts.every((amount) => amount === null);
  if (compare) {
    const title = "Annual authority · " + (start === end ? start : start + "–" + end);
    if (q(".rangeTitle").textContent !== title) q(".rangeTitle").textContent = title;
    q(".legend").innerHTML = cs
      .map((c) => '<span><i class="swatch"></i>' + name(c) + "</span>")
      .join("");
  }
  if (slide.hidden) {
    q(".readout").hidden = true;
    q(".drawing").innerHTML =
      '<p class="empty-range">Choose an end year of 1994 or later to see available data.</p>';
    return;
  }
  slide.min = start;
  slide.max = end;
  // When the summary year is outside the plot, start keyboard exploration
  // at the nearer edge without marking that year as selected.
  const cursor = Math.min(end, Math.max(start, y));
  slide.value = cursor;
  slide.setAttribute(
    "aria-valuetext",
    cursor +
      " · " +
      cs
        .map((c) => {
          const code = formulaCode(c, cursor);
          return name(code) + (code !== c ? " only" : "") + " " + dollars(value(c, cursor));
        })
        .join(", ") +
      (cursor < 1991 && cs.some((c) => value(c, cursor) !== null)
        ? " · Estimated credit authority"
        : "") +
      (inRange ? "" : " · Press Enter to show this year"),
  );
  Object.assign(slide.style, {
    top: top + "px",
    height: h - top + "px",
    left: (start === end ? l : x(start)) + "px",
    width: (start === end ? step : x(end) - x(start)) + "px",
  });
  const coverage =
    formulaCode(cs[0], start) !== cs[0] ? ". Before 1994, 50 states and DC only" : "";
  let svg = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img" aria-label="${cs.map(name).join(" and ")} regular formula authority from ${start} to ${end}${coverage}">`;
  for (let i = 0; i <= 4; i++) {
    let yy = base - (i * (base - top)) / 4;
    svg +=
      `<path d="M${l} ${yy}H${w - right}" stroke="${i ? "#dce6ef" : "#a1b7ca"}" stroke-dasharray="${i ? "3 3" : "none"}"/>` +
      txt(l - 7, yy + 4, nominal(i * inc), "end");
  }
  if (compare) {
    const gap = Math.min(2, step * 0.1);
    const bw = Math.min(32, step * 0.35);
    if (start < 1991) {
      const boundary = Math.min(w - right, x(1991) - step / 2);
      svg += `<rect x="${l}" y="${top}" width="${boundary - l}" height="${base - top}" fill="#fcf1e9"/>
        <path d="M${boundary} ${top}V${base}" stroke="var(--copper)" stroke-dasharray="3 3"/>`;
    }
    for (let j of yrs) {
      if (j === y)
        svg += `<rect x="${x(j) - Math.min(56, step * 0.47)}" y="${top - 4}" width="${Math.min(112, step * 0.94)}" height="${base - top + 4}" rx="3" fill="${j < 1991 ? "#f5dfd5" : "#eaf1f9"}"/>`;
      cs.forEach((c, i) => {
        const m = get(c, j).amount,
          u = x(j) + ((i ? 1 : -1) * (bw + gap)) / 2,
          v = py(m);
        svg +=
          m === null
            ? `<path d="M${u - bw / 3} ${base - 5}h${(2 * bw) / 3}" stroke="var(--muted)" stroke-width="1.5"/>`
            : `<rect data-year="${j}" x="${u - bw / 2}" y="${v}" width="${bw}" height="${base - v}" rx="${Math.min(2, bw / 4)}" opacity="${j < 1991 ? 0.6 : 1}" fill="${i ? "var(--clay)" : "var(--chartblue)"}"/>`;
      });
    }
    const [first, second] = cs.map((c) => get(c, y));
    const [large, small] = first.amount >= second.amount ? [first, second] : [second, first];
    q(".readout").textContent = cs.some((c) => get(c, y).amount == null)
      ? "Territory formula amounts are unavailable before 1994."
      : large.amount === small.amount
        ? "Both jurisdictions have the same formula amount in " + y + "."
        : large.jurisdiction +
          " had " +
          dollars(large.amount - small.amount) +
          " more in formula authority than " +
          small.jurisdiction +
          " in " +
          y +
          ".";
  } else {
    // Draw each geography independently. Never join the two totals across 1993–94.
    const points = yrs.filter((t) => value(cs[0], t) !== null);
    const line = (times) =>
      times.map((t, i) => (i ? "L" : "M") + x(t) + " " + py(value(cs[0], t))).join(" ");
    svg += `<defs><linearGradient id="maritime-wash" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#6baddc" stop-opacity=".38"/><stop offset="1" stop-color="#a3cbed" stop-opacity=".04"/></linearGradient></defs>`;
    for (const code of new Set(points.map((t) => formulaCode(cs[0], t)))) {
      const segment = points.filter((t) => formulaCode(cs[0], t) === code);
      const color = code === cs[0] ? "var(--chartblue)" : "var(--copper)";
      const first = segment[0];
      svg += `<g data-series="${code}">`;
      if (segment.length === 1) {
        svg += `<circle cx="${x(first)}" cy="${py(value(code, first))}" r="5" fill="${color}"/>`;
      } else {
        if (code === cs[0])
          svg += `<path d="${line(segment)}V${base}H${x(first)}Z" fill="url(#maritime-wash)"/>`;
        if (first < 1991)
          svg += `<path d="${line(segment.filter((t) => t <= 1991))}" fill="none" stroke="${color}" stroke-width="2.9" stroke-dasharray="4 4"/>`;
        if (segment.at(-1) > 1991)
          svg += `<path d="${line(segment.filter((t) => t >= 1991))}" fill="none" stroke="${color}" stroke-width="2.9" stroke-linejoin="round" stroke-linecap="round"/>`;
      }
      svg += "</g>";
    }
    if (inRange)
      svg += `<path d="M${x(y)} ${top - 4}V${base}" stroke="var(--copper)" stroke-dasharray="4 3" stroke-width="1.5"/>`;
    if (inRange && value(cs[0], y) !== null)
      svg += `<circle cx="${x(y)}" cy="${py(value(cs[0], y))}" r="8" fill="white"/><circle cx="${x(y)}" cy="${py(value(cs[0], y))}" r="5.5" fill="var(--copper)"/>`;
  }
  const ticks =
    yrs.length <= 10
      ? yrs.filter((t) => step > 34 || t % 2 === 0 || t === start || t === end)
      : [
          start,
          ...yrs.filter(
            (t) =>
              t % 5 === 0 &&
              x(t) - x(start) > 41 &&
              x(end) - x(t) > 41 &&
              (w >= 400 || t % 10 === 0),
          ),
          end,
        ];
  let last = -100;
  for (let t of [...new Set(inRange ? [...ticks, y] : ticks)].sort((a, b) => a - b)) {
    if (t !== y && ((inRange && Math.abs(x(t) - x(y)) < 35) || x(t) - last < 35)) continue;
    svg += txt(x(t), base + 20, t, "middle", t === y ? "#994326" : "var(--muted)", t === y);
    last = x(t);
  }
  q(".drawing").innerHTML = svg + "</svg>";
};
