(function () {
  "use strict";

  // ---------------------------------------------------------------------
  // Constants
  // ---------------------------------------------------------------------

  var VALID_CREDITS = ["9%", "4%", "Both", "TCEP"];

  // Cap on how many place-search matches are rendered per keystroke. 53k+
  // records collapse to under 4,000 distinct places (states + counties +
  // districts combined) even before a query narrows that further, so this
  // is purely a "don't show a scroll-forever dropdown" UX cap, not a
  // performance necessity.
  var MAX_SUGGESTIONS = 20;

  var SEARCH_DEBOUNCE_MS = 200;
  var YEAR_DEBOUNCE_MS = 300;

  // ---------------------------------------------------------------------
  // DOM references (grabbed once; this script loads at the end of <body>,
  // same convention as map.js/choropleth.js).
  // ---------------------------------------------------------------------

  var filtersToggleBtn = document.getElementById("filters-toggle-btn");
  var filterControlsEl = document.getElementById("filter-controls");

  var searchInput = document.getElementById("place-search-input");
  var mapTipSearch = document.getElementById("map-tip-search");
  var clearBtn = document.getElementById("place-clear-btn");
  var suggestionsEl = document.getElementById("place-suggestions");
  var searchTimer;

  var yearMinInput = document.getElementById("year-min-input");
  var yearMaxInput = document.getElementById("year-max-input");

  var creditFieldset = document.getElementById("credit-filter-group");
  var creditCheckboxes = Array.prototype.slice.call(
    document.querySelectorAll(".credit-checkbox")
  );

  var resetBtn = document.getElementById("filters-reset-btn");

  var summaryPlaceEl = document.getElementById("selection-summary-place");
  var summaryCountsEl = document.getElementById("selection-summary-counts");
  var summaryFiltersEl = document.getElementById("selection-summary-filters");

  var fallbackNoticeEl = document.getElementById("fallback-notice");
  var fallbackNoticeTextEl = document.getElementById("fallback-notice-text");
  var fallbackNoticeDismissBtn = document.getElementById(
    "fallback-notice-dismiss-btn"
  );

  var placeSearchGroup = document.getElementById("place-search-group");

  var detailPanelEl = document.getElementById("detail-panel");

  // ---------------------------------------------------------------------
  // Module state
  // ---------------------------------------------------------------------

  // Set once by onDataLoaded(); everything below is inert until then (all
  // the controls above start `disabled` in the raw HTML for exactly this
  // reason -- see index.html's comment on the filter bar).
  var allProperties = null;
  var meta = null;
  var placeIndex = null; // { list: [...], byKey: {...} } -- see buildPlaceIndex()

  var state = {
    placeKey: null,
    placeLabel: "Nationwide",
    yearMin: null, // filled in from meta.minYrPis once data loads
    yearMax: null, // filled in from meta.maxYrPis once data loads
    credits: [],
  };

  var combinedFiltered = [];
  var yearCreditFiltered = [];

  // Place-search dropdown state.
  var currentSuggestions = [];
  var activeSuggestionIndex = -1;

  var filtersExpanded = false;

  // debounce and isNarrowViewport/NARROW_VIEWPORT_MEDIA_QUERY now live in
  // utils.js (window.LihtcUtils) -- shared verbatim with results-list.js
  // (which had a byte-identical copy of both) instead of a third local copy
  // here.


  function buildPlaceIndex(properties, stateNames) {
    var statesSeen = {};
    var countiesSeen = {}; // "ST|County Name" -> {state, county}
    var districtsSeen = {};

    for (var i = 0; i < properties.length; i++) {
      var p = properties[i];
      if (p.state) {
        statesSeen[p.state] = true;
      }
      if (p.state && p.county) {
        // "|" is just a scratch-map key separator (never shown to the
        // user, never used as the real placeKey -- that's built from
        // c.state/c.county separately below), picked because neither a
        // 2-letter state code nor a county name can contain it.
        countiesSeen[p.state + "|" + p.county] = {
          state: p.state,
          county: p.county,
        };
      }
      if (p.district) {
        districtsSeen[p.district] = true;
      }
    }

    var list = [];
    var byKey = {};

    function addEntry(entry) {
      list.push(entry);
      byKey[entry.key] = entry;
    }

    Object.keys(statesSeen)
      .sort()
      .forEach(function (abbr) {
        var name = stateNames[abbr] || abbr;
        addEntry({
          key: "state:" + abbr,
          type: "state",
          label: name,
          searchText: (name + " " + abbr).toLowerCase(),
        });
      });

    Object.keys(countiesSeen)
      .sort()
      .forEach(function (compoundKey) {
        var c = countiesSeen[compoundKey];
        var stateName = stateNames[c.state] || c.state;
        addEntry({
          key: "county:" + c.state + ":" + c.county,
          type: "county",
          label: c.county + ", " + c.state,
          searchText: (c.county + " " + c.state + " " + stateName).toLowerCase(),
        });
      });

    Object.keys(districtsSeen)
      .sort()
      .forEach(function (d) {
        addEntry({
          key: "district:" + d,
          type: "district",
          label: d,
          searchText: d.toLowerCase(),
        });
      });

    return { list: list, byKey: byKey };
  }

  /**
   * Parse a placeKey string ("state:CA", "county:OH:Jefferson County",
   * "district:TX-18") into whether property `p` belongs to it. Slice-based
   * (not split-based) so a hypothetical colon inside a county name can
   * never corrupt the parse -- everything after the second colon is taken
   * as the county name verbatim, however many colons it contains.
   */
  function matchesPlace(p, placeKey) {
    if (!placeKey) {
      return true; // no place selected -- nationwide, nothing to narrow.
    }
    var firstColon = placeKey.indexOf(":");
    var type = placeKey.slice(0, firstColon);
    var rest = placeKey.slice(firstColon + 1);

    if (type === "state") {
      return p.state === rest;
    }
    if (type === "district") {
      return p.district === rest;
    }
    if (type === "county") {
      var secondColon = rest.indexOf(":");
      var st = rest.slice(0, secondColon);
      var countyName = rest.slice(secondColon + 1);
      return p.state === st && p.county === countyName;
    }
    return false; // unrecognized key shape -- treat as "matches nothing"
  }


  function searchPlaces(query) {
    var q = query.trim().toLowerCase();
    if (!q) {
      return [];
    }

    var scored = [];
    var list = placeIndex.list;
    for (var i = 0; i < list.length; i++) {
      var entry = list[i];
      var labelLower = entry.label.toLowerCase();
      var score = -1;
      if (labelLower.indexOf(q) === 0) {
        score = 0;
      } else if (labelLower.indexOf(q) !== -1) {
        score = 1;
      } else if (entry.searchText.indexOf(q) !== -1) {
        score = 2;
      }
      if (score !== -1) {
        scored.push({ entry: entry, score: score });
      }
    }

    scored.sort(function (a, b) {
      if (a.score !== b.score) {
        return a.score - b.score;
      }
      return a.entry.label.localeCompare(b.entry.label);
    });

    return scored.slice(0, MAX_SUGGESTIONS).map(function (s) {
      return s.entry;
    });
  }


  function applyFilters(properties, filterState, metaObj) {
    var yearIsDefault =
      filterState.yearMin === metaObj.minYrPis &&
      filterState.yearMax === metaObj.maxYrPis;
    var placeKey = filterState.placeKey;
    var yearMin = filterState.yearMin;
    var yearMax = filterState.yearMax;
    var credits = filterState.credits;

    return properties.filter(function (p) {
      if (!matchesPlace(p, placeKey)) {
        return false;
      }
      if (!yearIsDefault) {
        if (p.yrPis == null || p.yrPis < yearMin || p.yrPis > yearMax) {
          return false;
        }
      }
      if (credits.length > 0 && credits.indexOf(p.credit) === -1) {
        return false;
      }
      return true;
    });
  }

  // ---------------------------------------------------------------------
  // Recompute pipeline: state -> two filtered arrays -> map + choropleth +
  // summary + URL + "lihtc:filterschange". The one function every UI
  // handler below ultimately calls.
  // ---------------------------------------------------------------------

  function recompute() {
    if (!allProperties) {
      return; // Data hasn't loaded yet -- nothing to filter (see the
      // `disabled` attributes on every control, which should make this
      // unreachable in practice; kept as a defensive guard, not load-
      // bearing logic).
    }
    combinedFiltered = applyFilters(allProperties, state, meta);
    yearCreditFiltered = applyFilters(
      allProperties,
      { placeKey: null, yearMin: state.yearMin, yearMax: state.yearMax, credits: state.credits },
      meta
    );

    window.LihtcMap.setFilteredProperties(combinedFiltered);
    window.LihtcChoropleth.applyPropertyFilter(yearCreditFiltered);
    renderSummary(combinedFiltered);
    writeUrlState();

    // results-list.js and csv-export.js both listen for this rather than
    // this file calling into either of them by name -- same "dispatch an
    // event, let anyone listen" pattern map.js's own "lihtc:dataloaded"
    // established, which keeps this file from needing to know either of
    // those two modules exist at all.
    window.dispatchEvent(
      new CustomEvent("lihtc:filterschange", {
        detail: {
          combined: combinedFiltered,
          yearCredit: yearCreditFiltered,
          state: currentStateSnapshot(),
        },
      })
    );
  }

  /** A plain-object copy of `state` -- handed out via the public API and
   * the "lihtc:filterschange" event detail so a listener can't accidentally
   * mutate this file's own source of truth by holding a reference to it. */
  function currentStateSnapshot() {
    return {
      placeKey: state.placeKey,
      placeLabel: state.placeLabel,
      yearMin: state.yearMin,
      yearMax: state.yearMax,
      credits: state.credits.slice(),
    };
  }

  /**
   * Pan/zoom the map to frame the CURRENT place selection -- deliberately
   * a separate step from recompute() above, and called only from the four
   * places `state.placeKey` itself actually changes (selectPlace,
   * clearPlace, resetAll, restoreFromUrl), never from the year-range or
   * credit-type handlers. Re-fitting the viewport on every year/credit
   * tweak (which can fire multiple times a second while dragging/typing)
   * would fight the user's own pan/zoom for no benefit -- narrowing a
   * year range shouldn't relocate the map, only change which points on it
   * are visible (setFilteredProperties() in recompute() already does
   * that).
   *
   * Uses the place alone (every property matching `placeKey`, ignoring
   * any active year/credit narrowing) rather than the narrower
   * `combinedFiltered` array recompute() just computed -- framing the
   * whole place's geographic footprint is more stable and predictable than
   * framing whatever handful of points happen to survive today's
   * year/credit filters, which could otherwise leave the view zoomed into
   * one corner of a state for a reason that has nothing to do with
   * geography.
   */
  function fitMapToPlace() {
    if (!state.placeKey) {
      window.LihtcMap.resetView();
      return;
    }
    var placeOnly = allProperties.filter(function (p) {
      return matchesPlace(p, state.placeKey);
    });
    window.LihtcMap.fitToProperties(placeOnly);
  }

  function unitExplanation(measure, count) {
    if (!count) return "No properties match the current filters.";
    var missing = count - measure.known;
    var properties = function (n) {
      return window.LihtcUtils.formatCount(n, "property", "properties");
    };
    var total = measure.key === "total";
    var units = total ? "apartments" : "low-income apartments";
    var label = total ? "The HUD-adjusted unit total" : "The low-income unit total";
    if (!missing) return label + " includes every selected property.";
    if (!measure.known) {
      return "The number of " + units + " is unknown for " +
        (count === 1 ? "the selected property" : count === 2 ? "both properties" : "all " + properties(count)) +
        ". The unit total is unavailable.";
    }
    return "The map counts all " + properties(count) + ". " + label + " covers " +
      measure.known.toLocaleString() + " of them. The number of " + units + " at the " +
      (missing === 1 ? "remaining property" : "remaining " + properties(missing)) +
      " is unknown." + (total ? "" : " A reported zero is a known count.");
  }

  // Hover or focus for a quick explanation. A click or tap keeps it open.
  var openUnitNote = null;
  function closeUnitNote() {
    if (!openUnitNote) return;
    openUnitNote.note.hidden = true;
    openUnitNote.button.setAttribute("aria-expanded", "false");
    openUnitNote = null;
  }

  document.addEventListener("pointerdown", function (event) {
    if (openUnitNote && !openUnitNote.group.contains(event.target)) closeUnitNote();
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeUnitNote();
  });

  function addUnitHelp(group, heading, measure, count) {
    var note = document.createElement("span");
    note.id = "unit-note-" + measure.key;
    note.className = "unit-note";
    note.hidden = true;
    note.setAttribute("role", "tooltip");
    note.textContent = unitExplanation(measure, count);
    group.appendChild(note);

    var button = document.createElement("button");
    button.type = "button";
    button.className = "unit-help";
    button.textContent = "i";
    button.setAttribute("aria-label", "About " + measure.label);
    button.setAttribute("aria-describedby", note.id);
    button.setAttribute("aria-expanded", "false");
    heading.appendChild(button);

    function show(pinned) {
      closeUnitNote();
      openUnitNote = {group: group, button: button, note: note, pinned: pinned};
      note.hidden = false;
      button.setAttribute("aria-expanded", "true");
    }
    button.addEventListener("pointerenter", function (event) {
      if (event.pointerType === "mouse" && note.hidden) show(false);
    });
    button.addEventListener("focus", function () {
      if (note.hidden) show(false);
    });
    button.addEventListener("click", function () {
      if (!note.hidden && openUnitNote.pinned) closeUnitNote();
      else show(true);
    });
    button.addEventListener("blur", function () {
      if (!note.hidden) closeUnitNote();
    });
    group.addEventListener("pointerleave", function () {
      if (!note.hidden && !openUnitNote.pinned && !button.matches(":focus-visible")) closeUnitNote();
    });
  }


  function renderSummary(filtered) {
    var utils = window.LihtcUtils;
    var totals = filtered.reduce(utils.addUnitCounts, utils.emptyUnitCounts());
    summaryPlaceEl.textContent = state.placeLabel;
    document.getElementById("selection-property-count").textContent =
      utils.formatCount(totals.propertyCount, "property", "properties");
    closeUnitNote();
    summaryCountsEl.replaceChildren();
    utils.unitMeasures(totals).forEach(function (measure) {
      var group = document.createElement("span");
      group.className = "unit-measure";
      var heading = document.createElement("span");
      heading.className = "unit-value";
      var number = document.createElement("strong");
      number.textContent = measure.value;
      heading.appendChild(number);
      group.append(heading, " " + measure.label);
      if (measure.missing) {
        var note = document.createElement("small");
        note.textContent = measure.missing;
        group.appendChild(note);
      }
      addUnitHelp(group, heading, measure, totals.propertyCount);
      summaryCountsEl.appendChild(group);
    });
    summaryFiltersEl.textContent = describeActiveFilters();
  }

  /** Human-readable "Filtered by ..." trailer for the summary line, empty
   * when no year/credit narrowing is active (place alone isn't described
   * here -- it's already shown via summaryPlaceEl). */
  function describeActiveFilters() {
    var parts = [];
    if (state.yearMin !== meta.minYrPis || state.yearMax !== meta.maxYrPis) {
      parts.push(
        "placed in service " + state.yearMin + "–" + state.yearMax
      );
    }
    if (state.credits.length > 0) {
      parts.push("credit type: " + state.credits.join(", "));
    }
    return parts.length ? "Filtered by " + parts.join("; ") + "." : "";
  }


  function expandFilters() {
    if (filtersExpanded) {
      return;
    }
    filtersExpanded = true;
    filterControlsEl.hidden = false;
    filtersToggleBtn.setAttribute("aria-expanded", "true");
  }

  function collapseFilters() {
    if (!filtersExpanded) {
      return;
    }
    filtersExpanded = false;
    hideSuggestions();
    filterControlsEl.hidden = true;
    filtersToggleBtn.setAttribute("aria-expanded", "false");
  }

  function closeFiltersAndReturnFocus() {
    collapseFilters();
    filtersToggleBtn.focus({ preventScroll: true });
  }

  document.getElementById("filters-close-btn").addEventListener("click", closeFiltersAndReturnFocus);
  function handleFilterEscape(event) {
    if (event.key !== "Escape" || !filtersExpanded || event.isComposing || event.repeat) return;
    event.preventDefault();
    if (!suggestionsEl.hidden) {
      hideSuggestions();
      return;
    }
    closeFiltersAndReturnFocus();
  }
  filterControlsEl.addEventListener("keydown", handleFilterEscape);
  filtersToggleBtn.addEventListener("keydown", handleFilterEscape);

  mapTipSearch.addEventListener("click", function () {
    expandFilters();
    searchInput.focus();
  });

  filtersToggleBtn.addEventListener("click", function () {
    if (filtersExpanded) {
      collapseFilters();
    } else {
      expandFilters();
    }
  });


  function writeUrlState() {
    window.LihtcUrlState.write({
      placeKey: state.placeKey,
      yearMin: state.yearMin === meta.minYrPis ? null : state.yearMin,
      yearMax: state.yearMax === meta.maxYrPis ? null : state.yearMax,
      credits: state.credits,
      viewport: window.LihtcMap.getViewState(),
      shadeBy: window.LihtcChoropleth.getShadeBy(),
    });
  }


  function restoreFromUrl() {
    var url = window.LihtcUrlState.read();

    if (url.placeKey) {
      var found = placeIndex.byKey[url.placeKey];
      if (found) {
        state.placeKey = found.key;
        state.placeLabel = found.label;
      } else {
        state.placeKey = null;
        state.placeLabel = "Nationwide";
        showFallbackNotice(url.placeKey);
      }
    }

    var min =
      url.yearMin != null ? url.yearMin : meta.minYrPis;
    var max =
      url.yearMax != null ? url.yearMax : meta.maxYrPis;
    min = clampYear(min);
    max = clampYear(max);
    if (min > max) {
      var tmp = min;
      min = max;
      max = tmp;
    }
    state.yearMin = min;
    state.yearMax = max;

    state.credits = url.credits.filter(function (c) {
      return VALID_CREDITS.indexOf(c) !== -1;
    });

    // Sync every control to match the restored state -- see
    // syncControlsToState() -- before doing anything that reads the map
    // container's size (fitMapToPlace()/setViewState(), below).
    syncControlsToState();

    if (url.shadeBy) {
      window.LihtcChoropleth.setShadeBy(url.shadeBy);
    }

    recompute();

    if (url.viewport && !state.placeKey) {
      window.LihtcMap.setViewState(
        url.viewport.lat,
        url.viewport.lng,
        url.viewport.zoom
      );
    } else {
      fitMapToPlace();
    }
  }

  function clampYear(n) {
    if (typeof n !== "number" || isNaN(n)) {
      return meta.minYrPis;
    }
    if (n < meta.minYrPis) return meta.minYrPis;
    if (n > meta.maxYrPis) return meta.maxYrPis;
    return n;
  }

  /** Push `state`'s current values into every input control's displayed
   * value, without triggering any of their own change handlers (this is
   * only ever called right before an explicit recompute() call, so there's
   * no need for the controls' own handlers to also fire). */
  function syncControlsToState() {
    searchInput.value = state.placeKey ? state.placeLabel : "";
    updateClearButtonVisibility();

    yearMinInput.value = state.yearMin;
    yearMaxInput.value = state.yearMax;

    creditCheckboxes.forEach(function (cb) {
      cb.checked = state.credits.indexOf(cb.value) !== -1;
    });
  }


  /** Turn a raw (invalid) placeKey back into a human description for the
   * notice text -- e.g. "the state \"ZZ\"" rather than echoing the raw
   * "state:ZZ" key, which would mean nothing to a non-technical visitor. */
  function describeRawPlaceKey(key) {
    var firstColon = key.indexOf(":");
    if (firstColon === -1) {
      return '"' + key + '"';
    }
    var type = key.slice(0, firstColon);
    var rest = key.slice(firstColon + 1);
    if (type === "state") {
      return 'the state "' + rest + '"';
    }
    if (type === "district") {
      return 'the district "' + rest + '"';
    }
    if (type === "county") {
      var secondColon = rest.indexOf(":");
      if (secondColon !== -1) {
        return (
          '"' + rest.slice(secondColon + 1) + ", " + rest.slice(0, secondColon) + '"'
        );
      }
    }
    return '"' + key + '"';
  }

  function showFallbackNotice(rawKey) {
    fallbackNoticeTextEl.textContent =
      "The link you opened named " +
      describeRawPlaceKey(rawKey) +
      ", which doesn't match any place in the currently loaded data. " +
      "Showing the nationwide view instead.";
    fallbackNoticeEl.hidden = false;
  }

  function hideFallbackNotice() {
    fallbackNoticeEl.hidden = true;
  }

  fallbackNoticeDismissBtn.addEventListener("click", hideFallbackNotice);


  function updateClearButtonVisibility() {
    clearBtn.hidden = searchInput.value.length === 0;
  }

  function hideSuggestions() {
    clearTimeout(searchTimer);
    searchInput.setAttribute("aria-expanded", "false");
    searchInput.removeAttribute("aria-activedescendant");
    suggestionsEl.hidden = true;
    suggestionsEl.innerHTML = "";
    currentSuggestions = [];
    activeSuggestionIndex = -1;
  }

  function typeSuffix(type) {
    if (type === "state") return " (state)";
    if (type === "district") return " (district)";
    return ""; // county labels already spell out ", ST" -- no suffix needed
  }

  function renderSuggestions(matches) {
    searchInput.removeAttribute("aria-activedescendant");
    searchInput.setAttribute("aria-expanded", "true");
    currentSuggestions = matches;
    activeSuggestionIndex = -1;
    suggestionsEl.innerHTML = "";

    if (matches.length === 0) {
      var empty = document.createElement("li");
      empty.className = "place-suggestion-empty";
      empty.setAttribute("role", "option");
      empty.setAttribute("aria-disabled", "true");
      empty.textContent = "No matching places found.";
      suggestionsEl.appendChild(empty);
      suggestionsEl.hidden = false;
      return;
    }

    matches.forEach(function (entry, index) {
      var li = document.createElement("li");
      li.className = "place-suggestion";
      li.id = "place-option-" + index;
      li.setAttribute("aria-selected", "false");
      li.setAttribute("role", "option");
      li.setAttribute("data-key", entry.key);
      li.textContent = entry.label + typeSuffix(entry.type);
      li.addEventListener("click", function () {
        selectPlace(entry.key);
      });
      suggestionsEl.appendChild(li);
    });
    suggestionsEl.hidden = false;
  }

  function moveActiveSuggestion(delta) {
    var items = suggestionsEl.querySelectorAll("li.place-suggestion");
    if (items.length === 0) {
      return;
    }
    if (activeSuggestionIndex >= 0 && items[activeSuggestionIndex]) {
      items[activeSuggestionIndex].classList.remove("active");
      items[activeSuggestionIndex].setAttribute("aria-selected", "false");
    }
    activeSuggestionIndex += delta;
    if (activeSuggestionIndex < 0) {
      activeSuggestionIndex = items.length - 1;
    }
    if (activeSuggestionIndex >= items.length) {
      activeSuggestionIndex = 0;
    }
    items[activeSuggestionIndex].classList.add("active");
    items[activeSuggestionIndex].setAttribute("aria-selected", "true");
    searchInput.setAttribute("aria-activedescendant", items[activeSuggestionIndex].id);
    items[activeSuggestionIndex].scrollIntoView({ block: "nearest" });
  }


  function selectPlace(key, skipFit) {
    var entry = placeIndex.byKey[key];
    if (!entry) {
      return;
    }
    state.placeKey = entry.key;
    state.placeLabel = entry.label;
    searchInput.value = entry.label;
    updateClearButtonVisibility();
    hideSuggestions();
    hideFallbackNotice();
    recompute();
    if (!skipFit) {
      fitMapToPlace();
    }
  }

  function clearPlace() {
    state.placeKey = null;
    state.placeLabel = "Nationwide";
    searchInput.value = "";
    updateClearButtonVisibility();
    hideSuggestions();
    recompute();
    fitMapToPlace();
  }

  function handleSearchInput() {
    renderSuggestions(searchPlaces(searchInput.value));
  }

  searchInput.addEventListener("input", function () {
    hideSuggestions();
    updateClearButtonVisibility();
    if (!searchInput.value.trim()) {
      if (state.placeKey !== null) clearPlace();
      return;
    }
    searchTimer = setTimeout(handleSearchInput, SEARCH_DEBOUNCE_MS);
  });

  searchInput.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      moveActiveSuggestion(1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      moveActiveSuggestion(-1);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeSuggestionIndex >= 0 && currentSuggestions[activeSuggestionIndex]) {
        selectPlace(currentSuggestions[activeSuggestionIndex].key);
      } else if (currentSuggestions.length === 1) {
        selectPlace(currentSuggestions[0].key);
      }
    }
  });

  // Snap the search box's text back to the confirmed selection's label on
  // blur if the user typed something new but never actually picked a
  // suggestion (e.g. typed a partial query, then clicked elsewhere) --
  // otherwise the box would be left showing text that doesn't reflect
  // `state.placeKey` at all. The 150ms delay lets a suggestion <li>'s own
  // click handler (which also blurs the input, since the <li> takes focus
  // away) run first and update `state` before this decides whether a
  // snap-back is even still needed.
  searchInput.addEventListener("blur", function () {
    clearTimeout(searchTimer);
    setTimeout(function () {
      // The map tip can return focus before this delayed reset runs.
      if (document.activeElement === searchInput) return;
      hideSuggestions();
      searchInput.value = state.placeKey ? state.placeLabel : "";
      updateClearButtonVisibility();
    }, 150);
  });

  clearBtn.addEventListener("click", function () {
    clearPlace();
    searchInput.focus();
  });

  // Close the suggestion dropdown on any click outside the search group --
  // the blur handler above already covers keyboard-driven focus loss, but
  // a click on, say, the year-range inputs moves focus without necessarily
  // routing through blur's setTimeout in every browser's event-ordering
  // quirks, so this is a second, more general safety net.
  document.addEventListener("click", function (e) {
    if (!placeSearchGroup.contains(e.target)) {
      hideSuggestions();
    }
  });


  function parseYearInput(raw, fallback) {
    var n = parseInt(raw, 10);
    if (isNaN(n)) {
      return fallback;
    }
    return clampYear(n);
  }

  function applyYearInputs() {
    var min = parseYearInput(yearMinInput.value, meta.minYrPis);
    var max = parseYearInput(yearMaxInput.value, meta.maxYrPis);
    if (min > max) {
      // Keep the range coherent regardless of which field the user just
      // edited, rather than silently producing an inverted (empty) range.
      var tmp = min;
      min = max;
      max = tmp;
    }
    state.yearMin = min;
    state.yearMax = max;
    yearMinInput.value = min;
    yearMaxInput.value = max;
    recompute();
  }

  var handleYearChange = window.LihtcUtils.debounce(applyYearInputs, YEAR_DEBOUNCE_MS);
  yearMinInput.addEventListener("input", handleYearChange);
  yearMaxInput.addEventListener("input", handleYearChange);


  creditCheckboxes.forEach(function (cb) {
    cb.addEventListener("change", function () {
      state.credits = creditCheckboxes
        .filter(function (c) {
          return c.checked;
        })
        .map(function (c) {
          return c.value;
        });
      recompute();
    });
  });

  // ---------------------------------------------------------------------
  // Reset
  // ---------------------------------------------------------------------

  resetBtn.addEventListener("click", function () {
    state.placeKey = null;
    state.placeLabel = "Nationwide";
    state.yearMin = meta.minYrPis;
    state.yearMax = meta.maxYrPis;
    state.credits = [];
    hideFallbackNotice();
    syncControlsToState();
    recompute();
    fitMapToPlace();
  });


  window.addEventListener("lihtc:moveend", function () {
    if (meta) {
      // Guard against firing before data has loaded, same defensive
      // reasoning the old view-mode listener this replaces used to apply --
      // a pan/zoom during the loading spinner (unlikely, but not
      // impossible if map tiles are already interactive) shouldn't try to
      // write a URL state this file hasn't finished initializing yet.
      writeUrlState();
    }
  });

  // choropleth.js dispatches this whenever the shade-by control itself
  // changes the shading choice -- see that file's own comment on why a
  // shade-by change needs its own event rather than piggybacking on
  // "lihtc:filterschange"/"lihtc:moveend" (neither of which a shade-by
  // click otherwise triggers).
  window.addEventListener("lihtc:shadebychange", function () {
    if (meta) {
      writeUrlState();
    }
  });


  if (detailPanelEl && window.MutationObserver) {
    new MutationObserver(function () {
      if (detailPanelEl.hidden || !window.LihtcUtils.isNarrowViewport()) {
        return;
      }
      collapseFilters();
      if (window.LihtcResultsList && window.LihtcResultsList.isOpen()) {
        window.LihtcResultsList.close();
      }
    }).observe(detailPanelEl, { attributes: true, attributeFilter: ["hidden"] });
  }


  window.LihtcFilters = {
    getState: currentStateSnapshot,
    getFilteredProperties: function () {
      return combinedFiltered;
    },
    getYearCreditFilteredProperties: function () {
      return yearCreditFiltered;
    },
    matchesPlace: matchesPlace,
    collapse: collapseFilters,
    selectPlace: function (key) {
      if (placeIndex && placeIndex.byKey[key]) {
        selectPlace(key, true);
      }
    },
  };

  // ---------------------------------------------------------------------
  // Startup: wait for map.js's initial fetch to resolve.
  // ---------------------------------------------------------------------

  /**
   * {2-letter code -> full name} lookup built from choropleth-state.json's
   * own already-fetched FeatureCollection (map.js includes it as
   * `stateGeojson` on the "lihtc:dataloaded" event detail -- see that
   * file's own comment). Each feature's `properties.state` is the 2-letter
   * code and `properties.name` is Census's own full name for it (the same
   * field choropleth.js's stateLabel() already reads for polygon popups) --
   * this replaces the file's old hardcoded STATE_NAMES table with the exact
   * same Census-sourced data, live rather than duplicated by hand.
   */
  function buildStateNamesLookup(stateGeojson) {
    var lookup = {};
    stateGeojson.features.forEach(function (feature) {
      lookup[feature.properties.state] = feature.properties.name;
    });
    return lookup;
  }

  window.addEventListener("lihtc:dataloaded", function (e) {
    allProperties = e.detail.properties;
    meta = e.detail.meta;
    placeIndex = buildPlaceIndex(allProperties, buildStateNamesLookup(e.detail.stateGeojson));

    yearMinInput.min = meta.minYrPis;
    yearMinInput.max = meta.maxYrPis;
    yearMaxInput.min = meta.minYrPis;
    yearMaxInput.max = meta.maxYrPis;

    // Controls start `disabled` in the raw HTML (see index.html's comment)
    // until there's real data to filter -- enable them now.
    filtersToggleBtn.disabled = false;
    searchInput.disabled = false;
    mapTipSearch.disabled = false;
    clearBtn.disabled = false;
    yearMinInput.disabled = false;
    yearMaxInput.disabled = false;
    creditFieldset.disabled = false;
    resetBtn.disabled = false;

    restoreFromUrl();
  });
})();
