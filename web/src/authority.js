(() => {
  "use strict";
  const root = document.getElementById("authority");
  const q = (s) => root.querySelector(s);
  const model = window.LihtcAuthorityData;
  const money = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });
  const dollars = (units) => (units == null ? "Unavailable" : money.format(units / model.scale));
  const count = (n) => Number(n).toLocaleString("en-US");
  const pool = (r) => (r.pool === null ? "Not applicable" : money.format(r.pool));
  const reason = (r) =>
    ({
      not_listed: "No receipt listed",
      not_applicable: "Pool began in 1992",
      no_pool_available: "No pool available",
    })[r.pool_status] || "Separate from formula";
  const minimum = (r) => (r.minimum_dollars ? money.format(r.minimum_dollars) : "No state minimum");
  function basis(r) {
    if (r.amount === null) return "Population unavailable";
    const rule = r.formula_branch === "minimum" ? "State minimum" : "Population formula";
    return '<span class="basis">Authority determined by <strong>' + rule + "</strong></span>";
  }

  function setupEstimateHelp() {
    const wrap = q(".history-toggle");
    const button = wrap.querySelector("button");
    const tip = q("#estimate-help");
    let pinned = false;
    function show(visible) {
      if (!visible) pinned = false;
      tip.hidden = !visible;
      button.setAttribute("aria-expanded", String(visible));
    }
    button.addEventListener("pointerenter", (e) => {
      if (e.pointerType === "mouse") show(true);
    });
    wrap.addEventListener("pointerleave", () => {
      if (!pinned && document.activeElement !== button) show(false);
    });
    button.addEventListener("focus", () => show(true));
    button.addEventListener("blur", () => show(false));
    button.addEventListener("click", () => {
      pinned = !pinned;
      show(pinned);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") show(false);
    });
    document.addEventListener("pointerdown", (event) => {
      if (!button.contains(event.target) && !tip.contains(event.target)) show(false);
    });
  }

  function start(data) {
    const { get, codes, names, rankings } = data;
    const name = (c) => names.get(c);
    const yearPicker = q("#authority-year"),
      trend = q("#trend-place"),
      selectors = [q("#compare-0"), q("#compare-1")];
    const tabs = Array.from(root.querySelectorAll('[role="tab"]'));
    const controls = q(".range-controls"),
      fromPicker = q("#compare-from"),
      toPicker = q("#compare-to"),
      chart = q(".chartbox"),
      table = q(".records");
    const latest = data.years.at(-1);
    const params = new URLSearchParams(location.search);
    const valid = (key, list, otherwise) =>
      list.includes(params.get(key)) ? params.get(key) : otherwise;
    let year = data.years.includes(Number(params.get("year")))
      ? Number(params.get("year"))
      : latest;
    let comparison = params.get("view") === "compare";
    let showTable = params.get("table") === "1";
    let page = -1,
      downloadKey = "",
      objectUrl;
    const pageSize = 7;
    setupEstimateHelp();
    const firstYear = data.years[0];
    const defaultFrom = Math.max(firstYear, latest - 9);
    const readYear = (key, fallback) => {
      const value = Number(params.get(key));
      return data.years.includes(value) ? value : fallback;
    };
    function readRange(startKey, endKey, fallback) {
      const from = readYear(startKey, fallback);
      const to = readYear(endKey, latest);
      return { from: Math.min(from, to), to: Math.max(from, to) };
    }
    // Preserve bookmarks made with the original early-years checkbox.
    const fullTrend = params.get("early") === "1" || (!comparison && year < 1991);
    const options = ["ALL", "US", ...codes];
    // Older links may request early years without specifying a geography.
    const earlyLink =
      fullTrend || (!comparison && year < 1994) || readYear("trendTo", latest) < 1994;
    const initialPlace = valid("state", options, earlyLink ? "US" : "ALL");
    const trendStart = initialPlace === "ALL" ? 1994 : 1991;
    const trendRange = readRange("trendFrom", "trendTo", fullTrend ? firstYear : trendStart);
    const comparisonRange = readRange("from", "to", defaultFrom);
    const range = () => (comparison ? comparisonRange : trendRange);
    const years = () => data.years.filter((y) => y >= range().from && y <= range().to);
    for (const y of data.years) {
      fromPicker.add(new Option(y, y));
      toPicker.add(new Option(y, y));
    }
    const selection = () => (comparison ? selectors.map((s) => s.value) : [trend.value]);
    const aggregate = (c) => c === "US" || c === "ALL";
    for (const select of [trend, ...selectors]) {
      for (const code of select === trend ? options : codes)
        select.add(new Option(name(code), code));
    }
    trend.value = initialPlace;
    selectors[0].value = valid("first", codes, aggregate(trend.value) ? "CA" : trend.value);
    selectors[1].value = valid("second", codes, "TX");
    if (selectors[0].value === selectors[1].value)
      selectors[1].value = selectors[0].value === "TX" ? "CA" : "TX";
    function fillYears() {
      yearPicker.replaceChildren(
        ...data.years
          .slice()
          .reverse()
          .map((y) => new Option(y < 1991 ? y + " (estimate)" : y, y)),
      );
    }
    fillYears();

    // Keep the map query separate. Every visible authority selection can be bookmarked.
    function save() {
      const query = new URLSearchParams({
        year,
        state: trend.value,
        first: selectors[0].value,
        second: selectors[1].value,
        ...comparisonRange,
        trendFrom: trendRange.from,
        trendTo: trendRange.to,
      });
      if (comparison) query.set("view", "compare");
      if (showTable) query.set("table", "1");
      if (parentCode) query.set("parent", parentCode);
      if (location.search !== "?" + query)
        history.replaceState(null, "", "?" + query + location.hash);
      window.LihtcNavigation.remember("authority", query);
    }
    function chooseTrend(code) {
      trend.value = code;
      if (!aggregate(code)) {
        if (selectors[1].value === code) selectors[1].value = selectors[0].value;
        selectors[0].value = code;
      }
      parentCode = "";
      notice.hidden = true;
      page = -1;
      render();
    }
    const notice = q("#place-notice");
    let parentCode = valid("parent", codes, "");
    if (parentCode) {
      notice.textContent = "Credit authority is available by state or territory. ";
      const offer = document.createElement("button");
      offer.textContent = "View " + name(parentCode) + " authority";
      offer.onclick = () => {
        comparison = false;
        chooseTrend(parentCode);
        trend.focus();
      };
      notice.append(offer);
      notice.hidden = false;
    } else if (
      ["state", "first", "second", "year", "from", "to", "trendFrom", "trendTo"].some(
        (key) =>
          params.has(key) &&
          params.get(key) !==
            String(
              {
                state: trend.value,
                first: selectors[0].value,
                second: selectors[1].value,
                year,
                ...comparisonRange,
                trendFrom: trendRange.from,
                trendTo: trendRange.to,
              }[key],
            ),
      )
    ) {
      notice.textContent =
        "Part of this link was unavailable. Please check the selected years and jurisdictions.";
      notice.hidden = false;
    }

    function headline(code) {
      const current = get(code, year).amount;
      const previous = year > data.years[0] ? get(code, year - 1).amount : null;
      let change = "";
      if (previous && current !== null) {
        const percent = (current / previous - 1) * 100;
        const priorLabel = year - 1 + (year <= 1991 ? " estimate" : "");
        change = `<span class="delta"><strong>${percent > 0 ? "+" : percent < 0 ? "−" : ""}${Math.abs(percent).toFixed(1)}%</strong> vs. ${priorLabel}</span>`;
      }
      return `<div class="amount"><span class="big">${dollars(current)}</span>${change}</div>`;
    }
    function renderFacts() {
      const code = model.formulaCode(trend.value, year),
        r = get(code, year);
      const reference = code !== trend.value;
      const poolRow = get(trend.value, year);
      const estimate =
        year < 1991 && r.amount !== null ? " <span>· Estimated credit authority</span>" : "";
      q(".headline").innerHTML =
        `<div class="measure-label">${year} regular formula authority${reference ? " · 50 states + DC only" : ""}${estimate}</div>` +
        headline(code) +
        (reference
          ? '<div class="small">The total including territories is unavailable before 1994.</div>'
          : "") +
        (aggregate(code) ? "" : `<div class="small">${basis(r)}</div>`);
      const fact = (title, value, detail) =>
        `<div><div class="micro">${title}</div><b>${value}</b><div class="small">${detail}</div></div>`;
      const byPopulation = r.population
        ? dollars(Number(r.population) * model.exact(r.dollars_per_person)) + " by population"
        : "Territory series starts in 1994";
      const rate = aggregate(code)
        ? fact(
            "Per capita rate",
            "$" + r.dollars_per_person + " per person",
            r.amount === null ? "Territory series starts in 1994" : name(code),
          )
        : fact(
            "Population × rate",
            r.population ? count(r.population) + " × $" + r.dollars_per_person : "Unavailable",
            byPopulation,
          );
      const floor = !r.minimum_dollars
        ? "First applied in 2001"
        : aggregate(code)
          ? "Applied in " + r.minimumCount + " jurisdictions"
          : r.formula_branch === "minimum"
            ? "Above the population amount"
            : "At or below the population amount";
      q(".facts").innerHTML =
        rate +
        fact("Annual minimum", minimum(r), floor) +
        fact(
          "National Pool",
          `<span class="copper">${pool(poolRow)}</span>`,
          reference && year >= 1992 ? name(trend.value) : reason(poolRow),
        );
    }
    function renderProfiles() {
      selectors.forEach((select, index) => {
        const code = select.value,
          r = get(code, year);
        for (const opt of select.options) opt.disabled = opt.value === selectors[1 - index].value;
        const details = r.population
          ? count(r.population) +
            " × $" +
            r.dollars_per_person +
            " · " +
            (r.minimum_dollars ? minimum(r) + " minimum" : "No state minimum before 2001")
          : "Territory series starts in 1994";
        const profile = select.closest(".profile");
        profile.querySelector(".jump").setAttribute("aria-label", "View trend for " + name(code));
        profile.querySelector(".profile-value").innerHTML =
          headline(code) +
          `<div class="calc">${details}<br>${basis(r)}<br>National Pool &nbsp;<strong>${pool(r)}</strong>${r.pool ? "" : " · " + reason(r)}</div>`;
      });
    }
    function renderRanking() {
      const rows = rankings.get(year);
      if (page < 0)
        page = Math.max(
          0,
          Math.floor(rows.findIndex((r) => r.state_code === trend.value) / pageSize),
        );
      const start = page * pageSize;
      q(".ranktitle").textContent = year + " ranking";
      q(".range").textContent =
        `${start + 1}–${Math.min(rows.length, start + pageSize)} of ${rows.length} jurisdictions`;
      q('[data-page="-1"]').disabled = page === 0;
      q('[data-page="1"]').disabled = start + pageSize >= rows.length;
      q(".list").innerHTML = rows
        .slice(start, start + pageSize)
        .map((r) => {
          const chosen = r.state_code === trend.value;
          const value = r.amount / model.scale;
          const abbr = value >= 1e6 ? "$" + (value / 1e6).toFixed(2) + "M" : money.format(value);
          return `<button class="rank" data-code="${r.state_code}" aria-pressed="${chosen}" aria-label="${r.jurisdiction}, rank ${r.rank}, ${dollars(r.amount)}"><span class="num">${r.rank}</span><span class="name">${r.jurisdiction}${chosen ? " ✓" : ""}</span><span>${abbr}</span><span class="track"><i style="width:${(100 * r.amount) / rows[0].amount}%"></i></span></button>`;
        })
        .join("");
    }
    function renderSources(sourceYear, sources) {
      const groups = new Map();
      for (const code of selection()) {
        const r = get(code, sourceYear);
        for (const [field, label] of [
          ["population_source", "Population"],
          ["formula_source", "Formula"],
          ["pool_source", "National Pool"],
        ]) {
          if (field === "pool_source" && sourceYear < 1992) continue;
          for (const url of r[field].split(" ").filter(Boolean)) {
            if (!groups.has(url)) groups.set(url, new Set());
            groups.get(url).add(label);
          }
        }
      }
      sources.replaceChildren();
      const labels = new Set();
      for (const [url, parts] of groups) {
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener";
        const label = Array.from(parts).join(" & ");
        link.textContent = label + (labels.has(label) ? " (supplement)" : "") + " ↗";
        labels.add(label);
        sources.append(link);
      }
    }
    table.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-source-year]");
      if (!button) return;
      const y = Number(button.dataset.sourceYear);
      const dialog = q("#year-sources");
      q("#sources-title").textContent = y + " sources";
      const evidence = q(".evidence");
      evidence.replaceChildren();
      for (const code of selection()) {
        const row = get(code, y);
        const origin =
          row.amount === null
            ? "Population data unavailable"
            : y < 1991
              ? "Credit authority estimated from Census Bureau population figures"
              : "IRS population table";
        const entry = document.createElement("p");
        const place = document.createElement("strong");
        place.textContent = name(code);
        entry.append(
          place,
          document.createElement("br"),
          origin + " · " + dollars(row.amount),
          document.createElement("br"),
          "National Pool · " + pool(row) + (row.pool ? "" : " · " + reason(row)),
        );
        evidence.append(entry);
        if (model.formulaCode(code, y) !== code) {
          const reference = document.createElement("p");
          reference.textContent =
            "50 states + DC only · " +
            (y < 1991
              ? "Credit authority estimated from Census Bureau population figures"
              : "IRS population table") +
            " · " +
            dollars(get("US", y).amount);
          evidence.append(reference);
        }
      }
      renderSources(y, q(".source-links"));
      dialog.showModal();
    });
    function renderRecords() {
      const selected = selection();
      const shown = years().slice().reverse();
      const start = shown.at(-1),
        end = shown[0];
      const key = selected.join("-") + "-" + start + "-" + end;
      const reference = model.formulaCode(selected[0], start) !== selected[0];
      if (key !== downloadKey) {
        downloadKey = key;
        const rows = shown.flatMap((y) => selected.map((c) => get(c, y)));
        const extra = reference
          ? ["states_dc_reference_dollars", "states_dc_reference_status"]
          : [];
        const exported = reference
          ? rows.map((row) => {
              const us = row.year < 1994 ? get("US", row.year) : null;
              return {
                ...row,
                states_dc_reference_dollars: us?.base_annual_credit_dollars_unrounded ?? "",
                states_dc_reference_status: us?.base_status ?? "",
              };
            })
          : rows;
        if (objectUrl) URL.revokeObjectURL(objectUrl);
        objectUrl = URL.createObjectURL(
          new Blob([model.exportCsv(exported, extra)], { type: "text/csv;charset=utf-8" }),
        );
        const link = q(".download");
        link.href = objectUrl;
        link.download = "lihtc-authority-" + key + ".csv";
        link.setAttribute(
          "aria-label",
          "Download CSV for " + selected.map(name).join(" and ") + ", " + start + "–" + end,
        );
      }
      if (!showTable) return;
      const estimates =
        start < 1991 &&
        selected.some((c) => get(model.formulaCode(c, start), start).amount !== null);
      const columns = selected
        .map(
          (c) =>
            `<th scope="col">${comparison ? c + " " : ""}Formula</th>${reference ? '<th scope="col">50 states + DC only (before 1994)</th>' : ""}<th scope="col">${comparison ? c + " " : ""}Pool</th>`,
        )
        .join("");
      const rows = shown
        .map((y) => {
          const values = selected
            .map((c) => {
              const r = get(c, y);
              const context = reference
                ? `<td>${y < 1994 ? dollars(get("US", y).amount) : "—"}</td>`
                : "";
              return `<td>${dollars(r.amount)}</td>${context}<td>${pool(r)}</td>`;
            })
            .join("");
          return `<tr class="${y === year ? "chosen" : ""}"><th scope="row"><button data-source-year="${y}" aria-haspopup="dialog" aria-label="${y} sources">${y}${estimates && y < 1991 ? "*" : ""}</button></th>${values}</tr>`;
        })
        .join("");
      table.innerHTML = `<table><caption>${selected.map(name).join(" and ")} · annual dollars${estimates ? " · * Credit authority estimated from Census Bureau population figures" : ""}<span class="small">Select a year for sources.</span></caption><thead><tr><th scope="col">Year</th>${columns}</tr></thead><tbody>${rows}</tbody></table>`;
    }
    function graph() {
      if (!showTable)
        window.drawAuthorityChart({
          root,
          years: years(),
          selected: selection(),
          year,
          get,
          name,
          dollars,
        });
    }
    function presetStart(button) {
      return button.dataset.span === "all" ? firstYear : latest - Number(button.dataset.span) + 1;
    }
    function renderRange() {
      const { from, to } = range();
      const message = q(".range-note");
      fromPicker.value = from;
      toPicker.value = to;
      for (const button of root.querySelectorAll("[data-span]")) {
        button.setAttribute("aria-pressed", to === latest && from === presetStart(button));
      }
      const notes = [];
      if (year < from || year > to)
        notes.push(
          "The " + year + (comparison ? " summaries are" : " summary is") + " outside this range.",
        );
      const reference = !comparison && trend.value === "ALL" && from < 1994;
      if (reference) {
        notes.push(
          showTable
            ? "Before 1994, the separate reference column covers 50 states + DC only."
            : "Copper shows 50 states + DC only through 1993. The total including territories begins in 1994.",
        );
      }
      const hasEstimates =
        from < 1991 && (reference || selection().some((c) => get(c, from).amount !== null));
      const summaryEstimate =
        year <= 1991 &&
        selection().some((c) => get(model.formulaCode(c, 1990), 1990).amount !== null);
      if (!reference && selection().some((c) => get(c, from).amount === null)) {
        notes.push("Territory formula amounts are unavailable before 1994.");
      }
      if (hasEstimates) {
        const lastEstimate = Math.min(to, 1990);
        const interval = from === lastEstimate ? from : from + "–" + lastEstimate;
        const marker = showTable
          ? "An asterisk marks"
          : comparison
            ? "Lighter bars mark"
            : from === to
              ? "The point marks"
              : "The dashed line marks";
        notes.push(marker + " estimated authority for " + interval + ".");
      } else if (summaryEstimate) {
        notes.push("Credit authority for 1987–1990 is estimated.");
      }
      message.hidden = !notes.length;
      const text = q(".range-message");
      if (text.textContent !== notes.join(" ")) text.textContent = notes.join(" ");
      q(".history").hidden = !hasEstimates && !summaryEstimate;
    }
    function render() {
      tabs.forEach((tab, i) => {
        const selected = i === Number(comparison);
        tab.setAttribute("aria-selected", selected);
        tab.tabIndex = selected ? 0 : -1;
        if (selected) q(".content").setAttribute("aria-labelledby", tab.id);
      });
      yearPicker.value = year;
      renderRange();
      const { from, to } = range();
      q(".split").hidden = comparison;
      q(".side").hidden = showTable;
      q(".profiles").hidden = !comparison;
      q(".facts").hidden = comparison;
      q(".chart-key").hidden = !comparison;
      q(".readout").hidden = !comparison || year < from || year > to;
      chart.hidden = showTable;
      table.hidden = !showTable;
      const slot = comparison ? q(".content") : q(".trend-slot");
      if (chart.parentNode !== slot) {
        if (comparison) table.before(controls, chart);
        else slot.append(controls, chart);
      }
      q(".tabulate").textContent = showTable ? "View chart" : "View table";
      if (comparison) renderProfiles();
      else {
        renderFacts();
        renderRanking();
      }
      const footerSources = q("footer .footlinks");
      renderSources(year, footerSources);
      footerSources.prepend(year + " sources");
      renderRecords();
      graph();
      save();
    }
    function changeYear(value) {
      if (!data.years.includes(value)) return;
      year = value;
      page = -1;
      render();
    }
    function activate(index) {
      comparison = index === 1;
      render();
      tabs[index].focus({ preventScroll: true });
    }
    tabs.forEach((tab, index) => {
      tab.onclick = () => activate(index);
      tab.onkeydown = (e) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
        e.preventDefault();
        activate(e.key === "Home" ? 0 : e.key === "End" ? 1 : 1 - index);
      };
    });
    yearPicker.onchange = () => changeYear(Number(yearPicker.value));
    fromPicker.onchange = () => {
      const active = range();
      active.from = Number(fromPicker.value);
      active.to = Math.max(active.from, active.to);
      render();
    };
    toPicker.onchange = () => {
      const active = range();
      active.to = Number(toPicker.value);
      active.from = Math.min(active.from, active.to);
      render();
    };
    root.querySelectorAll("[data-span]").forEach((button) => {
      button.onclick = () => {
        const active = range();
        active.from = presetStart(button);
        active.to = latest;
        render();
      };
    });
    trend.onchange = () => chooseTrend(trend.value);
    selectors.forEach((select) => (select.onchange = render));
    q(".scrub").oninput = (e) => changeYear(Number(e.target.value));
    function selectCursor(event) {
      if (year < range().from || year > range().to) changeYear(Number(event.target.value));
    }
    q(".scrub").onclick = selectCursor;
    q(".scrub").onkeydown = (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectCursor(event);
      }
    };
    q(".drawing").onclick = (e) => {
      if (!comparison) return;
      const slider = q(".scrub"),
        box = slider.getBoundingClientRect();
      if (slider.hidden || e.clientX < box.left - 44 || e.clientY < box.top) return;
      changeYear(Number(e.clientX < box.left ? slider.min : slider.max));
    };
    q(".tabulate").onclick = () => {
      showTable = !showTable;
      render();
    };
    q(".pager").onclick = (e) => {
      const button = e.target.closest("button");
      if (button && !button.disabled) {
        page += Number(button.dataset.page);
        renderRanking();
      }
    };
    q(".list").onclick = (e) => {
      const button = e.target.closest("button");
      if (!button) return;
      chooseTrend(button.dataset.code);
      q('.rank[aria-pressed="true"]').focus({ preventScroll: true });
    };
    root.querySelectorAll(".jump").forEach((button, i) => {
      button.onclick = () => {
        trend.value = selectors[i].value;
        page = -1;
        showTable = false;
        activate(0);
      };
    });
    q("#workspace").hidden = false;
    q(".actions").hidden = false;
    q("#authority-status").hidden = true;
    render();
    new ResizeObserver(graph).observe(q(".plot"));
  }
  fetch("data/authority.csv")
    .then((response) => {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.text();
    })
    .then((text) => start(model.parse(text)))
    .catch((err) => {
      console.error("Cannot load credit authority", err);
      q("#workspace").hidden = q(".actions").hidden = true;
      const status = q("#authority-status");
      status.hidden = false;
      status.setAttribute("role", "alert");
      status.innerHTML =
        'Credit authority data could not be loaded. <button type="button">Try again</button>';
      status.querySelector("button").onclick = () => location.reload();
    });
})();
