(function () {
  "use strict";

  // ---------------------------------------------------------------------
  // Constants
  // ---------------------------------------------------------------------

  var DATA_URL = "data/properties.json";
  var META_URL = "data/meta.json";
  var STATE_CHOROPLETH_URL = "data/choropleth-state.json";
  var COUNTY_CHOROPLETH_URL = "data/choropleth-county.json";
  var DISTRICT_CHOROPLETH_URL = "data/choropleth-district.json";

  // Frame the contiguous states without limiting searches or national totals.
  var US_BOUNDS = [[24.4, -124.8], [49.4, -66.9]];

  // ---------------------------------------------------------------------
  // DOM references (grabbed once; this script loads at the end of <body>)
  // ---------------------------------------------------------------------

  var loadingOverlay = document.getElementById("loading-overlay");
  var errorOverlay = document.getElementById("error-overlay");
  var errorMessageEl = document.getElementById("error-message");
  var retryBtn = document.getElementById("retry-btn");
  var nationalTotalEl = document.getElementById("national-total");


  function showLoading() {
    loadingOverlay.hidden = false;
    errorOverlay.hidden = true;
  }

  function showError(message) {
    loadingOverlay.hidden = true;
    errorOverlay.hidden = false;
    errorMessageEl.textContent = message;
    nationalTotalEl.textContent = "Unable to load property data.";
  }

  function hideOverlays() {
    loadingOverlay.hidden = true;
    errorOverlay.hidden = true;
  }

  if (!window.L || !window.L.map || !document.getElementById("leaflet-css").sheet) {
    showError("The map could not load. Check your connection and try again.");
    document.getElementById("selection-property-count").textContent = "Unavailable";
    retryBtn.addEventListener("click", function () { window.location.reload(); });
    return;
  }

  // ---------------------------------------------------------------------
  // Leaflet map setup
  // ---------------------------------------------------------------------

  // preferCanvas: true makes Leaflet render vector layers onto a shared
  // <canvas> instead of one <svg><path>/<svg><circle> element per feature.
  // That still matters post-rework: the county/district choropleth layers
  // are ~3,000/~440 polygons respectively, and the point tier's individual
  // circleMarkers benefit the same way the old cluster markers did.
  var map = L.map("map", { preferCanvas: true, zoomSnap: 0.1, trackResize: false });
  var nationwide;
  resetView();

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    subdomains: "abc",
    maxZoom: 19, // OSM's standard tile set doesn't render past z19
  }).addTo(map);


  var ResetViewControl = L.Control.extend({
    options: { position: "bottomleft" },

    onAdd: function () {
      var container = L.DomUtil.create("div", "lihtc-reset-view-control");

      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Reset map";
      btn.setAttribute("aria-label", "Reset map to the nationwide view");
      btn.addEventListener("click", function () {
        resetView();
      });
      container.appendChild(btn);

      // Standard Leaflet control practice (matches choropleth.js's own
      // shade-by control and Leaflet's built-in zoom control): without
      // this, clicking/scrolling over the control also pans/zooms the map
      // underneath it.
      L.DomEvent.disableClickPropagation(container);
      L.DomEvent.disableScrollPropagation(container);
      return container;
    },
  });

  new ResetViewControl().addTo(map);

  // Holds the current point tier's markers. Deliberately NOT added to the
  // map here -- choropleth.js's single-active-layer invariant means this
  // group should only ever be on the map while the point tier is active,
  // so activatePointLayer() below (choropleth.js's `pointLayer.activate`
  // hook) is what adds it, and deactivatePointLayer() is what removes it.
  var pointsLayer = L.layerGroup();

  var allProperties = null;

  var filteredProperties = null;


  function loadData() {
    showLoading();

    Promise.all([
      window.LihtcUtils.fetchJson(META_URL),
      window.LihtcUtils.fetchJson(DATA_URL),
      window.LihtcUtils.fetchJson(STATE_CHOROPLETH_URL),
      window.LihtcUtils.fetchJson(COUNTY_CHOROPLETH_URL),
    ])
      .then(function (results) {
        var meta = results[0];
        var properties = results[1];
        var stateGeojson = results[2];
        var countyGeojson = results[3];

        // A quick, cheap sanity check in the spirit of pipeline/
        // sanity_gate.py's "don't silently trust a number" philosophy --
        // if the array length and meta.json's own count ever disagree
        // (e.g. a stale meta.json shipped alongside a regenerated
        // properties.json), that's worth a loud console warning, not a
        // silently-wrong total displayed to the user.
        if (properties.length !== meta.totalProperties) {
          console.warn(
            "map.js: properties.json has " +
              properties.length +
              " records but meta.json reports totalProperties=" +
              meta.totalProperties +
              " -- these should always match. Displaying the actual " +
              "loaded count."
          );
        }

        nationalTotalEl.textContent =
          properties.length.toLocaleString() + " LIHTC properties nationwide";

        allProperties = properties;
        hideOverlays();

        window.LihtcChoropleth.init({
          map: map,
          stateGeojson: stateGeojson,
          countyGeojson: countyGeojson,
          districtUrl: DISTRICT_CHOROPLETH_URL,
          fetchJson: window.LihtcUtils.fetchJson,
          pointLayer: {
            activate: activatePointLayer,
            refresh: refreshPointLayer,
            deactivate: deactivatePointLayer,
          },
          // Clicking a state/county/district polygon (or state dot) selects
          // that place exactly like picking it from the search box, so the
          // CSV export/results list/summary all switch to it instead of
          // staying keyed to the raw viewport rectangle. filters.js's own
          // top-level script runs before this fetch can resolve (see
          // index.html's script-order comment elsewhere in this file), so
          // window.LihtcFilters is guaranteed to already exist here.
          onSelectPlace: function (placeKey) {
            window.LihtcFilters.selectPlace(placeKey);
          },
        });

        window.dispatchEvent(
          new CustomEvent("lihtc:dataloaded", {
            detail: { properties: properties, meta: meta, stateGeojson: stateGeojson },
          })
        );
      })
      .catch(function (err) {
        console.error("map.js: initial data fetch failed:", err);
        showError(
          "Couldn't load property data (" +
            err.message +
            "). Check your connection and try again."
        );
      });
  }

  // fetchJson() itself now lives in utils.js (window.LihtcUtils.fetchJson) --
  // shared verbatim with choropleth.js (injected via init()'s `fetchJson`
  // config key, for its own lazy district-boundary fetch) and data-notes.js,
  // rather than three independent copies of the same fetch+non-2xx-check
  // logic.

  retryBtn.addEventListener("click", loadData);


  /**
   * All properties whose [lat, lon] falls inside `bounds` (a Leaflet
   * LatLngBounds). Padded by a small relative margin so markers don't pop
   * in abruptly right at the viewport edge while panning -- a fraction of
   * the current viewport's own size (via Leaflet's LatLngBounds.pad()),
   * not a fixed number of degrees, so it scales down naturally at the
   * point tier's high zoom levels instead of over-including at low zoom
   * (moot here anyway, since this only ever runs at zoom >=
   * POINT_ZOOM_MIN, but relative padding costs nothing and is the correct
   * choice on principle).
   */
  function pointsInBounds(bounds) {
    var source = filteredProperties || allProperties;
    if (!source) {
      return [];
    }
    var padded = bounds.pad(0.2);
    return source.filter(function (p) {
      return p.lat != null && p.lon != null && padded.contains(L.latLng(p.lat, p.lon));
    });
  }

  /** Clear and repopulate `pointsLayer` for the given bounds. Does not add
   * or remove the layer itself from the map -- see activatePointLayer()/
   * deactivatePointLayer() for that. */
  function renderPoints(bounds) {
    pointsLayer.clearLayers();
    pointsInBounds(bounds).forEach(function (p) {
      var feature = {
        properties: p,
        geometry: { type: "Point", coordinates: [p.lon, p.lat] },
      };
      pointsLayer.addLayer(makeLeafMarker(feature));
    });
  }


  function setFilteredProperties(filtered) {
    filteredProperties = Array.isArray(filtered) ? filtered : null;
    // Re-render immediately if the point tier is already on screen, rather
    // than waiting for the next organic pan/zoom's 'moveend' -- a filter
    // change with no accompanying map interaction (e.g. checking a
    // credit-type box while already zoomed into a city) must still update
    // what's on screen right away.
    if (map.hasLayer(pointsLayer)) {
      renderPoints(map.getBounds());
    }
  }

  /** choropleth.js's `pointLayer.activate(bounds)` hook -- called once when
   * the map (organically or programmatically) enters the point tier. */
  function activatePointLayer(bounds) {
    renderPoints(bounds);
    pointsLayer.addTo(map);
  }

  /** choropleth.js's `pointLayer.refresh(bounds)` hook -- called on every
   * 'moveend' while the point tier stays active (panning without a zoom
   * change). */
  function refreshPointLayer(bounds) {
    renderPoints(bounds);
  }


  function deactivatePointLayer() {
    map.removeLayer(pointsLayer);
    window.LihtcDetailPanel.hide();
  }

  /**
   * Marker style for a normal, precisely-placed property -- a small, solid
   * blue dot sitting right on HUD's own reported coordinate.
   */
  var PRECISE_MARKER_STYLE = {
    radius: 6,
    weight: 1.5,
    color: "#ffffff",
    fillColor: "#105b97",
    fillOpacity: 0.92,
  };


  var APPROXIMATE_MARKER_STYLE = {
    radius: 8,
    weight: 2,
    color: "#833f32",
    fillColor: "#df9276",
    fillOpacity: 0.3,
    dashArray: "4,3",
  };


  function hoverStyle(baseStyle) {
    return {
      weight: baseStyle.weight + 2,
      radius: baseStyle.radius + 2,
      fillOpacity: Math.min(1, baseStyle.fillOpacity + 0.15),
    };
  }


  function makeLeafMarker(feature) {
    var p = feature.properties;
    var coords = feature.geometry.coordinates; // [lon, lat] -- already
    // display_latitude/display_longitude by the time this got exported to
    // properties.json (see export_web_data.py), so this IS the right point
    // to plot regardless of whether it's precise or approximate.
    var isApproximate = !!p.locationApproximate;
    var baseStyle = isApproximate
      ? APPROXIMATE_MARKER_STYLE
      : PRECISE_MARKER_STYLE;

    var marker = L.circleMarker([coords[1], coords[0]], baseStyle);

    marker.on("click", function (e) {
      window.LihtcDetailPanel.show(p);
      L.DomEvent.stopPropagation(e);
    });

    marker.on("mouseover", function () {
      marker.setStyle(hoverStyle(baseStyle));
      map.getContainer().style.cursor = "pointer";
    });
    marker.on("mouseout", function () {
      marker.setStyle(baseStyle);
      map.getContainer().style.cursor = "";
    });

    return marker;
  }


  map.on("click", function () {
    window.LihtcDetailPanel.hide();
  });

  // ---------------------------------------------------------------------
  // Watch the map itself. Toolbar and footer text can wrap after data loads.
  // ---------------------------------------------------------------------

  var handleResize = window.LihtcUtils.debounce(function () {
    if (nationwide) resetView();
    else map.invalidateSize();
  }, 150);

  new ResizeObserver(handleResize).observe(map.getContainer());

  // ---------------------------------------------------------------------
  // Public API. window.LihtcChoropleth.init() (called above) is the other
  // half of this file's public surface, but that's choropleth.js's export,
  // not this file's -- see index.html's script-order comment.
  // ---------------------------------------------------------------------


  function fitToProperties(properties) {
    if (!Array.isArray(properties) || properties.length === 0) {
      resetView();
      return;
    }
    var pinned = properties.filter(function (p) {
      return p.lat != null && p.lon != null;
    });
    if (!pinned.length) {
      resetView();
      return;
    }
    var latLngs = pinned.map(function (p) {
      return [p.lat, p.lon];
    });
    map.fitBounds(L.latLngBounds(latLngs), {
      padding: [24, 24],
      maxZoom: window.LihtcChoropleth.POINT_ZOOM_MIN - 1,
    });
  }


  function leaveNationwide() {
    nationwide = false;
  }

  function resetView() {
    // Only refit on resize until the visitor moves the map or selects a place.
    map.off("movestart", leaveNationwide);
    nationwide = true;
    map.invalidateSize();
    map.fitBounds(US_BOUNDS, {
      padding: [12, 12],
      maxZoom: 5.9, // Keep state shading even on large monitors.
      animate: false,
    });
    map.on("movestart", leaveNationwide);
  }


  function getBounds() {
    return map.getBounds();
  }

  function getViewState() {
    var center = map.getCenter();
    return { lat: center.lat, lng: center.lng, zoom: map.getZoom(), nationwide: nationwide };
  }

  function setViewState(lat, lng, zoom) {
    map.setView([lat, lng], zoom);
  }

  window.LihtcMap = {
    fitToProperties: fitToProperties,
    resetView: resetView,
    setFilteredProperties: setFilteredProperties,
    getBounds: getBounds,
    getViewState: getViewState,
    setViewState: setViewState,
  };


  map.on("moveend", function () {
    window.dispatchEvent(
      new CustomEvent("lihtc:moveend", { detail: getViewState() })
    );
  });

  window.__lihtcMapDebug = map;

  // ---------------------------------------------------------------------
  // Go.
  // ---------------------------------------------------------------------

  loadData();
})();
