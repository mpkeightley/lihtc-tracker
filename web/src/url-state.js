(function () {
  "use strict";

  var PARAM_PLACE = "place";
  var PARAM_YEAR_MIN = "yrMin";
  var PARAM_YEAR_MAX = "yrMax";
  var PARAM_CREDIT = "credit";
  var PARAM_LAT = "lat";
  var PARAM_LNG = "lng";
  var PARAM_ZOOM = "z";
  var PARAM_SHADE_BY = "shadeBy";

  var VALID_SHADE_BY = ["county", "district"];

  /**
   * Read the current URL's query string into a plain state object. Every
   * field is either a parsed value or null/[] -- callers never have to
   * re-check URLSearchParams.has() themselves.
   *
   * Returns:
   *   {
   *     placeKey: string|null,   // raw, not-yet-validated "type:..." key
   *     yearMin: number|null,    // null if absent OR unparseable
   *     yearMax: number|null,
   *     credits: string[],       // [] if absent
   *     viewport: {lat, lng, zoom}|null,  // null unless all three parsed
   *     shadeBy: string|null,    // "county" | "district" | null
   *   }
   */
  function read() {
    var params = new URLSearchParams(window.location.search);

    var rawMin = params.get(PARAM_YEAR_MIN);
    var rawMax = params.get(PARAM_YEAR_MAX);
    var parsedMin = rawMin != null ? parseInt(rawMin, 10) : NaN;
    var parsedMax = rawMax != null ? parseInt(rawMax, 10) : NaN;

    var rawCredit = params.get(PARAM_CREDIT);

    var rawLat = params.get(PARAM_LAT);
    var rawLng = params.get(PARAM_LNG);
    var rawZoom = params.get(PARAM_ZOOM);
    var lat = rawLat != null ? parseFloat(rawLat) : NaN;
    var lng = rawLng != null ? parseFloat(rawLng) : NaN;
    var zoom = rawZoom != null ? parseFloat(rawZoom) : NaN;
    var viewport =
      !isNaN(lat) && !isNaN(lng) && !isNaN(zoom)
        ? { lat: lat, lng: lng, zoom: zoom }
        : null;

    var rawShadeBy = params.get(PARAM_SHADE_BY);
    var shadeBy = VALID_SHADE_BY.indexOf(rawShadeBy) !== -1 ? rawShadeBy : null;

    return {
      placeKey: params.get(PARAM_PLACE),
      yearMin: isNaN(parsedMin) ? null : parsedMin,
      yearMax: isNaN(parsedMax) ? null : parsedMax,
      credits: rawCredit
        ? rawCredit.split(",").filter(function (s) {
            return s.length > 0;
          })
        : [],
      viewport: viewport,
      shadeBy: shadeBy,
    };
  }

  /**
   * Replace the current URL's query string with one built from `state`
   * (same shape as read()'s return value, except any field can be null/[]
   * to mean "omit this param entirely"). The path and hash (e.g. a future
   * "#caveat" fragment) are left untouched.
   */
  function write(state) {
    var params = new URLSearchParams();

    if (state.placeKey) {
      params.set(PARAM_PLACE, state.placeKey);
    }
    if (state.yearMin != null) {
      params.set(PARAM_YEAR_MIN, String(state.yearMin));
    }
    if (state.yearMax != null) {
      params.set(PARAM_YEAR_MAX, String(state.yearMax));
    }
    if (state.credits && state.credits.length > 0) {
      params.set(PARAM_CREDIT, state.credits.join(","));
    }
    // A shared nationwide link should fit the recipient's screen.
    if (
      state.viewport && !state.viewport.nationwide &&
      typeof state.viewport.lat === "number" &&
      typeof state.viewport.lng === "number" &&
      typeof state.viewport.zoom === "number"
    ) {
      params.set(PARAM_LAT, state.viewport.lat.toFixed(4));
      params.set(PARAM_LNG, state.viewport.lng.toFixed(4));
      params.set(PARAM_ZOOM, String(Number(state.viewport.zoom.toFixed(1))));
    }
    if (state.shadeBy) {
      params.set(PARAM_SHADE_BY, state.shadeBy);
    }

    var qs = params.toString();
    var newUrl =
      window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
    window.history.replaceState(null, "", newUrl);
    window.LihtcNavigation?.remember("map", qs);
  }

  window.LihtcUrlState = {
    read: read,
    write: write,
  };
})();
