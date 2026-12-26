/*
 * Download the same selection shown in the summary. A visitor may narrow
 * that set to the current map bounds without changing any other filters.
 * This choice starts unchecked on each visit, independent of saved columns.
 */

(function () {
  "use strict";

  var btn = document.getElementById("csv-export-btn");
  var columnsToggleBtn = document.getElementById("csv-columns-toggle-btn");
  var columnsPanel = document.getElementById("csv-columns-panel");
  var columnsGroup = document.getElementById("csv-columns-group");
  var exportMessage = document.getElementById("csv-export-message");

  var meta = null;

  var mapOnly = document.getElementById("csv-map-only");
  var lastCombined = [];
  var currentFilterState = null;
  var currentSet = [];

  function computeExportSet() {
    if (!mapOnly.checked || !currentFilterState) return lastCombined;
    // Use exact map bounds, without the padding used for drawing nearby pins.
    var bounds = window.LihtcMap.getBounds();
    if (!bounds) return [];
    return lastCombined.filter(function (p) {
      return p.lat != null && p.lon != null && bounds.contains(L.latLng(p.lat, p.lon));
    });
  }

  function refresh() {
    currentSet = computeExportSet();
    updateButtonLabel();
  }

  function updateButtonLabel() {
    var n = currentSet.length;
    btn.textContent = "Download CSV (" + window.LihtcUtils.formatCount(n, "property", "properties") + ")";
    // An empty result is valid. A file with no columns is not.
    var noVariables = selectedColumnKeys().length === 0;
    mapOnly.disabled = !meta || !currentFilterState;
    btn.disabled = mapOnly.disabled || noVariables;
    exportMessage.hidden = !meta || !noVariables;
    columnsToggleBtn.disabled = !meta;
  }


  var COLUMN_GROUPS = [
    { id: "id", label: "Property ID", keys: ["id"] },
    { id: "name", label: "Project Name", keys: ["name"] },
    { id: "address", label: "Address", keys: ["address"] },
    { id: "city", label: "City", keys: ["city"] },
    { id: "state", label: "State", keys: ["state"] },
    { id: "county", label: "County", keys: ["county"] },
    { id: "district", label: "Congressional District", keys: ["district"] },
    { id: "tract", label: "Census Tract", keys: ["tract"] },
    { id: "lat", label: "Latitude", keys: ["lat"] },
    { id: "lon", label: "Longitude", keys: ["lon"] },
    { id: "units", label: "Total units (reported and adjusted)", keys: ["units", "adjustedUnits"] },
    { id: "liUnits", label: "Low-income units (reported and adjusted)", keys: ["liUnits", "adjustedLiUnits"] },
    { id: "yrPis", label: "Year Placed in Service (+ Unknown flag)", keys: ["yrPis", "yrPisUnknown"] },
    { id: "yrAlloc", label: "Year Allocated (+ Unknown flag)", keys: ["yrAlloc", "yrAllocUnknown"] },
    { id: "credit", label: "Credit Type", keys: ["credit"] },
    { id: "constructionType", label: "Construction Type", keys: ["constructionType"] },
    { id: "locationApproximate", label: "Approximate Location", keys: ["locationApproximate"] },
    { id: "nearMiss", label: "Boundary Near-Miss", keys: ["nearMiss"] },
    { id: "locationReview", label: "Location review and original HUD details",
      keys: ["locationStatus", "locationReason", "locationSource", "locationReviewed", "hudLat", "hudLon", "hudState", "hudAddress", "hudCity", "hudZip"] },
  ];

  var COLUMNS_STORAGE_KEY = "lihtc:csvColumns";

  /** The set of COLUMN_GROUPS `id`s currently checked -- persisted to
   * localStorage so a visitor's column choice survives a reload. Falls back
   * to "every group checked" both on first visit and if localStorage is
   * unavailable/corrupt (private browsing, a hand-edited value, etc.) --
   * never silently exports fewer columns than the visitor can see checked
   * for reasons they can't tell from the UI. */
  function loadSelectedGroupIds() {
    try {
      var raw = window.localStorage.getItem(COLUMNS_STORAGE_KEY);
      if (!raw) {
        return null;
      }
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) {
        return null;
      }
      var validIds = COLUMN_GROUPS.map(function (g) {
        return g.id;
      });
      var idSet = {};
      parsed.forEach(function (id) {
        if (validIds.indexOf(id) !== -1) {
          idSet[id] = true;
        }
      });
      return idSet;
    } catch (e) {
      return null;
    }
  }

  function saveSelectedGroupIds() {
    try {
      var ids = COLUMN_GROUPS.filter(function (g) {
        return selectedGroupIds[g.id];
      }).map(function (g) {
        return g.id;
      });
      window.localStorage.setItem(COLUMNS_STORAGE_KEY, JSON.stringify(ids));
    } catch (e) {
      // Defensive only -- a visitor with localStorage disabled/full just
      // doesn't get their selection remembered across reloads; the picker
      // itself keeps working for the rest of this page view either way.
    }
  }

  var storedGroupIds = loadSelectedGroupIds();
  var selectedGroupIds = {};
  COLUMN_GROUPS.forEach(function (g) {
    selectedGroupIds[g.id] = storedGroupIds ? !!storedGroupIds[g.id] : true;
  });

  /** The flat list of CSV_COLUMNS keys for the currently-checked groups, in
   * COLUMN_GROUPS' own order -- recomputed at build/panel-render time
   * rather than cached, since it only changes on a checkbox click. */
  function selectedColumnKeys() {
    var keys = [];
    COLUMN_GROUPS.forEach(function (g) {
      if (selectedGroupIds[g.id]) {
        keys = keys.concat(g.keys);
      }
    });
    return keys;
  }

  // ---------------------------------------------------------------------
  // Column picker panel (build + toggle)
  // ---------------------------------------------------------------------

  function buildColumnsPanel() {
    var actions = document.createElement("div");
    actions.className = "csv-columns-panel-actions";

    var allBtn = document.createElement("button");
    allBtn.type = "button";
    allBtn.textContent = "All";
    allBtn.addEventListener("click", function () {
      COLUMN_GROUPS.forEach(function (g) {
        selectedGroupIds[g.id] = true;
      });
      syncCheckboxes();
      saveSelectedGroupIds();
      refresh();
    });

    var noneBtn = document.createElement("button");
    noneBtn.type = "button";
    noneBtn.textContent = "None";
    noneBtn.addEventListener("click", function () {
      COLUMN_GROUPS.forEach(function (g) {
        selectedGroupIds[g.id] = false;
      });
      syncCheckboxes();
      saveSelectedGroupIds();
      refresh();
    });

    actions.appendChild(allBtn);
    actions.appendChild(noneBtn);
    columnsPanel.appendChild(actions);

    COLUMN_GROUPS.forEach(function (g) {
      var row = document.createElement("label");
      row.className = "csv-column-option";

      var checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = selectedGroupIds[g.id];
      checkbox.dataset.columnGroupId = g.id;
      checkbox.addEventListener("change", function () {
        selectedGroupIds[g.id] = checkbox.checked;
        saveSelectedGroupIds();
        refresh();
      });

      row.appendChild(checkbox);
      row.appendChild(document.createTextNode(g.label));
      columnsPanel.appendChild(row);
    });
  }

  function syncCheckboxes() {
    var checkboxes = columnsPanel.querySelectorAll("input[type=checkbox]");
    for (var i = 0; i < checkboxes.length; i++) {
      checkboxes[i].checked = selectedGroupIds[checkboxes[i].dataset.columnGroupId];
    }
  }

  function openColumnsPanel() {
    columnsPanel.hidden = false;
    columnsToggleBtn.setAttribute("aria-expanded", "true");
  }

  function closeColumnsPanel() {
    columnsPanel.hidden = true;
    columnsToggleBtn.setAttribute("aria-expanded", "false");
  }

  columnsToggleBtn.addEventListener("click", function () {
    if (columnsPanel.hidden) {
      openColumnsPanel();
    } else {
      closeColumnsPanel();
    }
  });

  // Dismiss on an outside click/tap, same convention as #place-suggestions
  // (filters.js) -- a dropdown that only closes via its own toggle button
  // or Escape would surprise a visitor clicking elsewhere on the page.
  document.addEventListener("click", function (e) {
    if (!columnsPanel.hidden && !columnsGroup.contains(e.target)) {
      closeColumnsPanel();
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !columnsPanel.hidden) {
      closeColumnsPanel();
      columnsToggleBtn.focus();
    }
  });

  buildColumnsPanel();

  /** Quote a CSV field only when it needs it (contains a comma, quote, or
   * newline), doubling any internal quotes -- the standard RFC 4180 rule. */
  function csvEscape(value) {
    var s = value == null ? "" : String(value);
    if (/[",\n\r]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function selectionLabel() {
    return currentFilterState.placeKey ? currentFilterState.placeLabel : "Nationwide";
  }


  function buildCsv() {
    var lines = [];

    lines.push("# LIHTC Tracker property export");
    lines.push("# Selection: " + selectionLabel());
    lines.push("# Export area: " + (mapOnly.checked ? "Current map view only" : "Full selection"));
    lines.push("# Properties in this export: " + currentSet.length);
    lines.push(
      "# HUD data release source: " + (meta && meta.hudSourceUrl ? meta.hudSourceUrl : "unknown")
    );
    // Report the actual filter settings, even when the chosen columns omit
    // year and credit or no properties match. The full year range is unfiltered.
    var filters = currentFilterState;
    var yearFilter = "Unrestricted";
    if (filters && (filters.yearMin !== meta.minYrPis || filters.yearMax !== meta.maxYrPis)) {
      yearFilter = filters.yearMin === filters.yearMax
        ? String(filters.yearMin)
        : filters.yearMin + "-" + filters.yearMax;
    }
    // All four named types still exclude properties with unrecorded credit.
    var credits = filters && filters.credits;
    lines.push("# Dataset placed-in-service years: " + meta.minYrPis + "-" + meta.maxYrPis);
    lines.push("# Placed-in-service year filter: " + yearFilter);
    lines.push("# Credit type filter: " + (credits && credits.length ? credits.join(" | ") : "Unrestricted"));
    lines.push("# Data generated: " + (meta && meta.generatedAt ? meta.generatedAt : "unknown"));
    lines.push(
      "# Full data-quality notes: see this site's data-notes.html page " +
        "before citing these numbers -- some properties are excluded or " +
        "approximately located; see that page for details."
    );
    lines.push("# lat and lon are map positions. Blank coordinates mean no pin. Review fields and original HUD location fields apply only to reviewed records.");
    lines.push("# Total units: units = reported (N_UNITS). adjustedUnits = HUD-adjusted (N_UNITSR, tracker default).");
    lines.push("# Low-income units: liUnits = reported (LI_UNITS, tracker default). adjustedLiUnits = HUD-adjusted (LI_UNITR).");
    lines.push("# Blank counts are unknown. Do not divide the two defaults to estimate a low-income share.");
    lines.push("#");
    var columns = selectedColumnKeys();
    lines.push(columns.join(","));

    currentSet.forEach(function (p) {
      var row = columns.map(function (key) {
        return csvEscape(p[key]);
      });
      lines.push(row.join(","));
    });

    // CRLF line endings: the traditional, most broadly-compatible choice
    // for a CSV file that a non-technical user will likely open directly
    // in Excel rather than in a text editor.
    return lines.join("\r\n");
  }

  function downloadCsv() {
    var csv = buildCsv();
    var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    var url = URL.createObjectURL(blob);

    var stamp = new Date().toISOString().slice(0, 10);
    var placeSlug = selectionLabel()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/(^-+|-+$)/g, "");

    if (mapOnly.checked) {
      placeSlug = currentFilterState.placeKey ? placeSlug + "-map-view" : "map-view";
    }
    var a = document.createElement("a");
    a.href = url;
    a.download = "lihtc-properties-" + placeSlug + "-" + stamp + ".csv";
    // Firefox requires the anchor to be in the DOM for .click() to work
    // reliably; removed again immediately after.
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    // Deferred revoke: some browsers need the object URL to survive past
    // the synchronous click()/download-start before it's safe to free.
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
  }

  mapOnly.checked = false;
  mapOnly.addEventListener("change", refresh);
  btn.addEventListener("click", downloadCsv);


  window.addEventListener("lihtc:dataloaded", function (e) {
    meta = e.detail.meta;
    refresh();
  });

  window.addEventListener("lihtc:filterschange", function (e) {
    lastCombined = e.detail.combined;
    currentFilterState = e.detail.state;
    refresh();
  });

  window.addEventListener("lihtc:moveend", function () {
    if (mapOnly.checked) refresh();
  });
})();
