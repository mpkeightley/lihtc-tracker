// Run with node tests/check_authority_data.cjs. No browser or network required.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
global.window = {};
require("../web/src/authority-data.js");
const model = window.LihtcAuthorityData;
const read = (file) => fs.readFileSync(path.resolve(__dirname, "..", file), "utf8");
const csv = read("web/data/authority.csv");
const data = model.parse(csv);
assert.equal(read("web/data/annual-checks.csv").trim().replaceAll("\r", ""),
  read("pipeline/authority/annual-checks.csv").trim().replaceAll("\r", ""));
const [header, ...lines] = read("pipeline/authority/annual-checks.csv").trim().split(/\r?\n/);
assert.equal(data.years.length, lines.length);
for (const line of lines) {
  const row = Object.fromEntries(header.split(",").map((key, i) => [key, line.split(",")[i]]));
  const year = Number(row.calendar_year);
  assert.equal(data.get("US", year).amount, model.exact(row.base_states_dc));
  assert.equal(data.get("ALL", year).amount, model.exact(row.base_all_56));
  assert.equal(data.get("ALL", year).pool, row.pool_all_56 === "" ? null : Number(row.pool_all_56));
  const ranks = data.rankings.get(year);
  assert.equal(ranks.length, Number(row.base_rows));
  for (const [i, record] of ranks.entries()) {
    const populationAmount = Number(record.population) * model.exact(record.dollars_per_person);
    assert.equal(record.amount, Math.max(populationAmount, model.exact(row.minimum_dollars) || 0));
    assert.equal(Boolean(record.minimum_dollars), year >= 2001);
    assert.equal(record.rank, 1 + ranks.filter((other) => other.amount > record.amount).length);
    if (i > 0) assert.ok(record.amount <= ranks[i - 1].amount);
  }
}
assert.equal(data.get("PR", 1993).amount, null);
assert.equal(data.get("PR", 1993).pool, 0);
assert.equal(data.get("VI", 1991).jurisdiction, "Virgin Islands, U.S.");
assert.equal(data.get("AK", 2000).amount, 774375 * model.scale);
assert.equal(data.get("AK", 2001).amount, 2000000 * model.scale);
assert.equal(data.get("CA", 2026).pool, 1170974);
assert.throws(() => model.parse(csv.trim().split("\n").slice(0, -1).join("\n")));
console.log(
  "Checked annual totals, formulas, pool receipts and rankings for all",
  lines.length,
  "years.",
);
