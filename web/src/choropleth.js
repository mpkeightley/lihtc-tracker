(function () {
  "use strict";

  // map.js displays the retry prompt if the local Leaflet library is missing.
  if (!window.L || !window.L.Control) return;


  var STATE_MAX_ZOOM = 5; // zoom <= this: state tier
  var POINT_ZOOM_MIN = 12;

  /** Which tier a given integer zoom level belongs to. */
  function tierForZoom(zoom) {
    if (zoom <= STATE_MAX_ZOOM) {
      return "state";
    }
    if (zoom >= POINT_ZOOM_MIN) {
      return "points";
    }
    return "mid";
  }


  var SEQUENTIAL_COLORS = ["#e4eff8", "#bfdcf0", "#82b6df", "#3983be", "#124b86"];
  var ZERO_COUNT_FILL = "#d9d9d9";
  var ZERO_COUNT_BORDER = "#8c8c8c";

  var CHROMA_AVAILABLE = typeof chroma !== "undefined";
  if (!CHROMA_AVAILABLE) {
    console.warn(
      "choropleth.js: chroma.js did not load -- " +
        "falling back to a hand-rolled threshold color scale so the " +
        "choropleth still renders. See this file's buildColorScale()."
    );
  }


  function computeQuantileDomain(counts, steps) {
    var nonZero = counts
      .filter(function (c) {
        return c > 0;
      })
      .slice()
      .sort(function (a, b) {
        return a - b;
      });

    if (nonZero.length === 0) {
      // Degenerate case (a layer with no properties anywhere) -- shouldn't
      // happen with real data, but a flat domain is a safe, non-crashing
      // fallback rather than dividing by zero below.
      return [0, 1, 1, 1, 1];
    }

    var domain = [0];
    for (var i = 1; i < steps; i++) {
      var idx = Math.min(nonZero.length - 1, Math.floor((i / steps) * nonZero.length));
      domain.push(nonZero[idx]);
    }
    domain.push(nonZero[nonZero.length - 1]);

    // chroma's domain() (and this file's own fallback cascade below) both
    // assume a strictly increasing domain; a small/lopsided dataset can
    // produce duplicate quantile values (e.g. many counties tied at the
    // same low count), so nudge any non-increasing step up by a hair
    // rather than let two colors collapse onto the same breakpoint.
    for (var j = 1; j < domain.length; j++) {
      if (domain[j] <= domain[j - 1]) {
        domain[j] = domain[j - 1] + 0.0001;
      }
    }
    return domain;
  }

  /** Leaflet's own choropleth-tutorial pattern (cascading thresholds),
   * using OUR computed quantile domain instead of the tutorial's hardcoded
   * population breakpoints -- see this file's top-of-file CHROMA_AVAILABLE
   * warning for when this path is actually used. */
  function fallbackColorForCount(count, domain) {
    if (count >= domain[3]) return SEQUENTIAL_COLORS[4];
    if (count >= domain[2]) return SEQUENTIAL_COLORS[3];
    if (count >= domain[1]) return SEQUENTIAL_COLORS[2];
    return SEQUENTIAL_COLORS[1];
  }

  /**
   * Build a `function(count) -> "#rrggbb"` color-scale function for one
   * loaded choropleth FeatureCollection. Callers never need to know
   * whether chroma.js is actually available -- both branches return the
   * same shape.
   */
  function buildColorScale(featureCollection) {
    var counts = featureCollection.features.map(function (f) {
      return f.properties.propertyCount;
    });
    return buildColorScaleFromCounts(counts);
  }


  function buildColorScaleFromCounts(counts) {
    var domain = computeQuantileDomain(counts, 4);
    if (CHROMA_AVAILABLE) {
      var scale = chroma.scale(SEQUENTIAL_COLORS).domain(domain).mode("lab");
      return function (count) {
        return scale(count).hex();
      };
    }
    return function (count) {
      return fallbackColorForCount(count, domain);
    };
  }

  // ---------------------------------------------------------------------
  // Polygon layer construction (state, county, district all use this same
  // builder -- only the label function differs).
  // ---------------------------------------------------------------------


  function buildPopupContent(label, totals) {
    var container = document.createElement("div");

    var strong = document.createElement("strong");
    strong.textContent = label || "(unnamed)";
    container.appendChild(strong);
    container.appendChild(document.createElement("br"));

    container.appendChild(
      document.createTextNode(
        window.LihtcUtils.formatCount(totals.propertyCount, "LIHTC property", "LIHTC properties")
      )
    );
    window.LihtcUtils.unitMeasures(totals).forEach(function (measure) {
      var line = measure.value + " " + measure.label;
      if (measure.missing) line += " (" + measure.missing.toLowerCase() + ")";
      container.appendChild(document.createElement("br"));
      container.appendChild(document.createTextNode(line));
    });

    return container;
  }


  function styleForCount(count, colorScale) {
    var isZero = count === 0;
    return {
      weight: 1.15,
      color: isZero ? ZERO_COUNT_BORDER : "#ffffff",
      dashArray: isZero ? "3,2" : null,
      fillOpacity: isZero ? 0.55 : 0.94,
      fillColor: isZero ? ZERO_COUNT_FILL : colorScale(count),
    };
  }

  /**
   * `getPlaceKey(props)` builds the same "state:CA" / "county:OH:Jefferson
   * County" / "district:TX-18" string filters.js's own place index keys its
   * entries by (see that file's buildPlaceIndex()) -- clicking a polygon
   * calls back into _onSelectPlace with this key so the click selects that
   * exact place (CSV export, results list, summary bar) rather than only
   * opening a popup. Optional: buildStateDotsLayer's own dots pass one too
   * (see below), and any future caller that doesn't want click-to-select
   * can simply omit it.
   */
  function buildChoroplethLayer(geojson, getLabel, getPlaceKey) {
    var colorScale = buildColorScale(geojson);

    return L.geoJson(geojson, {
      style: function (feature) {
        return styleForCount(feature.properties.propertyCount, colorScale);
      },
      onEachFeature: function (feature, layer) {
        var props = feature.properties;
        layer.bindPopup(buildPopupContent(getLabel(props), props));
        if (getPlaceKey) {
          layer.on("click", function () {
            if (_onSelectPlace) {
              _onSelectPlace(getPlaceKey(props));
            }
          });
        }
      },
    });
  }

  function stateLabel(props) {
    return props.name;
  }

  function countyLabel(props) {
    return props.county + ", " + props.state;
  }

  function districtLabel(props) {
    return props.district;
  }

  function statePlaceKey(props) {
    return "state:" + props.state;
  }

  function countyPlaceKey(props) {
    return "county:" + props.state + ":" + props.county;
  }

  function districtPlaceKey(props) {
    return "district:" + props.district;
  }

  // ---------------------------------------------------------------------
  // The state layer combines shaded boundaries with proportional circles.
  // Switch both layers together when the zoom level changes.
  //
  // Deliberately built once from choropleth-state.json's own static
  // propertyCount/unitTotal values and NEVER re-styled by
  // applyPropertyFilter() the way _stateLayer/_countyLayer/_districtLayer
  // are: a click on a dot must show numbers matching the real data file for
  // that state (a fixed per-state visual-weight cue), not a live year/
  // credit-filtered count -- so unlike those three layers, this one has no
  // restyle hook and init() builds it exactly once.
  // ---------------------------------------------------------------------

  // Fixed-size markers overlap at low zoom levels, especially in the
  // Northeast. Show them starting at zoom 4, the initial map view.
  var STATE_DOTS_MIN_ZOOM = 4;

  var STATE_DOT_MIN_RADIUS = 4; // px -- smallest state/territory by
  // unitTotal (Northern Mariana Islands in the real data) stays visible and
  // clickable rather than shrinking toward an invisible sliver.
  var STATE_DOT_MAX_RADIUS = 24; // px -- largest state (California) doesn't
  // visually overwhelm the map at the default nationwide zoom.

  var STATE_DOT_STYLE = {
    color: "#833f32",
    weight: 1.5,
    fillColor: "#df9276",
    fillOpacity: 0.78,
  };

  /** Plain min/max over a numeric array -- a manual loop (matching this
   * file's other aggregation helpers, e.g. computeQuantileDomain above)
   * rather than Math.min/max.apply, which is also fine at this array's size
   * (56 features) but less consistent with the rest of the file. */
  function minMax(values) {
    var min = values[0];
    var max = values[0];
    for (var i = 1; i < values.length; i++) {
      if (values[i] < min) min = values[i];
      if (values[i] > max) max = values[i];
    }
    return { min: min, max: max };
  }

  /**
   * `function(value) -> radius px`, a proportional-symbol (area-
   * proportional, i.e. radius scaled by the SQUARE ROOT of value) scale
   * calibrated so `minValue` maps to `minRadius` and `maxValue` maps to
   * `maxRadius` -- the standard, cartographically-correct convention for
   * sizing circles by magnitude (a LINEAR radius scale visually exaggerates
   * differences between large and small values, since a viewer perceives a
   * circle's AREA, not its radius). Interpolating the sqrt-transformed
   * value linearly between the dataset's real min and max -- rather than an
   * absolute radius-proportional-to-sqrt(value) scale anchored at zero --
   * is what guarantees the smallest real state/territory still renders at
   * exactly `minRadius` (visible/clickable) and the largest at exactly
   * `maxRadius`.
   */
  function makeStateDotRadiusScale(minValue, maxValue, minRadius, maxRadius) {
    var sqrtMin = Math.sqrt(minValue);
    var sqrtSpan = Math.sqrt(maxValue) - sqrtMin;
    return function (value) {
      if (sqrtSpan <= 0) {
        // Degenerate case (every feature has the same unitTotal) --
        // shouldn't happen with real data, but a fixed mid-range radius is
        // a safe, non-crashing fallback rather than dividing by zero.
        return (minRadius + maxRadius) / 2;
      }
      var t = (Math.sqrt(value) - sqrtMin) / sqrtSpan;
      return minRadius + t * (maxRadius - minRadius);
    };
  }

  /**
   * The signed area and centroid of a single linear ring, via the standard
   * shoelace formula (treating [lon, lat] as a flat x/y plane -- fine for
   * this cosmetic layer, which doesn't need geodesic precision). Returns
   * `null` for a degenerate (near-zero-area) ring rather than dividing by
   * ~zero.
   */
  function ringAreaAndCentroid(ring) {
    var twiceArea = 0;
    var cx = 0;
    var cy = 0;
    for (var i = 0; i < ring.length - 1; i++) {
      var x0 = ring[i][0];
      var y0 = ring[i][1];
      var x1 = ring[i + 1][0];
      var y1 = ring[i + 1][1];
      var cross = x0 * y1 - x1 * y0;
      twiceArea += cross;
      cx += (x0 + x1) * cross;
      cy += (y0 + y1) * cross;
    }
    if (Math.abs(twiceArea) < 1e-9) {
      return null;
    }
    return {
      area: Math.abs(twiceArea) / 2,
      centroid: [cx / (3 * twiceArea), cy / (3 * twiceArea)],
    };
  }

  /**
   * A reasonable visual center for one GeoJSON feature's polygon/
   * multipolygon geometry: the true area-weighted centroid of its LARGEST
   * ring (by area), computed via ringAreaAndCentroid() above, rather than a
   * bounding-box center. A bounding-box center breaks two ways for real
   * US state/territory shapes: (1) it lands oddly for an elongated or
   * L-shaped state (e.g. a panhandle pulling the box away from where most
   * people would point on the map), and (2) for a MultiPolygon that crosses
   * the antimeridian -- Alaska's Aleutian chain runs from about -179 to
   * +179 longitude -- a naive bbox spans the entire globe and centers near
   * 0 degrees longitude, landing the dot in the North Sea instead of over
   * Alaska. Picking the single largest ring's own centroid sidesteps both:
   * it never averages across unrelated, far-apart polygons, and it tracks
   * each state's actual landmass shape rather than its rectangular extent.
   * Falls back to the feature's plain bounding-box center only in the
   * (unexpected) case that every ring is degenerate.
   */
  function featureVisualCenter(feature) {
    var geom = feature.geometry;
    var polygons = geom.type === "MultiPolygon" ? geom.coordinates : [geom.coordinates];

    var best = null;
    polygons.forEach(function (polygon) {
      var result = ringAreaAndCentroid(polygon[0]); // outer ring only
      if (result && (!best || result.area > best.area)) {
        best = result;
      }
    });

    if (!best) {
      return L.geoJson(feature).getBounds().getCenter();
    }
    return L.latLng(best.centroid[1], best.centroid[0]);
  }

  /**
   * Build the state-tier dots companion layer from choropleth-state.json's
   * already-fetched FeatureCollection. One L.circleMarker per feature,
   * sized by makeStateDotRadiusScale() above (domain = the real min/max
   * unitTotal across all 56 features) and, on click, opens the exact same
   * buildPopupContent() the state polygon layer itself uses -- so a dot and
   * its underlying polygon read identically (propertyCount + unitTotal)
   * when clicked.
   */
  function buildStateDotsLayer(geojson) {
    var unitTotals = geojson.features.map(function (f) {
      return f.properties.unitTotal;
    });
    var range = minMax(unitTotals);
    var radiusScale = makeStateDotRadiusScale(
      range.min,
      range.max,
      STATE_DOT_MIN_RADIUS,
      STATE_DOT_MAX_RADIUS
    );

    var group = L.layerGroup();
    geojson.features.forEach(function (feature) {
      var props = feature.properties;
      var center = featureVisualCenter(feature);
      var marker = L.circleMarker(center, {
        radius: radiusScale(props.unitTotal),
        color: STATE_DOT_STYLE.color,
        weight: STATE_DOT_STYLE.weight,
        fillColor: STATE_DOT_STYLE.fillColor,
        fillOpacity: STATE_DOT_STYLE.fillOpacity,
      });
      marker.bindPopup(
        buildPopupContent(stateLabel(props) + " (all records)", props)
      );
      marker.on("click", function () {
        if (_onSelectPlace) {
          _onSelectPlace(statePlaceKey(props));
        }
      });
      group.addLayer(marker);
    });
    return group;
  }


  function stateKeyForFeature(props) {
    return props.state;
  }
  function countyKeyForFeature(props) {
    return props.state + "|" + props.county;
  }
  function districtKeyForFeature(props) {
    return props.district;
  }

  function stateKeyForRecord(p) {
    return p.state || null;
  }
  function countyKeyForRecord(p) {
    // A location_approximate record (state-only placement -- see
    // properties.json's own `county: null` for those rows) has no county to
    // key against; excluding it here (rather than lumping it into some
    // synthetic "unknown" bucket) matches export_web_data.py's own
    // convention that these never enter a county-level aggregate.
    return p.state && p.county ? p.state + "|" + p.county : null;
  }
  function districtKeyForRecord(p) {
    return p.district || null;
  }

  /** One pass over `properties`, grouping by `keyFn`'s result into a
   * set of totals for each area -- the client-side equivalent of
   * pipeline/aggregate_choropleth.py's own groupby, run here instead against
   * whatever subset filters.js's year/credit filter currently allows
   * through, rather than the full dataset that file computed once, offline,
   * for the layer's original static GeoJSON. */
  function aggregateByKey(properties, keyFn) {
    var totals = Object.create(null);
    for (var i = 0; i < properties.length; i++) {
      var p = properties[i];
      var k = keyFn(p);
      if (k == null) {
        continue;
      }
      if (!totals[k]) totals[k] = window.LihtcUtils.emptyUnitCounts();
      window.LihtcUtils.addUnitCounts(totals[k], p);
    }
    return totals;
  }

  /**
   * Re-style and re-popup every feature in an already-built polygon `layer`
   * from a freshly computed aggregate (see aggregateByKey()
   * above) -- the re-shading counterpart to buildChoroplethLayer()'s
   * initial build. Recomputes its OWN color-scale domain from this
   * aggregate's actual count distribution (via buildColorScaleFromCounts())
   * rather than reusing the layer's original full-dataset domain: a
   * narrowed year/credit filter can shrink the real range of counts a lot
   * (e.g. one placed-in-service year vs. the dataset's full ~40-year span),
   * and re-deriving the domain each time is what keeps the shading actually
   * informative under a narrow filter instead of every polygon collapsing
   * toward the same pale "low" color under a domain sized for the full,
   * unfiltered dataset.
   */
  function restyleLayer(layer, aggregate, keyForFeature, getLabel) {
    if (!layer) {
      return;
    }
    var empty = window.LihtcUtils.emptyUnitCounts();

    var countValues = [];
    layer.eachLayer(function (featureLayer) {
      var k = keyForFeature(featureLayer.feature.properties);
      countValues.push((aggregate[k] || empty).propertyCount);
    });
    var colorScale = buildColorScaleFromCounts(countValues);

    layer.eachLayer(function (featureLayer) {
      var props = featureLayer.feature.properties;
      var k = keyForFeature(props);
      var totals = aggregate[k] || empty;
      featureLayer.setStyle(styleForCount(totals.propertyCount, colorScale));
      featureLayer.setPopupContent(buildPopupContent(getLabel(props), totals));
    });
  }


  var ShadeByControl = L.Control.extend({
    options: { position: "topright" },

    onAdd: function () {
      var container = L.DomUtil.create("div", "lihtc-shade-by-control");

      var label = document.createElement("span");
      label.textContent = "Shade by:";
      container.appendChild(label);

      container.appendChild(makeShadeByButton("county", "County", "Shade by county"));
      container.appendChild(
        makeShadeByButton("district", "District", "Shade by congressional district")
      );

      // Standard Leaflet control practice (matches its own zoom control):
      // without this, clicking/scrolling over the control also pans/zooms
      // the map underneath it.
      L.DomEvent.disableClickPropagation(container);
      L.DomEvent.disableScrollPropagation(container);

      _shadeByContainerEl = container;
      updateShadeByButtonStyles();
      updateShadeByControlVisibility();
      return container;
    },
  });

  function makeShadeByButton(value, text, ariaLabel) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = text;
    btn.setAttribute("aria-label", ariaLabel);
    btn.setAttribute("data-shade-value", value);
    btn.addEventListener("click", function () {
      setShadeBy(value);
    });
    return btn;
  }

  function updateShadeByButtonStyles() {
    if (!_shadeByContainerEl) {
      return;
    }
    var buttons = _shadeByContainerEl.querySelectorAll("button[data-shade-value]");
    for (var i = 0; i < buttons.length; i++) {
      var btn = buttons[i];
      var isActive = btn.getAttribute("data-shade-value") === _shadeBy;
      btn.setAttribute("aria-pressed", String(isActive));
    }
  }


  function updateShadeByControlVisibility() {
    if (!_shadeByContainerEl) {
      return;
    }
    _shadeByContainerEl.style.display = _activeTier === "mid" ? "flex" : "none";
  }

  // ---------------------------------------------------------------------
  // Module state
  // ---------------------------------------------------------------------

  var _map = null;
  var _stateLayer = null;
  var _stateDotsLayer = null; // companion proportional-dots layer -- see
  // buildStateDotsLayer() above. Added/removed in lockstep with _stateLayer
  // only; never an independent tier of its own.
  var _countyLayer = null;
  var _districtLayer = null; // built lazily -- see ensureDistrictLayerLoaded()
  var _districtUrl = null;
  var _fetchJson = null;
  var _districtFetchPromise = null; // in-flight/-completed fetch, so a second
  // click (or a later re-entry into the mid tier) never re-fetches.

  var _pointLayerCallbacks = null; // {activate(bounds), refresh(bounds), deactivate()} -- see map.js
  var _onSelectPlace = null; // filters.js's selectPlace(key), injected -- see
  // buildChoroplethLayer()'s/buildStateDotsLayer()'s click handlers above.

  var _lastFilteredProperties = null;

  var _shadeBy = "county";

  var _activeTier = null; // "state" | "mid" | "points" | null (before init())
  var _shadeByContainerEl = null;

  // Real-bug fix (efficiency review): Leaflet fires 'moveend' synchronously
  // right after 'zoomend' for the same view change. When a zoom transitions
  // INTO the point tier, activateTier("points") below already renders the
  // point layer for the new bounds via _pointLayerCallbacks.activate() --
  // but by the time the immediately-following 'moveend' reaches
  // handleMoveEnd(), _activeTier is already "points" (transitionToTier()
  // flips it before calling activateTier()), so that handler's own guard
  // would fire _pointLayerCallbacks.refresh() a SECOND time for the exact
  // same bounds, re-running the ~55k-record Array.filter() + marker rebuild
  // redundantly. This one-shot flag suppresses exactly that single
  // redundant call -- set right after activate() runs, and consumed (read
  // + cleared) by the very next handleMoveEnd() call, so any LATER pan/zoom
  // while already in the point tier still refreshes normally.
  var _skipNextMoveEndRefresh = false;

  // ---------------------------------------------------------------------
  // Mid-tier (county/district) management
  // ---------------------------------------------------------------------

  function activeMidLayer() {
    return _shadeBy === "district" ? _districtLayer : _countyLayer;
  }


  function ensureDistrictLayerLoaded(callback) {
    if (_districtLayer) {
      callback();
      return;
    }
    if (!_districtFetchPromise) {
      _districtFetchPromise = _fetchJson(_districtUrl)
        .then(function (geojson) {
          _districtLayer = buildChoroplethLayer(geojson, districtLabel, districtPlaceKey);
          if (_lastFilteredProperties) {
            restyleLayer(
              _districtLayer,
              aggregateByKey(_lastFilteredProperties, districtKeyForRecord),
              districtKeyForFeature,
              districtLabel
            );
          }
        })
        .catch(function (err) {
          console.error(
            "choropleth.js: failed to load congressional district boundaries:",
            err
          );
          // Allow a later click to retry rather than permanently wedging
          // "district" as a dead option for the rest of the session.
          _districtFetchPromise = null;
          throw err;
        });
    }
    _districtFetchPromise.then(callback).catch(function () {
      // Already logged above; nothing further to render for this attempt.
    });
  }

  function activateMidTier() {
    if (_shadeBy === "district") {
      ensureDistrictLayerLoaded(function () {
        // Guard against the visitor zooming away (or flipping shadeBy back
        // to county) before this fetch resolved.
        if (_activeTier === "mid" && _shadeBy === "district") {
          _districtLayer.addTo(_map);
        }
      });
    } else {
      _countyLayer.addTo(_map);
    }
  }

  function deactivateMidTier() {
    if (_map.hasLayer(_countyLayer)) {
      _map.removeLayer(_countyLayer);
    }
    if (_districtLayer && _map.hasLayer(_districtLayer)) {
      _map.removeLayer(_districtLayer);
    }
  }


  function setShadeBy(value) {
    if (value !== "county" && value !== "district") {
      return;
    }
    if (value === _shadeBy) {
      return;
    }
    _shadeBy = value;
    updateShadeByButtonStyles();

    window.dispatchEvent(new CustomEvent("lihtc:shadebychange"));

    if (_activeTier !== "mid") {
      return; // Nothing on-screen to swap right now.
    }

    if (value === "district") {
      ensureDistrictLayerLoaded(function () {
        if (_shadeBy !== "district" || _activeTier !== "mid") {
          return; // Stale: visitor toggled back (or zoomed away) already.
        }
        if (_map.hasLayer(_countyLayer)) {
          _map.removeLayer(_countyLayer);
        }
        _districtLayer.addTo(_map);
      });
    } else {
      if (_districtLayer && _map.hasLayer(_districtLayer)) {
        _map.removeLayer(_districtLayer);
      }
      _countyLayer.addTo(_map);
    }
  }


  /** Keeps the state dots layer's on-screen presence matching
   * STATE_DOTS_MIN_ZOOM (see that constant's own comment) -- called both on
   * every zoomend (so a zoom that stays within the "state" tier, e.g. 4 ->
   * 2, still re-checks the threshold) and on entering/leaving the "state"
   * tier itself. A no-op add/remove is harmless (Leaflet ignores an
   * addTo()/removeLayer() that's already a no-op), so this never needs to
   * track its own "currently shown" flag separately from the map's own
   * layer membership. */
  function updateStateDotsVisibility() {
    var shouldShow = _activeTier === "state" && _map.getZoom() >= STATE_DOTS_MIN_ZOOM;
    if (shouldShow) {
      _stateDotsLayer.addTo(_map);
    } else {
      _map.removeLayer(_stateDotsLayer);
    }
  }

  function deactivateTier(tier) {
    if (tier === "state") {
      _map.removeLayer(_stateLayer);
      _map.removeLayer(_stateDotsLayer);
    } else if (tier === "mid") {
      deactivateMidTier();
    } else if (tier === "points") {
      _pointLayerCallbacks.deactivate();
    }
    // tier === null (before the very first activation): nothing to remove.
  }

  function activateTier(tier) {
    if (tier === "state") {
      _stateLayer.addTo(_map);
      updateStateDotsVisibility(); // not an unconditional addTo() -- see
      // STATE_DOTS_MIN_ZOOM's own comment above.
    } else if (tier === "mid") {
      activateMidTier();
    } else if (tier === "points") {
      _pointLayerCallbacks.activate(_map.getBounds());
      // See _skipNextMoveEndRefresh's own comment above -- the 'moveend'
      // Leaflet is about to fire synchronously for this same view change
      // would otherwise re-render the point layer a second time for
      // identical bounds.
      _skipNextMoveEndRefresh = true;
    }
  }

  function transitionToTier(newTier) {
    if (newTier === _activeTier) {
      return;
    }
    deactivateTier(_activeTier);
    _activeTier = newTier;
    activateTier(newTier);
    updateShadeByControlVisibility();
  }

  function handleZoomEnd() {
    transitionToTier(tierForZoom(_map.getZoom()));
    // Separate from the tier transition above: a zoom that stays within
    // the "state" tier (e.g. 4 -> 2, both <= STATE_MAX_ZOOM) never calls
    // activateTier() again, since transitionToTier() only acts on an
    // actual tier CHANGE -- but the dots' own zoom threshold can still be
    // crossed within that same tier, so it needs its own unconditional
    // check on every zoomend, not just on tier entry.
    updateStateDotsVisibility();
  }

  /** Keeps the point layer's contents matching the current viewport while
   * panning WITHOUT a zoom change (a zoom change is already handled by
   * handleZoomEnd()/activateTier() above, which also (re)populates the
   * point layer for its new bounds). A no-op in every other tier. */
  function handleMoveEnd() {
    if (_skipNextMoveEndRefresh) {
      // Consume the one-shot flag set by activateTier("points") above --
      // this 'moveend' is the redundant one firing synchronously right
      // after the 'zoomend' that just (re)rendered the point layer for
      // these exact same bounds. Cleared unconditionally (not just when
      // the tier is "points") so a stale flag can never linger into some
      // later, unrelated moveend.
      _skipNextMoveEndRefresh = false;
      return;
    }
    if (_activeTier === "points") {
      _pointLayerCallbacks.refresh(_map.getBounds());
    }
  }

  // ---------------------------------------------------------------------
  // Public API
  // ---------------------------------------------------------------------


  function init(config) {
    _map = config.map;
    _districtUrl = config.districtUrl;
    _fetchJson = config.fetchJson;
    _pointLayerCallbacks = config.pointLayer;
    _onSelectPlace = config.onSelectPlace || null;

    _stateLayer = buildChoroplethLayer(config.stateGeojson, stateLabel, statePlaceKey);
    _stateDotsLayer = buildStateDotsLayer(config.stateGeojson);
    _countyLayer = buildChoroplethLayer(config.countyGeojson, countyLabel, countyPlaceKey);

    new ShadeByControl().addTo(_map);

    _map.on("zoomend", handleZoomEnd);
    _map.on("moveend", handleMoveEnd);

    transitionToTier(tierForZoom(_map.getZoom()));
  }


  function applyPropertyFilter(properties) {
    _lastFilteredProperties = properties;
    restyleLayer(
      _stateLayer,
      aggregateByKey(properties, stateKeyForRecord),
      stateKeyForFeature,
      stateLabel
    );
    restyleLayer(
      _countyLayer,
      aggregateByKey(properties, countyKeyForRecord),
      countyKeyForFeature,
      countyLabel
    );
    if (_districtLayer) {
      restyleLayer(
        _districtLayer,
        aggregateByKey(properties, districtKeyForRecord),
        districtKeyForFeature,
        districtLabel
      );
    }
    // If the district layer hasn't loaded yet, ensureDistrictLayerLoaded()'s
    // own success handler above applies `_lastFilteredProperties` (just set
    // above) as soon as it does -- nothing further to do here.
  }

  window.LihtcChoropleth = {
    init: init,
    applyPropertyFilter: applyPropertyFilter,
    getShadeBy: function () {
      return _shadeBy;
    },
    setShadeBy: setShadeBy,
    POINT_ZOOM_MIN: POINT_ZOOM_MIN,
  };

  // Debug handle, same convention/rationale as map.js's own
  // window.__lihtcMapDebug (no automated JS test runner in this project --
  // see that file's own comment). Not a documented public API.
  window.__lihtcChoroplethDebug = {
    getActiveTier: function () {
      return _activeTier;
    },
    getShadeBy: function () {
      return _shadeBy;
    },
    tierForZoom: tierForZoom,
  };
})();
