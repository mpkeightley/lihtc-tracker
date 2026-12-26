(function () {
  "use strict";

  var creditTextEl = document.getElementById("credit-line-text");


  window.addEventListener("lihtc:dataloaded", function (e) {
    var meta = (e.detail && e.detail.meta) || {};
    var minYr = typeof meta.minYrPis === "number" ? meta.minYrPis : "?";
    var maxYr = typeof meta.maxYrPis === "number" ? meta.maxYrPis : "?";

    creditTextEl.textContent =
      "Source: HUD LIHTC Property Database, " + minYr + "-" + maxYr;
  });
})();
