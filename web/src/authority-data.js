// Input is the checked-in output of pipeline/authority/build.py.
// The web page, full download and selection downloads share this one dataset.
window.LihtcAuthorityData = (() => {
  "use strict";
  const scale = 100000; // Some effective rates have five decimal places.
  const fields =
    "calendar_year,state_code,jurisdiction,jurisdiction_type,population,dollars_per_person,minimum_dollars,formula_branch,base_annual_credit_dollars_unrounded,base_status,national_pool_credit_dollars,pool_status,population_source,formula_source,pool_source".split(
      ",",
    );
  const amountField = "base_annual_credit_dollars_unrounded";
  const poolField = "national_pool_credit_dollars";
  const check = (ok) => {
    if (!ok) throw new Error("Invalid credit authority data");
  };
  function exact(str) {
    if (str === "") return null;
    check(/^\d+(\.\d{1,5})?$/.test(str));
    const [whole, frac = ""] = str.split(".");
    const value = Number(whole) * scale + Number(frac.padEnd(5, "0"));
    check(Number.isSafeInteger(value));
    return value;
  }
  // The source has one physical line per record. Quoted fields include
  // jurisdiction names such as "Virgin Islands, U.S.".
  function readRecord(line) {
    const parts = [];
    const field = /(?:^|,)("(?:[^"]|"")*"|[^",]*)/gy;
    let m;
    while ((m = field.exec(line)) !== null) {
      check(m[0].length > 0);
      parts.push(m[1].startsWith('"') ? m[1].slice(1, -1).replaceAll('""', '"') : m[1]);
      if (field.lastIndex === line.length) break;
    }
    check(parts.length === fields.length && field.lastIndex === line.length);
    const r = Object.fromEntries(fields.map((key, i) => [key, parts[i]]));
    check(/^[A-Z]{2}$/.test(r.state_code) && /^[A-Za-z., ]+$/.test(r.jurisdiction));
    check(/^\d{4}$/.test(r.calendar_year));
    check(/^\d+(\.\d+)?$/.test(r.dollars_per_person));
    for (const key of ["minimum_dollars", "population", poolField]) check(/^\d*$/.test(r[key]));
    for (const key of ["formula_source", "population_source", "pool_source"]) {
      if (!r[key]) continue;
      const url = new URL(r[key]);
      check(
        url.protocol === "https:" &&
          ["www.irs.gov", "www.govinfo.gov", "www2.census.gov"].includes(url.hostname),
      );
    }
    r.year = Number(r.calendar_year);
    r.amount = exact(r[amountField]);
    r.pool = r[poolField] === "" ? null : Number(r[poolField]);
    check((r.amount === null) === (r.base_status === "unknown_population"));
    const beforePool = r.year < 1992;
    check((r.pool === null) === beforePool);
    return r;
  }
  function sum(rows, field) {
    if (rows.some((r) => r[field] === null)) return null;
    const total = rows.reduce((total, r) => total + r[field], 0);
    check(Number.isSafeInteger(total));
    return total;
  }
  function combine(rows, code, label) {
    const amount = sum(rows, "amount"),
      pool = sum(rows, "pool");
    const first = rows[0];
    const links = (key) => [...new Set(rows.map((r) => r[key]).filter(Boolean))].join(" ");
    return {
      ...first,
      state_code: code,
      jurisdiction: label,
      jurisdiction_type: "aggregate",
      population: "",
      formula_branch: "",
      amount,
      pool,
      [amountField]: amount === null ? "" : String(amount / scale),
      [poolField]: pool ?? "",
      base_status:
        amount === null
          ? "incomplete_coverage"
          : first.year < 1991
            ? "census_reconstruction"
            : "irs_table_sum",
      pool_status: pool > 0 ? "total" : first.pool_status,
      formula_source: links("formula_source"),
      population_source: links("population_source"),
      pool_source: links("pool_source"),
      minimumCount: rows.filter((r) => r.formula_branch === "minimum").length,
    };
  }
  function parse(text) {
    const lines = text.trim().split(/\r?\n/);
    check(lines.shift() === fields.join(","));
    const series = new Map(),
      names = new Map();
    for (const line of lines) {
      const r = readRecord(line);
      if (!series.has(r.year)) series.set(r.year, new Map());
      const year = series.get(r.year);
      check(!year.has(r.state_code));
      year.set(r.state_code, r);
      names.set(r.state_code, r.jurisdiction);
    }
    const years = [...series.keys()].sort((a, b) => a - b);
    const codes = [...names.keys()].sort((a, b) => names.get(a).localeCompare(names.get(b), "en"));
    check(years[0] === 1987 && years.at(-1) >= 2026 && codes.length === 56);
    names.set("US", "50 states + DC");
    names.set("ALL", "50 states + DC + territories");
    const rankings = new Map();
    for (const [i, y] of years.entries()) {
      const yr = series.get(y);
      const rows = codes.map((c) => yr.get(c));
      check(y === years[0] + i && rows.every(Boolean));
      const states = rows.filter((r) => r.jurisdiction_type !== "territory");
      check(states.length === 51 && states.every((r) => r.amount !== null));
      yr.set("US", combine(states, "US", names.get("US")));
      yr.set("ALL", combine(rows, "ALL", names.get("ALL")));
      const ranked = rows.filter((r) => r.amount !== null).sort((a, b) => b.amount - a.amount);
      ranked.forEach((r, i) => {
        r.rank = i && ranked[i - 1].amount === r.amount ? ranked[i - 1].rank : i + 1;
      });
      rankings.set(y, ranked);
    }
    return { years, codes, names, rankings, get: (c, y) => series.get(y)?.get(c) };
  }
  // The early reference series is separate from the all-jurisdiction record.
  const formulaCode = (code, year) => (code === "ALL" && year < 1994 ? "US" : code);
  function exportCsv(rows, extraFields = []) {
    const columns = [...fields, ...extraFields];
    const quote = (v) => '"' + String(v).replaceAll('"', '""') + '"';
    return (
      [columns.join(","), ...rows.map((r) => columns.map((k) => quote(r[k])).join(","))].join(
        "\r\n",
      ) + "\r\n"
    );
  }
  return { parse, exportCsv, scale, exact, formulaCode };
})();
