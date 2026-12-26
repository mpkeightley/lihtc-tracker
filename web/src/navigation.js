// Remember each page's own query string in this tab. Never use a saved URL
// as a link target: the paths are fixed, and only their query can change.
(() => {
  "use strict";
  const nav = document.getElementById("tracker-nav");
  const page = nav.dataset.page;
  const links = {};
  const prefix = "lihtc.view.";
  function read(id) {
    try {
      return new URLSearchParams(sessionStorage.getItem(prefix + id) || "");
    } catch {
      return new URLSearchParams();
    }
  }
  function href(id, params) {
    const file = id === "map" ? "index.html" : "state-credit-authority.html";
    // Navigation opens the chart. Explicit table links and reloads keep their view.
    if (id === "authority") params.delete("table");
    return file + (params.size ? "?" + params.toString() : "");
  }
  const title = document.getElementById("app-title");
  if (!title.querySelector("svg")) {
    title.insertAdjacentHTML(
      "afterbegin",
      '<svg viewBox="0 0 26 27" aria-hidden="true"><path fill="var(--marine)" d="M1 11 13 2l12 9v3L13 6 1 14zm1 5 4-3v12H2zm8-5 4-3v17h-4zm8 1 5 3v10h-5z"/><circle fill="var(--copper)" cx="22" cy="4" r="3"/></svg>',
    );
  }
  nav.innerHTML =
    '<button type="button" aria-expanded="false" aria-controls="tracker-links"><svg width="17" height="16" aria-hidden="true" stroke="currentColor" stroke-width="2"><path d="M0 3h17M0 8h17M0 13h17"/></svg> Menu</button><div id="tracker-links"></div>';
  const menu = nav.querySelector("button");
  for (const [id, label] of Object.entries({
    map: "Property map",
    authority: "State Credit Authority",
    notes: "Data notes",
  })) {
    const link = document.createElement("a");
    links[id] = link;
    link.textContent = label;
    link.href = id === "notes" ? "data-notes.html" : href(id, read(id));
    if (id === page) link.setAttribute("aria-current", "page");
    nav.lastElementChild.append(link);
  }
  function remember(id, query) {
    const params = new URLSearchParams(query);
    links[id].href = href(id, params);
    try {
      sessionStorage.setItem(prefix + id, params.toString());
    } catch {
      /* storage disabled */
    }
    if (id !== "map") return;
    const place = params.get("place") || "";
    const target = read("authority");
    target.delete("parent");
    const state = place.match(/^state:([A-Z]{2})$/);
    const local = place.match(/^(?:county|district):([A-Z]{2})[:-]/);
    if (state) {
      target.set("state", state[1]);
      if (target.get("second") === state[1]) target.delete("second");
      target.set("first", state[1]);
      target.delete("view");
    } else if (local) {
      target.set("parent", local[1]);
    }
    links.authority.href = href("authority", target);
  }
  if (page === "map") remember("map", location.search);
  if (page === "notes") document.getElementById("data-notes-back-link").href = links.map.href;
  window.LihtcNavigation = { remember };
  function close() {
    menu.setAttribute("aria-expanded", "false");
  }
  menu.addEventListener("click", () =>
    menu.setAttribute("aria-expanded", menu.getAttribute("aria-expanded") !== "true"),
  );
  document.addEventListener("click", (e) => {
    if (!nav.contains(e.target)) close();
  });
  nav.addEventListener("focusout", (e) => {
    if (!nav.contains(e.relatedTarget)) close();
  });
  nav.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      close();
      menu.focus();
    }
  });
})();
