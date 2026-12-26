(function () {
  "use strict";

  var panelEl = document.getElementById("detail-panel");
  var contentEl = document.getElementById("detail-panel-content");
  var closeBtn = document.getElementById("detail-panel-close-btn");


  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /** One labeled field row: a bold small label above its value, matching
   * the filter bar's existing label-above-input convention (see
   * styles.css's "#filter-bar label" rule) rather than inventing a new
   * label/value layout convention for this card. `valueHtml` is trusted
   * pre-escaped HTML (or a literal string like "Unknown"/"Not reported"),
   * never raw untrusted data -- callers below are responsible for escaping
   * whatever untrusted field they pass in. */
  function fieldRow(label, valueHtml) {
    return (
      '<div class="detail-field">' +
      '<span class="detail-field-label">' +
      escapeHtml(label) +
      "</span>" +
      '<span class="detail-field-value">' +
      valueHtml +
      "</span>" +
      "</div>"
    );
  }


  function buildContent(p) {
    var isApproximate = !!p.locationApproximate && !p.locationStatus;
    // Suppress street addresses for state centers only.
    var addressValue = isApproximate
      ? "<em>Approximate location &mdash; exact address unavailable</em>"
      : escapeHtml(p.address || "Not reported");

    var cityStateParts = [p.city, p.state].filter(function (v) {
      return v != null && v !== "";
    });
    var cityStateValue =
      cityStateParts.length > 0
        ? escapeHtml(cityStateParts.join(", "))
        : "Not reported";

    function unitText(value) {
      return value == null ? "Unavailable" : escapeHtml(value.toLocaleString());
    }

    var creditValue = p.credit ? escapeHtml(p.credit) : "Not reported";

    var pisYearValue;
    if (p.yrPis != null) {
      pisYearValue = String(p.yrPis);
    } else if (p.yrPisUnknown) {
      pisYearValue = "Unknown";
    } else {
      pisYearValue = "Not reported";
    }

    var tractValue = p.tract ? escapeHtml(p.tract) : "Not available";

    var html = "";
    html +=
      '<h3 class="detail-panel-title">' +
      escapeHtml(p.name || "(unnamed property)") +
      "</h3>";
    html += fieldRow("Address", addressValue);
    html += fieldRow("City, State", cityStateValue);
    html += fieldRow("Total units (HUD-adjusted)", unitText(p.adjustedUnits));
    html += fieldRow("Low-income units (reported)", unitText(p.liUnits));
    html += fieldRow("Credit type", creditValue);
    html += fieldRow("Placed in service", pisYearValue);
    html += fieldRow("Census tract", tractValue);

    var notes = [];
    if (p.units !== p.adjustedUnits) {
      notes.push(p.units == null ? "The original total was blank." :
        "The original report listed " + p.units.toLocaleString() + " total units.");
    }
    if (p.liUnits !== p.adjustedLiUnits && p.adjustedLiUnits != null) {
      notes.push("HUD's adjusted low-income count is " + p.adjustedLiUnits.toLocaleString() +
        ". The tracker shows the original report above.");
    }
    if (p.locationReason) notes.push(p.locationReason);
    if (p.locationStatus && p.locationApproximate) {
      notes.push("This pin represents the development. Individual buildings may be elsewhere on the site.");
    }
    if (p.nearMiss) {
      notes.push(
        "This property's coordinates fell just outside the boundary of " +
          "its assigned area, so that assignment (county, district, " +
          "tract) was made using a small proximity tolerance rather than " +
          "a clean match."
      );
    }
    if (isApproximate) {
      notes.push(
        "This property's pin marks its state's approximate location, " +
          "not its exact street address, because HUD's own coordinate " +
          "for this property was missing or unusable."
      );
    }
    if (notes.length > 0) {
      html +=
        '<div class="detail-panel-note"><strong>Data quality note:</strong> ' +
        notes.map(escapeHtml).join(" ") +
        "</div>";
    }

    return html;
  }


  function show(p) {
    contentEl.innerHTML = buildContent(p);
    panelEl.hidden = false;
  }

  /** Hide the card. Safe to call when it's already hidden (e.g. map.js's
   * deactivatePointLayer() calls this unconditionally on every point-tier
   * exit, not just ones where a card happened to be open) -- setting
   * `hidden = true` on an already-hidden element is a harmless no-op. */
  function hide() {
    panelEl.hidden = true;
    contentEl.innerHTML = "";
  }

  function isOpen() {
    return !panelEl.hidden;
  }

  closeBtn.addEventListener("click", hide);

  window.LihtcDetailPanel = {
    show: show,
    hide: hide,
    isOpen: isOpen,
  };
})();
