(function () {
  "use strict";

  var PAGE_SIZE = 200;

  var panelEl = document.getElementById("results-list-panel");
  var toggleBtn = document.getElementById("results-list-toggle-btn");
  var closeBtn = document.getElementById("results-list-close-btn");
  var searchInput = document.getElementById("results-search-input");
  var bodyEl = document.getElementById("results-list-body");

  // The current place+year+credit filtered array (filters.js's
  // combinedFiltered) -- this file's own text search narrows THIS, never
  // the full unfiltered dataset. Starts empty; populated for real once
  // "lihtc:dataloaded"/"lihtc:filterschange" fire.
  var baseFiltered = [];

  var query = "";
  var page = 1;
  var isOpen = false;

  // debounce and isNarrowViewport/NARROW_VIEWPORT_MEDIA_QUERY now live in
  // utils.js (window.LihtcUtils) -- this file's own copies of both were
  // byte-identical to filters.js's, which now also reads them from there.


  function matchesQuery(p, needleLower) {
    return (
      (p.name && p.name.toLowerCase().indexOf(needleLower) !== -1) ||
      (p.address && p.address.toLowerCase().indexOf(needleLower) !== -1)
    );
  }


  function currentResults() {
    var q = query.trim();
    if (!q) {
      return null;
    }
    var needle = q.toLowerCase();
    return baseFiltered.filter(function (p) {
      return matchesQuery(p, needle);
    });
  }

  function totalPages(n) {
    return Math.max(1, Math.ceil(n / PAGE_SIZE));
  }

  // ---------------------------------------------------------------------
  // Rendering
  // ---------------------------------------------------------------------

  function render() {
    if (!isOpen) {
      return; // Nothing on screen to update while closed -- avoids doing
      // real work on every keystroke/filter change that happens while this
      // panel isn't even visible.
    }

    bodyEl.innerHTML = "";
    var results = currentResults();

    if (results === null) {
      var prompt = document.createElement("p");
      prompt.id = "results-list-prompt";
      prompt.textContent =
        "Type a property name or address above to search the current selection.";
      bodyEl.appendChild(prompt);
      return;
    }

    if (results.length === 0) {
      var empty = document.createElement("p");
      empty.id = "results-list-empty";
      empty.textContent =
        "No properties match “" + query.trim() + "”.";
      bodyEl.appendChild(empty);
      return;
    }

    var totalP = totalPages(results.length);
    if (page > totalP) {
      page = totalP;
    }

    var countLine = document.createElement("p");
    countLine.id = "results-list-count";
    countLine.textContent = window.LihtcUtils.formatCount(results.length, "match", "matches");
    bodyEl.appendChild(countLine);

    var listEl = document.createElement("ul");
    listEl.id = "results-list-items";
    var startIdx = (page - 1) * PAGE_SIZE;
    results.slice(startIdx, startIdx + PAGE_SIZE).forEach(function (p) {
      listEl.appendChild(buildRow(p));
    });
    bodyEl.appendChild(listEl);

    if (totalP > 1) {
      bodyEl.appendChild(buildPagination(totalP, results.length));
    }
  }

  /** One property's row. Uses textContent throughout (never innerHTML), so
   * no manual escaping is needed even though `name`/`address` are
   * untrusted HUD-sourced text -- same reasoning detail-panel.js's own
   * escapeHtml() exists to cover for ITS innerHTML-based rendering; this
   * file just doesn't build HTML strings at all, so that risk never
   * arises here. */
  function buildRow(p) {
    var li = document.createElement("li");
    li.className = "results-list-item";

    var title = document.createElement("div");
    title.className = "results-list-item-name";
    title.textContent = p.name || "(unnamed property)";
    li.appendChild(title);

    var addressParts = [p.address, p.city, p.state].filter(function (v) {
      return v != null && v !== "";
    });
    if (addressParts.length > 0) {
      var address = document.createElement("div");
      address.className = "results-list-item-address";
      address.textContent = addressParts.join(", ");
      li.appendChild(address);
    }

    var metaLine = document.createElement("div");
    metaLine.className = "results-list-item-meta";
    var metaParts = [];
    metaParts.push(p.adjustedUnits != null ? p.adjustedUnits + " HUD-adjusted units" : "Total unavailable");
    metaParts.push(p.liUnits != null ? p.liUnits + " reported low-income units" : "Low-income count unavailable");
    metaParts.push(p.credit ? p.credit + " credit" : "Credit: not reported");
    if (p.yrPis != null) {
      metaParts.push("PIS " + p.yrPis);
    } else if (p.yrPisUnknown) {
      metaParts.push("PIS year unknown");
    }
    metaLine.textContent = metaParts.join(" · ");
    li.appendChild(metaLine);
    if (p.locationReason) {
      var review = document.createElement("div");
      review.className = "results-list-item-meta";
      review.textContent = p.locationReason;
      li.appendChild(review);
    }

    return li;
  }

  function buildPagination(totalP, count) {
    var wrap = document.createElement("div");
    wrap.id = "results-list-pagination";

    var prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "btn";
    prevBtn.textContent = "Previous";
    prevBtn.disabled = page <= 1;
    prevBtn.addEventListener("click", function () {
      goToPage(page - 1, totalP);
    });

    var info = document.createElement("span");
    info.id = "results-list-pagination-info";
    info.textContent =
      "Page " +
      page +
      " of " +
      totalP +
      " (" +
      count.toLocaleString() +
      " matches)";

    var nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "btn";
    nextBtn.textContent = "Next";
    nextBtn.disabled = page >= totalP;
    nextBtn.addEventListener("click", function () {
      goToPage(page + 1, totalP);
    });

    wrap.appendChild(prevBtn);
    wrap.appendChild(info);
    wrap.appendChild(nextBtn);
    return wrap;
  }

  function goToPage(n, totalP) {
    page = Math.min(Math.max(1, n), totalP);
    render();
    bodyEl.scrollIntoView({ block: "nearest" });
  }


  function open() {
    if (isOpen) {
      return;
    }
    isOpen = true;
    panelEl.hidden = false;
    toggleBtn.setAttribute("aria-expanded", "true");

    if (window.LihtcUtils.isNarrowViewport() && window.LihtcFilters) {
      window.LihtcFilters.collapse();
    }

    render();
    searchInput.focus();
  }

  function close() {
    if (!isOpen) {
      return;
    }
    isOpen = false;
    panelEl.hidden = true;
    toggleBtn.setAttribute("aria-expanded", "false");
  }

  toggleBtn.addEventListener("click", function () {
    if (isOpen) {
      close();
    } else {
      open();
    }
  });
  closeBtn.addEventListener("click", close);

  var handleSearchInput = window.LihtcUtils.debounce(function () {
    query = searchInput.value;
    page = 1;
    render();
  }, 200);
  searchInput.addEventListener("input", handleSearchInput);


  window.LihtcResultsList = {
    isOpen: function () {
      return isOpen;
    },
    close: close,
  };

  // ---------------------------------------------------------------------
  // Startup + data wiring
  // ---------------------------------------------------------------------

  window.addEventListener("lihtc:dataloaded", function () {
    toggleBtn.disabled = false;
  });

  window.addEventListener("lihtc:filterschange", function (e) {
    baseFiltered = e.detail.combined;
    page = 1;
    render(); // No-op if the panel is currently closed -- see render()'s
    // own early return.
  });
})();
