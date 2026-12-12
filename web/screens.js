// Hash screens share the existing atlas and retain state in memory.
(() => {
  const $ = (id) => document.getElementById(id);
  const atlas = [
    "virtual-drc",
    "population",
    "society",
    "health",
    "settlements",
  ];
  const aliases = {
    geography: "virtual-drc",
    "population-models": "population",
    epidemiology: "library",
    "ebola-study": "library",
    quality: "methods",
    validation: "replay",
    assimilation: "methods",
    research: "methods",
  };
  const primary = [...document.querySelectorAll(".top nav a")];
  const visited = new Set();
  window.onFirstScreen = (...names) =>
    new Promise((resolve) => {
      function check() {
        if (names.some((n) => visited.has(n))) {
          window.removeEventListener("screen", check);
          resolve();
        }
      }
      window.addEventListener("screen", check);
      check();
    });
  const cache = new Map();
  window.datasetFor = (url) => {
    if (!cache.has(url))
      cache.set(
        url,
        fetch(url).then((r) => {
          if (!r.ok) throw Error("Unable to load " + url);
          return r.json();
        }),
      );
    return cache.get(url);
  };
  function route() {
    const hash = location.hash.slice(1),
      sub = Object.hasOwn(aliases, hash) ? aliases[hash] : hash;
    const screen = atlas.includes(sub)
      ? "virtual-drc"
      : primary.some((a) => a.hash.slice(1) === sub)
        ? sub
        : "replay";
    window.currentScreen = screen;
    for (const a of primary) {
      const name = a.hash.slice(1);
      $(name).hidden = screen !== name;
      if (name === screen) {
        a.setAttribute("aria-current", "page");
        document.title = a.textContent + " · DRC Digital Twin";
      } else a.removeAttribute("aria-current");
    }
    $("evidence").hidden = !["library", "methods", "virtual-drc"].includes(
      screen,
    );
    $("epidemiology").hidden = screen !== "library";
    if (hash === "validation") {
      $("validation").hidden = false;
      $("open-import").setAttribute("aria-expanded", "true");
    }
    if (screen === "virtual-drc") {
      for (const a of $("topics").children) {
        if (a.hash === "#" + sub) a.setAttribute("aria-current", "page");
        else a.removeAttribute("aria-current");
      }
      $("population").hidden = $("population-models").hidden =
        sub !== "population";
      $("society").hidden = sub !== "society";
      $("geography").hidden = sub === "population";
      $("python-example").hidden = sub !== "virtual-drc";
      $("atlas-note").textContent = {
        "virtual-drc":
          "Choose a level and a region. The same selection follows you across topics.",
        population:
          "Age and sex estimates for the selected region. Change the region in Geography.",
        health:
          "Listed facilities indicate inventory only. Capacity and operational status are unknown. No Health Area counts.",
        settlements:
          "Counts of named settlements, not households. Coverage is incomplete. No Health Area counts.",
        society:
          "Zone-level median RWI is a relative measure. DHS household statistics below are national.",
      }[sub];
      window.atlasTopic = sub;
      window.dispatchEvent(new Event("atlas-topic"));
    }
    visited.add(screen);
    window.dispatchEvent(new CustomEvent("screen", { detail: screen }));
    window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", route);
  route();
})();
