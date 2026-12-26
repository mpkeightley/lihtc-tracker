(function () {
  "use strict";

  // ---------------------------------------------------------------------
  // debounce (moved here from filters.js/results-list.js, which were
  // byte-identical to each other, and map.js, whose own simpler copy took
  // no arguments/this -- this version is a strict superset: it forwards
  // `arguments`/`this` through to `fn`, which behaves identically to
  // map.js's old copy for map.js's own no-args call sites).
  // ---------------------------------------------------------------------

  function debounce(fn, waitMs) {
    var timer = null;
    return function () {
      var args = arguments;
      var ctx = this;
      clearTimeout(timer);
      timer = setTimeout(function () {
        fn.apply(ctx, args);
      }, waitMs);
    };
  }

  // ---------------------------------------------------------------------
  // isNarrowViewport / NARROW_VIEWPORT_MEDIA_QUERY (moved here from
  // filters.js/results-list.js, which both defined the exact same constant
  // and function).
  // ---------------------------------------------------------------------

  var NARROW_VIEWPORT_MEDIA_QUERY = "(max-width: 600px)";

  function isNarrowViewport() {
    return window.matchMedia(NARROW_VIEWPORT_MEDIA_QUERY).matches;
  }

  // ---------------------------------------------------------------------
  // formatCount (new -- consolidates the repeated
  // `n.toLocaleString() + " " + (n === 1 ? singular : plural)` pattern
  // previously inlined separately in choropleth.js, filters.js (x2),
  // csv-export.js, and results-list.js).
  // ---------------------------------------------------------------------

  // Sum each measure independently. Only an explicit zero counts as observed.
  function emptyUnitCounts() {
    return {propertyCount: 0, unitTotal: 0, totalKnown: 0, liUnitTotal: 0, liKnown: 0};
  }

  function addUnitCounts(counts, p) {
    counts.propertyCount++;
    if (p.adjustedUnits != null) {
      counts.unitTotal += p.adjustedUnits;
      counts.totalKnown++;
    }
    if (p.liUnits != null) {
      counts.liUnitTotal += p.liUnits;
      counts.liKnown++;
    }
    return counts;
  }

  function unitMeasures(counts) {
    function line(sum, known, label, key) {
      var missing = counts.propertyCount - known;
      return {
        key: key,
        known: known,
        value: counts.propertyCount && !known ? "Unavailable" : sum.toLocaleString(),
        label: label,
        missing: missing ? "Unit count unknown for " + formatCount(missing, "property", "properties") : "",
      };
    }
    return [
      line(counts.unitTotal, counts.totalKnown, "HUD-adjusted total units", "total"),
      line(counts.liUnitTotal, counts.liKnown, "reported low-income units", "low-income"),
    ];
  }

  function formatCount(n, singular, plural) {
    return n.toLocaleString() + " " + (n === 1 ? singular : plural);
  }

  // ---------------------------------------------------------------------
  // fetchJson (moved here from map.js; data-notes.js's own inline
  // reimplementation now uses this same copy instead).
  // ---------------------------------------------------------------------

  /**
   * fetch() a URL and parse it as JSON, turning a non-2xx HTTP status into
   * a rejected promise with a useful message -- plain fetch() only rejects
   * on a network-level failure (e.g. DNS/offline), NOT on a 404 or 500, so
   * without this a missing data file would resolve "successfully" with an
   * HTML error page that then fails to parse as JSON with a confusing
   * error instead.
   */
  function fetchJson(url) {
    return fetch(url).then(function (response) {
      if (!response.ok) {
        throw new Error(
          url + " responded with HTTP " + response.status
        );
      }
      return response.json();
    });
  }

  window.LihtcUtils = {
    debounce: debounce,
    isNarrowViewport: isNarrowViewport,
    NARROW_VIEWPORT_MEDIA_QUERY: NARROW_VIEWPORT_MEDIA_QUERY,
    emptyUnitCounts: emptyUnitCounts,
    addUnitCounts: addUnitCounts,
    unitMeasures: unitMeasures,
    formatCount: formatCount,
    fetchJson: fetchJson,
  };
})();
