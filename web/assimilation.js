// Playback of frozen, synthetic Lorenz-96 fields only.
(async () => {
  await onFirstScreen("research");
  const $ = (id) => document.getElementById("da-" + id),
    set = (id, value) => ($(id).textContent = value);
  const names = {
    enkf: "EnKF",
    pf: "Particle filter",
    enks: "EnKS · lag 4",
    sda: "Diffusion pilot",
  };
  const notes = {
    enkf: "32 members. A square-root ensemble update uses covariance to adjust sites without sensors.",
    pf: "256 weighted particles. Weight collapse can give a narrow interval even when the estimate is far from truth.",
    enks: "Retrospective only. The smoother uses four additional future observations. Before shows the filtering prior.",
    sda: "32 conditional draws. Two past readings condition the background. The update also sees the current readings. No explicit dynamics at inference.",
  };
  let scores,
    data,
    t = 42,
    j = 8,
    timer,
    token = 0,
    method,
    other,
    scenario;
  const msg = () => {
    stop();
    $("content").hidden = true;
    $("status").hidden = false;
    set("status", "Experiment unavailable. Reload to retry.");
  };
  const fmt = (n) => n.toFixed(2),
    val = (n) => fmt(n / 100);
  const state = [
    [38, 46, 108],
    [55, 122, 174],
    [241, 247, 244],
    [242, 166, 64],
    [165, 38, 50],
  ];
  const spread = [
    [248, 247, 252],
    [191, 192, 222],
    [119, 94, 175],
    [72, 20, 94],
  ];
  for (const [key, name] of Object.entries(names)) {
    for (const id of ["method", "alt"]) $(id).add(new Option(name, key));
  }
  $("alt").value = "sda";
  for (let i = 0; i < 40; i++) $("site").add(new Option("Site " + i, i));
  $("site").value = j;
  const used = (site) => data.sites.indexOf(site);
  const reading = (i, site) =>
    used(site) >= 0 ? data.obs[i][used(site)] : null;
  const test = (i) => (j % 2 ? data.held[i][(j - 1) / 2] : reading(i, j));
  const rms = (field) =>
    Math.sqrt(
      field[t].reduce((a, x, k) => a + (x - data.truth[t][k]) ** 2, 0) / 40,
    ) / 100;

  function fields() {
    const m = data[method],
      list = [
        ["Ground truth", data.truth],
        [
          "Observations · used",
          data.truth.map((row, i) => row.map((_, k) => reading(i, k))),
        ],
        ["Before · background", m.prior],
        ["After · " + names[method], m.mean],
        [
          "Signed error",
          m.mean.map((r, i) => r.map((x, k) => x - data.truth[i][k])),
        ],
        [
          "90% interval width",
          m.hi.map((r, i) => r.map((x, k) => x - m.lo[i][k])),
        ],
      ];
    $("fields").replaceChildren();
    list.forEach(([title, a], n) => {
      const box = document.createElement("div"),
        label = document.createElement("b"),
        c = document.createElement("canvas");
      label.textContent = title;
      c.width = 120;
      c.height = 40;
      c.setAttribute("aria-label", title + " by time and site");
      const ctx = c.getContext("2d");
      a.forEach((row, i) =>
        row.forEach((x, k) => {
          const limit = n === 4 ? 400 : 1000;
          ctx.fillStyle =
            x == null
              ? "#c8d2d9"
              : n === 5
                ? Surface.ramp(x, 1000, spread)
                : Surface.ramp(x + limit, 2 * limit, state);
          ctx.fillRect(i, k, 1, 1);
        }),
      );
      c.onclick = (e) => {
        j = Math.min(39, Math.floor((40 * e.offsetY) / c.clientHeight));
        $("site").value = j;
        seek(Math.floor((120 * e.offsetX) / c.clientWidth));
      };
      box.append(label, c);
      $("fields").append(box);
    });
  }
  function chart() {
    const c = $("chart"),
      w = c.clientWidth,
      h = c.clientHeight;
    if (!w) return;
    const ratio = devicePixelRatio || 1;
    c.width = w * ratio;
    c.height = h * ratio;
    const g = c.getContext("2d");
    g.scale(ratio, ratio);
    const m = data[method],
      times = data.truth.map((_, i) => i);
    const limit = Math.max(
      1200,
      ...times.flatMap((i) =>
        [
          m.lo[i][j],
          m.hi[i][j],
          m.prior[i][j],
          data.truth[i][j],
          data[other].mean[i][j],
          test(i),
        ].map(Math.abs),
      ),
    );
    const max = Math.ceil(limit / 200) * 200,
      X = (i) => 32 + (i * (w - 45)) / 119,
      Y = (v) => h / 2 - ((h / 2 - 10) * v) / max;
    g.font = "11px system-ui";
    g.fillStyle = "#536b7a";
    for (const v of [-max, 0, max]) {
      g.fillText(v / 100, 4, Y(v) + 3);
      g.fillStyle = "#e2eaee";
      g.fillRect(30, Y(v), w - 40, 1);
      g.fillStyle = "#536b7a";
    }
    g.beginPath();
    for (const i of times) g.lineTo(X(i), Y(m.hi[i][j]));
    for (const i of [...times].reverse()) g.lineTo(X(i), Y(m.lo[i][j]));
    g.fillStyle = "#37b79c50";
    g.fill();
    for (const [a, color, dash] of [
      [m.prior, "#647a8c", [3, 4]],
      [data[other].mean, "#945bb5", [6, 3]],
      [data.truth, "#102c47", []],
      [m.mean, "#008273", []],
    ]) {
      g.beginPath();
      g.setLineDash(dash);
      g.strokeStyle = color;
      g.lineWidth = dash.length ? 1.4 : 2;
      times.forEach((i) => g.lineTo(X(i), Y(a[i][j])));
      g.stroke();
    }
    g.fillStyle = "#b85620";
    for (const i of times)
      if (test(i) != null) {
        g.beginPath();
        g.arc(X(i), Y(test(i)), 2.1, 0, Math.PI * 2);
        g.fill();
      }
    g.fillStyle = "#162f47";
    g.fillRect(X(t) - 1, 0, 2, h);
    c.onclick = (e) => seek(Math.round(((e.offsetX - 32) * 119) / (w - 45)));
  }
  function update() {
    if (!data || currentScreen !== "research" || $("content").hidden) return;
    const m = data[method],
      after = m.mean[t][j],
      truth = data.truth[t][j];
    $("time").value = t;
    $("fields").style.setProperty("--x", (t + 0.5) / 1.2 + "%");
    $("fields").style.setProperty(
      "--y",
      (j + 0.5) * 2.5 + "% - " + (j + 0.5) * 0.5 + "px",
    );
    set("step", "Step " + (401 + t));
    set(
      "count",
      "t = " + ((401 + t) * 0.05).toFixed(2) + " · " + (t + 1) + "/120",
    );
    const slice = $("ring").getContext("2d");
    [data.truth, m.prior, m.mean, data[other].mean].forEach((field, row) => {
      field[t].forEach((x, k) => {
        slice.fillStyle = Surface.ramp(x + 1000, 2000, state);
        slice.fillRect(k, row, 1, 1);
      });
    });
    set("local", "Site " + j);
    set(
      "dots",
      j % 2 ? "● Held out" : used(j) >= 0 ? "● Observed" : "No sensor",
    );
    set(
      "second",
      "┄ " + names[other] + (other === "enks" ? " · future data" : ""),
    );
    const rows = [
      ["True state", val(truth)],
      [
        j % 2 ? "Held out" : "Observation",
        test(t) == null ? "Missing" : val(test(t)),
      ],
      ["Before", val(m.prior[t][j])],
      ["After", val(after)],
      ["Signed error", val(after - truth)],
      ["90% range", val(m.lo[t][j]) + " to " + val(m.hi[t][j])],
      [names[other], val(data[other].mean[t][j])],
    ];
    $("values").innerHTML = rows
      .map(
        ([label, v]) => "<div><span>" + label + "</span><b>" + v + "</b></div>",
      )
      .join("");
    set("gain", fmt(rms(m.prior)) + " → " + fmt(rms(m.mean)));
    chart();
  }
  function results() {
    const fields = [
      "prior",
      "rmse",
      "mae",
      "crps",
      "coverage",
      "width",
      "blind",
      "held",
      "seconds",
      "rssMiB",
    ];
    let rows = "";
    for (const [key, label] of Object.entries(names)) {
      const runs = scores.test.map(
        (seed) => scores.runs[[scenario, seed, key].join("-")],
      );
      rows +=
        '<tr class="' +
        (key === method ? "active" : "") +
        '"><th>' +
        label +
        "</th>";
      for (const f of fields) {
        const avg = runs.reduce((s, r) => s + r[f], 0) / runs.length;
        rows +=
          '<td title="Seeds 701–703 · ' +
          runs.map((r) => fmt(r[f])).join(" / ") +
          '">' +
          (f === "coverage" ? (avg * 100).toFixed(1) + "%" : fmt(avg)) +
          "</td>";
      }
      rows += "</tr>";
    }
    $("results").innerHTML =
      "<table><thead><tr>" +
      [
        "Estimator",
        "Before RMSE",
        "RMSE",
        "MAE",
        "CRPS",
        "Coverage",
        "Width",
        "Blind",
        "Held out",
        "Wall s",
        "RSS MiB",
      ]
        .map((x) => "<th>" + x + "</th>")
        .join("") +
      "</tr></thead><tbody>" +
      rows +
      "</tbody></table>";
  }
  function compare(e) {
    stop();
    const id = e?.target === $("alt") ? "method" : "alt";
    if ($("method").value === $("alt").value)
      $(id).value = id === "alt" ? method : other;
    method = $("method").value;
    other = $("alt").value;
    set("note", notes[method]);
    fields();
    results();
    update();
  }
  async function load() {
    stop();
    const version = ++token;
    $("content").hidden = true;
    $("status").hidden = false;
    scenario = $("case").value;
    const path = "./assimilation/" + scenario + ".json";
    const response = await datasetFor(path);
    if (version !== token) return;
    data = response;
    $("download").href = path;
    $("status").hidden = true;
    $("content").hidden = false;
    compare();
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    set("play", "▶ Play");
  }
  function seek(i) {
    stop();
    t = Math.max(0, Math.min(119, i));
    update();
  }
  function play() {
    if (timer) return stop();
    if (t === 119) seek(0);
    set("play", "Ⅱ Pause");
    timer = setInterval(
      () => {
        t++;
        update();
        if (t === 119) stop();
      },
      1000 / +$("speed").value,
    );
  }
  try {
    scores = await datasetFor("./assimilation/scores.json");
    Surface.transport($, () => t, seek);
    $("play").onclick = play;
    $("speed").onchange = () => {
      if (timer) {
        stop();
        play();
      }
    };
    $("ring").onclick = (e) => {
      $("site").value = Math.min(
        39,
        Math.floor((40 * e.offsetX) / $("ring").clientWidth),
      );
      $("site").onchange();
    };
    $("site").onchange = () => {
      j = +$("site").value;
      update();
    };
    $("case").onchange = () => load().catch(msg);
    $("method").onchange = $("alt").onchange = compare;
    window.addEventListener("screen", () =>
      currentScreen === "research" ? update() : stop(),
    );
    new ResizeObserver(() => {
      if (currentScreen === "research" && data) chart();
    }).observe($("chart"));
    await load();
  } catch (e) {
    console.error(e);
    msg();
  }
})();
