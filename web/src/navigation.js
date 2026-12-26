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
  const repository = document.createElement("a");
  repository.id = "tracker-github";
  repository.href = "https://github.com/mpkeightley/lihtc-tracker";
  repository.target = "_blank";
  repository.rel = "noopener noreferrer";
  repository.title = "View source code on GitHub";
  repository.setAttribute("aria-label", "View source code on GitHub (opens in a new tab)");
  // GitHub Octicons. See docs/THIRD_PARTY.md for the license.
  repository.innerHTML = '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><path d="M6.766 11.328c-2.063-.25-3.516-1.734-3.516-3.656 0-.781.281-1.625.75-2.188-.203-.515-.172-1.609.063-2.062.625-.078 1.468.25 1.968.703.594-.187 1.219-.281 1.985-.281.765 0 1.39.094 1.953.265.484-.437 1.344-.765 1.969-.687.218.422.25 1.515.046 2.047.5.593.766 1.39.766 2.203 0 1.922-1.453 3.375-3.547 3.64.531.344.89 1.094.89 1.954v1.625c0 .468.391.734.86.547C13.781 14.359 16 11.53 16 8.03 16 3.61 12.406 0 7.984 0 3.563 0 0 3.61 0 8.031a7.88 7.88 0 0 0 5.172 7.422c.422.156.828-.125.828-.547v-1.25c-.219.094-.5.156-.75.156-1.031 0-1.64-.562-2.078-1.609-.172-.422-.36-.672-.719-.719-.187-.015-.25-.093-.25-.187 0-.188.313-.328.625-.328.453 0 .844.281 1.25.86.313.452.64.655 1.031.655s.641-.14 1-.5c.266-.265.47-.5.657-.656"/></svg><span>GitHub ↗</span>';
  nav.lastElementChild.append(repository);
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
