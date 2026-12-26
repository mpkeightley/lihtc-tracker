(function () {
  "use strict";

  var META_URL = "data/meta.json";

  var contentEl = document.getElementById("release-notes");
  document.getElementById("disclaimer").appendChild(disclaimerSection());


  function releaseDateOnly(generatedAt) {
    if (!generatedAt || typeof generatedAt !== "string") {
      return "an unknown date"; // defensive only -- meta.json always has
    }
    return generatedAt.slice(0, 10);
  }

  function countText(n) {
    return typeof n === "number" ? n.toLocaleString() : "an unknown number of";
  }

  function section(heading, bodyText) {
    var frag = document.createDocumentFragment();
    var h2 = document.createElement("h2");
    h2.textContent = heading;
    var p = document.createElement("p");
    p.textContent = bodyText;
    frag.appendChild(h2);
    frag.appendChild(p);
    return frag;
  }

  /**
   * Build one <p> from a mix of plain strings and {text, href} link specs,
   * via plain DOM APIs (createElement/textContent, same "no innerHTML"
   * approach choropleth.js's buildPopupContent() uses) rather than an
   * innerHTML string. Used by disclaimerSection() below, whose paragraphs
   * need real inline links (section()'s plain-text p.textContent can't
   * carry those).
   */
  function paragraphWithLinks(parts) {
    var p = document.createElement("p");
    parts.forEach(function (part) {
      if (typeof part === "string") {
        p.appendChild(document.createTextNode(part));
      } else {
        var a = document.createElement("a");
        a.href = part.href;
        a.textContent = part.text;
        if (!/^mailto:/.test(part.href)) {
          a.target = "_blank";
          a.rel = "noopener noreferrer";
        }
        p.appendChild(a);
      }
    });
    return p;
  }

  // Use linked paragraphs for the author statement, data source and contact details.
  function disclaimerSection() {
    var frag = document.createDocumentFragment();
    var h2 = document.createElement("h2");
    h2.textContent = "Disclaimer";
    frag.appendChild(h2);

    frag.appendChild(
      paragraphWithLinks([
        "Mark P. Keightley created and maintains this tracker in a personal " +
          "capacity. The views, methods, and conclusions are the author's own " +
          "and are not presented as those of the Congressional Research Service or the " +
          "Library of Congress. Nothing here implies endorsement by either " +
          "institution. The tracker was developed independently, outside " +
          "the scope of the author's official duties, using publicly available " +
          "data and no employer resources.",
      ])
    );

    frag.appendChild(
      paragraphWithLinks([
        "No warranty is provided regarding the accuracy of the data " +
          "presented. Users should verify any results or conclusions " +
          "with the original ",
        {
          text: "HUD LIHTC Property Database",
          href: "https://www.huduser.gov/portal/datasets/lihtc/property.html",
        },
        ".",
      ])
    );

    frag.appendChild(
      paragraphWithLinks([
        "Contact: ",
        { text: "mark.p.keightley@gmail.com", href: "mailto:mark.p.keightley@gmail.com" },
        " or ",
        { text: "LinkedIn", href: "https://www.linkedin.com/in/mark-keightley-711a52a/" },
        ".",
      ])
    );

    return frag;
  }


  function renderNotes(meta) {
    var releaseDate = releaseDateOnly(meta.generatedAt);
    var approximateCountText = countText(meta.stateCenterCount ?? meta.locationApproximateCount);
    var boundaryVintage = meta.boundaryVintage || "vintage unknown";

    contentEl.innerHTML = "";

    document.querySelectorAll("#unit-counts [data-count]").forEach(function (cell) {
      var value = meta.unitTotals && meta.unitTotals[cell.dataset.count];
      cell.textContent = typeof value === "number" ? value.toLocaleString("en-US") : "Unavailable";
    });
    if (window.location.hash === "#unit-counts") {
      document.getElementById("unit-counts").scrollIntoView();
    }

    contentEl.appendChild(
      section(
        "Coordinate precision",
        "HUD's reported property coordinates are known to be imprecise at " +
          "the street/parcel level, sometimes landing in the wrong parcel " +
          "or Census block entirely (Wilson, Hankinson, Magazinnik & " +
          "Sands, “Inaccuracies in Low-Income Housing Geocodes: When " +
          "and Why They Matter,” Urban Affairs Review, 2023/2024) " +
          "— treat any single property's mapped location as " +
          "approximate, not exact."
      )
    );

    contentEl.appendChild(
      section(
        "Congressional district boundaries",
        "Congressional districts shown reflect CURRENT district " +
          "boundaries (" +
          boundaryVintage +
          "), not necessarily the district that was in effect when a " +
          "property was placed in service."
      )
    );

    contentEl.appendChild(
      section(
        "Property map data",
        "Property files updated " + releaseDate +
          ". Recorded service years range from " + meta.minYrPis + " to " + meta.maxYrPis +
          ". Individual records can list service years beyond the period covered by HUD’s published tables."
      )
    );

    contentEl.appendChild(
      section(
        "Reporting lag",
        "HUD reports some properties several years after they enter service. " +
          "Recent totals may rise as more records arrive. A lower count alone " +
          "cannot establish whether housing production slowed."
      )
    );

    contentEl.appendChild(
      section(
        "Location coverage",
        "Records retained only in national totals: " + countText(meta.nationalOnlyCount ?? 0) +
          ". Records included without map pins: " + countText(meta.noPinCount ?? 0) +
          ". Records omitted from the tracker entirely: " + countText(meta.excludedUnassignedCount) + "."
      )
    );

    contentEl.appendChild(
      section(
        "Properties shown at state centers",
        approximateCountText +
          " properties are shown at their state's approximate location " +
          "because HUD's own coordinate for them could not be used " +
          "(missing or implausible); these are included in their state's " +
          "totals and on the map, marked distinctly, but not in any " +
          "county- or district-level count, since their exact location " +
          "isn't known."
      )
    );
  }

  function showError(message) {
    contentEl.innerHTML = "";
    var p = document.createElement("p");
    p.id = "data-notes-error";
    p.textContent = message;
    contentEl.appendChild(p);
  }

  // ---------------------------------------------------------------------
  // Fetch META_URL and parse it as JSON via utils.js's shared fetchJson()
  // helper (window.LihtcUtils.fetchJson) -- this page loads independently
  // of map.js entirely, but utils.js is a small, dependency-free file this
  // page loads directly (see data-notes.html's own script tags), so there's
  // no reason to keep a second, separately-maintained copy of the same
  // fetch+non-2xx-check logic here.
  // ---------------------------------------------------------------------

  window.LihtcUtils.fetchJson(META_URL)
    .then(renderNotes)
    .catch(function (err) {
      console.error("data-notes.js: failed to load meta.json:", err);
      showError(
        "Couldn't load data notes (" +
          err.message +
          "). Check your connection, try reloading this page, or return " +
          "to the map."
      );
    });
})();
