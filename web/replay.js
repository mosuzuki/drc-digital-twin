// Presentation of frozen reports and supplied grids. No epidemiological inference.
(() => {
  const $ = (id) => document.getElementById(id),
    set = (id, v) => ($(id).textContent = v);
  const make = (tag, msg) => {
    const n = document.createElement(tag);
    n.textContent = msg;
    return n;
  };
  const opt = (id, items) =>
    $(id).replaceChildren(...items.map(([v, s]) => new Option(s, v)));
  const fmt = (n) =>
    n == null ? "—" : n.toLocaleString("en", { maximumFractionDigits: 2 });
  const day = (d) =>
    new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  const get = async (file) => {
    const r = await fetch("./replay/" + file);
    if (!r.ok) throw Error(file + " unavailable");
    return r.json();
  };
  const palette = {
    observed: "#b6421b",
    estimated: "#086c99",
    forecast: "#7742ab",
  };
  const country = [11.9, -13.6, 31.4, 5.6],
    scene = $("scene"),
    curve = $("curve");
  let data,
    profiles,
    index,
    ds,
    frames,
    at = 0,
    metric = 0,
    selected = "COD",
    level = "zones",
    view,
    playing = false,
    timer,
    token = 0;
  let model = null,
    raster = null,
    external,
    reader,
    prior = null,
    fadeStart = 0,
    fadeId = 0,
    scaleMax = 1,
    plotPos = [],
    pending = false;
  const synthetic = () => model?.value_kind === "synthetic",
    phase = () => (model ? frames[at].phase : "observed");
  const activeColor = () => palette[phase()],
    geometry = new Map(),
    byId = new Map();
  const value = (f, id) => f?.values?.[id]?.[metric] ?? null;
  const current = (id) => value(frames[at], id);
  const stat = () => $("field").value,
    member = () => Number($("model").value);
  const metricTitle = () => (model ? model.indicator : ds.indicators[metric]);
  const source = () => (model ? model.source_id : ds.credit);
  const title = () =>
    model
      ? synthetic()
        ? "DEMO · Fictional island"
        : "LOCAL · " + model.outbreak_id
      : ds.title;
  const kind = () =>
    model
      ? (synthetic() ? "DEMO · " : "LOCAL · ") +
        (phase() === "forecast" ? "Forecast" : "Reconstructed")
      : "Observed";
  const total = (f, k = member()) => f.totals[k];
  function tableSource(f, id) {
    if (model) return model.source_url;
    let file = ds.source_id;
    if (+dsv() === 1) {
      if (profiles[id].level === "zones") file = "data/cases_by_hz.csv";
      if (profiles[id].level === "provinces")
        file = "data/public_province_reports.json";
      if (metric >= 2)
        file =
          metric === 2 && f.province_source_new?.includes(id)
            ? "data/public_province_reports.json"
            : "data/sitrep_daily_notifications.csv";
    }
    return index.sources[file].source_url;
  }
  const modeName = () =>
    model ? $("field").selectedOptions[0].text : "Reported";
  function stop() {
    playing = false;
    clearTimeout(timer);
    set("play", "▶ Play");
  }
  function fail(e) {
    stop();
    set("notice", e.message);
    console.error(e);
  }
  function projectFeature(r) {
    if (geometry.has(r.id)) return geometry.get(r.id);
    const path = new Path2D(),
      box = [Infinity, Infinity, -Infinity, -Infinity];
    let biggest = 0,
      center;
    for (const poly of r.geometry.type === "Polygon"
      ? [r.geometry.coordinates]
      : r.geometry.coordinates)
      for (const ring of poly) {
        path.moveTo(ring[0][0], -ring[0][1]);
        let x = 0,
          y = 0;
        for (const [lon, lat] of ring) {
          path.lineTo(lon, -lat);
          x += lon;
          y += lat;
          box[0] = Math.min(box[0], lon);
          box[2] = Math.max(box[2], lon);
          box[1] = Math.min(box[1], lat);
          box[3] = Math.max(box[3], lat);
        }
        path.closePath();
        if (ring.length > biggest) {
          center = [x / ring.length, y / ring.length];
          biggest = ring.length;
        }
      }
    const g = { path, box, center };
    geometry.set(r.id, g);
    return g;
  }
  function fit(bounds) {
    const [w, s, e, n] = bounds;
    view = { x: (w + e) / 2, y: (s + n) / 2, w: e - w, h: n - s, z: 1 };
  }
  function focus() {
    if (model) fit(model.bounds);
    else if (+dsv() === 0) fit([27.7, -1.37, 30.55, 1.67]);
    else fit([23, -1.6, 31.4, 5]);
  }
  function dsv() {
    return $("outbreak").value;
  }
  function initCanvas(c) {
    const w = c.clientWidth,
      h = c.clientHeight,
      r = Math.min(devicePixelRatio || 1, 2);
    if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) {
      c.width = Math.round(w * r);
      c.height = Math.round(h * r);
    }
    const ctx = c.getContext("2d");
    ctx.setTransform(r, 0, 0, r, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }
  function projection() {
    const w = scene.clientWidth,
      h = scene.clientHeight,
      k = Math.min((w - 22) / view.w, (h - 18) / view.h) * view.z;
    return {
      w,
      h,
      k,
      x: (v) => w / 2 + (v - view.x) * k,
      y: (v) => h / 2 - (v - view.y) * k,
      lon: (x) => view.x + (x - w / 2) / k,
      lat: (y) => view.y - (y - h / 2) / k,
    };
  }
  function visible(g, p) {
    let [w, s, e, n] = g.box;
    return p.x(w) < p.w && p.x(e) > 0 && p.y(n) < p.h && p.y(s) > 0;
  }
  const ramp = Surface.ramp;
  const fiery = [
    [255, 235, 180],
    [255, 170, 74],
    [237, 89, 39],
    [170, 36, 41],
    [90, 12, 49],
  ];
  const blue = [
      [221, 249, 242],
      [81, 205, 198],
      [14, 136, 188],
      [16, 47, 111],
    ],
    purple = [
      [245, 230, 254],
      [210, 125, 212],
      [132, 62, 174],
      [54, 19, 94],
    ];
  function color(v) {
    if (v == null) return "#e5eaeb";
    if (v < 0) return "#4573a6";
    if (v === 0 && !model) return "#fffefa";
    const max = scaleMax * Number($("range").value);
    return model
      ? ramp(v, max, phase() === "estimated" ? blue : purple)
      : ramp(Math.sqrt(v / max), 1, fiery);
  }
  function cell(v, i) {
    const a = v[member()],
      f = stat();
    if (a.value[i] == null || a.value[i] === -1) return a.value[i];
    if (f === "width") return a.upper_interval[i] - a.lower_interval[i];
    if (f === "difference")
      return v.some((m) => m.value[i] == null || m.value[i] === -1)
        ? -1
        : Math.max(...v.map((m) => m.value[i])) -
            Math.min(...v.map((m) => m.value[i]));
    return a[f][i];
  }
  function paintField(c, p, alpha) {
    const [w, s, e, n] = model.bounds,
      cols = model.width,
      rows = model.height;
    const dx = (e - w) / cols,
      dy = (n - s) / rows,
      vals = Array(cols * rows);
    const x = (i) => Math.round(p.x(w + i * dx)),
      y = (j) => Math.round(p.y(n - j * dy));
    for (let j = 0; j < rows; j++)
      for (let i = 0; i < cols; i++) {
        if (x(i + 1) < 0 || x(i) > p.w || y(j + 1) < 0 || y(j) > p.h) continue;
        const a = i + j * cols;
        let v = cell(raster, a);
        vals[a] = v;
        if (v === null) continue;
        if (prior && alpha < 1 && v >= 0) {
          const old = cell(prior, a);
          if (old != null && old >= 0) v = v * alpha + old * (1 - alpha);
        }
        c.fillStyle = v === -1 ? "#8a989e" : color(v);
        c.fillRect(x(i), y(j), x(i + 1) - x(i), y(j + 1) - y(j));
      }
    c.beginPath();
    for (let j = 0; j < rows; j++)
      for (let i = 0; i < cols; i++) {
        const a = i + j * cols,
          v = vals[a];
        if (v == null || v === -1) continue;
        const line = (adj, ax, ay, bx, by) => {
          const mask = adj == null || adj === -1;
          if (
            (mask && $("edges").checked) ||
            (!mask &&
              $("contours").checked &&
              [0.25, 0.5, 0.75].some(
                (q) =>
                  v >= scaleMax * +$("range").value * q !==
                  adj >= scaleMax * +$("range").value * q,
              ))
          ) {
            c.moveTo(x(ax), y(ay));
            c.lineTo(x(bx), y(by));
          }
        };
        line(i ? vals[a - 1] : null, i, j, i, j + 1);
        line(j ? vals[a - cols] : null, i, j, i + 1, j);
        if (i === cols - 1 || vals[a + 1] == null || vals[a + 1] === -1)
          line(i === cols - 1 ? null : vals[a + 1], i + 1, j, i + 1, j + 1);
        if (j === rows - 1 || vals[a + cols] == null || vals[a + cols] === -1)
          line(null, i, j + 1, i + 1, j + 1);
      }
    c.strokeStyle = "#102e49b0";
    c.lineWidth = 1;
    c.stroke();
  }
  function map(alpha = 1) {
    if (!scene.clientWidth) return;
    if (!frames || !view || !scene.clientWidth) return;
    const { ctx: c, w, h } = initCanvas(scene),
      p = projection();
    c.textAlign = "left";
    c.fillStyle = "#deebf1";
    c.fillRect(0, 0, w, h);
    c.strokeStyle = "#acc5d24a";
    c.lineWidth = 1;
    c.beginPath();
    for (let i = 0; i < w; i += 55) {
      c.moveTo(i, 0);
      c.lineTo(i, h);
    }
    for (let i = 0; i < h; i += 55) {
      c.moveTo(0, i);
      c.lineTo(w, i);
    }
    c.stroke();
    const opacity = +$("opacity").value / 100;
    const layer = (list, fill, stroke, lineWidth) => {
      c.save();
      c.translate(p.x(0), p.y(0));
      c.scale(p.k, p.k);
      c.lineWidth = lineWidth / p.k;
      for (const r of list) {
        const g = projectFeature(r);
        if (!visible(g, p)) continue;
        if (fill) {
          const paint = fill(r);
          if (paint) {
            c.fillStyle = paint;
            c.fill(g.path, "evenodd");
          }
        }
        if (stroke) {
          c.strokeStyle = stroke;
          c.stroke(g.path);
        }
      }
      c.restore();
    };
    const bg = $("backdrop").value;
    if (!synthetic()) {
      layer(data.provinces, () => color(null), null, 0);
      if (bg) {
        const maxima = {
          population: 1e6,
          density: 600,
          rwi: 1,
          facilities: 180,
          settlements: 300,
        };
        layer(
          data.zones,
          (r) => {
            let v = profiles[r.id].metrics[bg];
            return v == null
              ? null
              : ramp(
                  bg === "rwi" ? (v + 2) / 4 : Math.sqrt(v / maxima[bg]),
                  1,
                  [
                    [233, 246, 245],
                    [39, 135, 132],
                  ],
                );
          },
          null,
          0,
        );
      }
      if (!model) {
        c.globalAlpha = opacity;
        layer(
          data.zones,
          (r) => (current(r.id) == null ? null : color(current(r.id))),
          null,
          0,
        );
        c.globalAlpha = 1;
      }
    }
    if (model && raster) {
      c.globalAlpha = opacity;
      paintField(c, p, alpha);
      c.globalAlpha = 1;
    }
    if (!synthetic()) {
      if ($("edges").checked) {
        if (level !== "provinces")
          layer(
            data[level],
            null,
            "#70899285",
            level === "areas" ? 0.36 : 0.68,
          );
        layer(data.provinces, null, "#637b89", 1.15);
      }
      if (selected !== "COD") layer([byId.get(selected)], null, "#062c42", 2.8);
      if ($("labels").checked) {
        const taken = [];
        const label = (r, msg, size, ink) => {
          const [x, y] = projectFeature(r).center,
            X = p.x(x),
            Y = p.y(y);
          c.lineJoin = "round";
          c.font = "600 " + size + "px Arial";
          const half = c.measureText(msg).width / 2 + 4;
          if (
            X < half ||
            X > w - half ||
            Y < 48 ||
            Y > h - 22 ||
            taken.some(
              ([u, v, a]) => Math.abs(X - u) < a + half && Math.abs(Y - v) < 18,
            )
          )
            return;
          c.textAlign = "center";
          c.lineWidth = 3;
          c.strokeStyle = "#ffffffec";
          c.strokeText(msg, X, Y);
          c.fillStyle = ink;
          c.fillText(msg, X, Y);
          taken.push([X, Y, half]);
        };
        if (!model)
          for (const r of data.zones
            .filter((r) => current(r.id) > 0)
            .sort((a, b) => current(b.id) - current(a.id)))
            label(r, r.name + "  " + fmt(current(r.id)), 12, "#441c19");
        for (const r of data.provinces)
          label(r, r.name.toUpperCase(), 11, "#536f7e");
      }
      if (w > 720 && h > 320 && view.w / view.z < 16 && !model) {
        c.save();
        c.translate(w - 148, h - 165);
        c.fillStyle = "#ffffffdb";
        c.beginPath();
        c.roundRect(0, 0, 134, 140, 6);
        c.fill();
        c.translate(8, 8);
        c.scale(6, 6);
        c.translate(-12, 5.8);
        for (const r of data.provinces) {
          const path = projectFeature(r).path;
          c.fillStyle = "#b9ccd4";
          c.fill(path, "evenodd");
          c.strokeStyle = "#f1f5f7";
          c.lineWidth = 0.1;
          c.stroke(path);
        }
        c.beginPath();
        c.rect(12, -6, 20, 20);
        c.clip();
        c.lineWidth = 0.25;
        c.strokeStyle = "#b6421b";
        c.strokeRect(p.lon(0), -p.lat(0), w / p.k, h / p.k);
        c.restore();
      }
    } else if ($("labels").checked) {
      c.fillStyle = "#374f63";
      c.font = "600 12px Arial";
      c.fillText("FICTIONAL GEOGRAPHY   /   DISPLAY TEST", 15, 24);
    }
  }
  function key() {
    const n = $("map-key");
    n.replaceChildren();
    n.append(
      make(
        "b",
        model ? modeName() + " · " + model.unit : metricTitle() + " · HZ",
      ),
    );
    const swatches = make("div", ""),
      max = scaleMax * +$("range").value;
    if (model) {
      swatches.style.cssText =
        "width:180px;height:9px;margin:4px 0;background:linear-gradient(to right," +
        Array.from({ length: 10 }, (_, i) => color((max * i) / 9)).join(",") +
        ")";
    } else
      for (let i = 0; i < 6; i++) {
        const b = make("i", "");
        b.style.background = color(max * (i / 5) ** 2);
        swatches.append(b);
      }
    const axis = make("small", "");
    axis.append(
      make("span", "0"),
      make("span", fmt(max * (model ? 0.5 : 0.25))),
      make("span", fmt(max) + "+"),
    );
    n.append(
      swatches,
      axis,
      make(
        "div",
        model
          ? "Grey = missing · native cells"
          : "Grey = missing · white = 0" +
              (+dsv() === 0 && !metric ? " · blue = revision" : ""),
      ),
    );
    if (!synthetic() && $("backdrop").value)
      n.append(
        make(
          "div",
          "Teal = HZ context · " + $("backdrop").selectedOptions[0].text,
        ),
      );
    if (model && $("contours").checked)
      n.append(make("div", "Contours · 25 / 50 / 75% of scale"));
  }

  function series(f) {
    if (!model) return value(f, selected);
    return total(f).value;
  }
  function chart() {
    if (!$("curve").clientWidth) return;
    if (!frames || !curve.clientWidth) return;
    const { ctx: c, w, h } = initCanvas(curve),
      L = 51,
      R = w - 12,
      T = 10,
      B = h - 24;
    const times = frames.map((f) => Date.parse(f.reference_date)),
      span = times.at(-1) - times[0] || 1;
    plotPos = times.map((t) => L + ((R - L) * (t - times[0])) / span);
    const values = frames.map(series),
      nums = values.filter((v) => v != null);
    const high = Math.max(
        1,
        ...nums,
        ...(model ? frames.map((f) => total(f).upper_interval ?? 0) : []),
      ),
      low = Math.min(0, ...nums);
    const y = (v) => B - ((v - low) / (high - low)) * (B - T);
    c.font = "11px Arial";
    c.textAlign = "right";
    c.fillStyle = "#566c7d";
    for (const n of [low, (high + low) / 2, high]) {
      c.fillText(
        n > 9999 ? (n / 1000).toFixed(1) + "k" : fmt(n),
        L - 6,
        y(n) + 3,
      );
      c.fillStyle = "#dfebef";
      c.fillRect(L, y(n), R - L, 1);
      c.fillStyle = "#566c7d";
    }
    const bars = !model && ((+dsv() === 0 && metric === 0) || metric > 1);
    const bar = Math.max(
      1,
      Math.min(16, ((R - L) / span) * 86400000 * (+dsv() === 0 ? 5 : 0.8)),
    );
    for (let i = 0; i < frames.length; i++) {
      const x = plotPos[i],
        f = frames[i],
        a = values[i],
        b = values[i - 1],
        ink = palette[f.phase || "observed"];
      if (a == null) {
        c.fillStyle = "#b4c5ce";
        c.fillRect(x - 1, B - 2, 2, 3);
        continue;
      }
      c.strokeStyle = ink;
      c.fillStyle = a < 0 ? "#4573a6" : ink;
      if (bars)
        c.fillRect(
          x - bar / 2,
          Math.min(y(a), y(0)),
          bar,
          Math.max(1, Math.abs(y(a) - y(0))),
        );
      else if (
        i &&
        b != null &&
        (model || +dsv() === 0 || times[i] - times[i - 1] === 86400000)
      ) {
        const u = plotPos[i - 1];
        if (
          model &&
          total(f).upper_interval != null &&
          total(frames[i - 1]).upper_interval != null
        ) {
          const left = total(frames[i - 1]),
            right = total(f);
          c.fillStyle = ink + "33";
          c.beginPath();
          c.moveTo(u, y(left.upper_interval));
          c.lineTo(x, y(right.upper_interval));
          c.lineTo(x, y(right.lower_interval));
          c.lineTo(u, y(left.lower_interval));
          c.closePath();
          c.fill();
        }
        c.beginPath();
        c.lineWidth = 2;
        c.setLineDash(f.phase === "forecast" ? [5, 3] : []);
        c.moveTo(u, y(b));
        c.lineTo(x, y(a));
        c.stroke();
        c.setLineDash([]);
      } else {
        c.fillRect(x - 1, y(a) - 1, 3, 3);
      }
    }
    if (!nums.length) {
      c.textAlign = "center";
      c.fillStyle = "#44596a";
      c.fillText("No series at this reporting level", (L + R) / 2, 40);
    }
    const ticks = Math.min(frames.length - 1, Math.max(1, Math.floor(w / 150)));
    for (let j = 0; j <= ticks; j++) {
      const i = Math.round((j * (frames.length - 1)) / (ticks || 1));
      c.textAlign = j === 0 ? "left" : j === ticks ? "right" : "center";
      c.fillStyle = "#567082";
      c.fillText(day(frames[i].reference_date), plotPos[i], B + 18);
    }
    c.fillStyle = "#112b43";
    c.fillRect(plotPos[at] - 1, T - 5, 2, B - T + 7);
    if (values[at] != null) {
      c.beginPath();
      c.arc(plotPos[at], y(values[at]), 4.5, 0, 2 * Math.PI);
      c.fill();
      c.strokeStyle = "white";
      c.lineWidth = 1.5;
      c.stroke();
    }
  }
  function facts() {
    const f = frames[at],
      p = profiles[selected],
      name = selected === "COD" ? "DRC" : p.name;
    const rows = $("numbers"),
      rank = $("ranking"),
      profile = $("profile");
    rows.replaceChildren();
    rank.replaceChildren();
    profile.replaceChildren();
    set("cutoff", day(f.reference_date));
    set("kind", kind());
    set(
      "scope",
      model
        ? model.models[member()].model_id
        : selected === "COD"
          ? +dsv() === 0
            ? "DRC · 29 zones"
            : "DRC · national"
          : name,
    );
    $("region").hidden = !!synthetic();
    const number = (n, msg) => {
      const box = make("div", "");
      box.append(make("strong", fmt(n)), make("span", msg));
      rows.append(box);
    };
    if (model) {
      const v = total(f);
      number(
        v.value,
        model.aggregation_method === "supplied aggregate"
          ? model.unit
          : "Point total · valid cells",
      );
      set(
        "report-quality",
        model.quality_flag + " · " + model.validation_status,
      );
      const m = model.models[member()];
      rank.append(
        make("b", model.indicator + " · " + model.unit),
        make(
          "p",
          model.width + " × " + model.height + " · " + model.spatial_resolution,
        ),
        make("p", "Model v" + m.model_version + " · " + m.model_output_id),
        make("p", "Generated " + model.generated_at),
      );
      if (v.lower_interval != null)
        rank.append(
          make(
            "p",
            interval() +
              " · " +
              fmt(v.lower_interval) +
              " – " +
              fmt(v.upper_interval),
          ),
        );
      if (model.forecast_origin)
        rank.append(make("p", "Forecast origin · " + model.forecast_origin));
      rank.append(
        make(
          "p",
          "Curve shows the supplied whole-grid series. No allocation to regions.",
        ),
      );
    } else {
      number(
        current(selected),
        selected === "COD"
          ? ds.indicators[metric]
          : "Selected · " +
              (level === "zones"
                ? "zone"
                : level === "areas"
                  ? "area"
                  : "province"),
      );
      if (selected !== "COD") number(current("COD"), "DRC · reports");
      else if (metric === 0)
        number(f.values.COD[1], +dsv() === 0 ? "Cumulative" : "Deaths");
      const zones = data.zones
        .filter((r) => current(r.id) != null)
        .sort((a, b) => current(b.id) - current(a.id));
      const sum = zones.reduce((a, r) => a + current(r.id), 0);
      set(
        "report-quality",
        ds.case_definition +
          " · " +
          zones.length +
          " mapped zones" +
          (sum !== current("COD") && zones.length
            ? " (sum " + fmt(sum) + ")"
            : "") +
          " · " +
          (selected !== "COD" && current(selected) == null
            ? "No value for this unit. "
            : "") +
          f.quality_flag +
          ".",
      );
      if (selected === "COD") {
        rank.append(make("b", "Health Zones · highest reported"));
        const max = current(zones[0]?.id) || 1;
        for (const r of zones.slice(0, 5)) {
          const b = make("button", r.name),
            v = current(r.id),
            bar = make("i", "");
          bar.style.width = Math.max(0, (v / max) * 78) + "px";
          b.append(bar, make("em", fmt(v)));
          b.onclick = () => {
            level = "zones";
            $("borders").value = level;
            regions(r.id);
            render();
          };
          rank.append(b);
        }
        if (!zones.length)
          rank.append(
            make("p", "No mapped Health Zone values for this cutoff."),
          );
      } else rank.hidden = true;
    }
    rank.hidden = !model && selected !== "COD";
    if (selected !== "COD" && !synthetic()) {
      const children =
        level === "areas"
          ? []
          : data[level === "zones" ? "areas" : "zones"].filter(
              (r) => profiles[r.id].parent_id === p.id,
            );
      profile.append(
        make(
          "b",
          "Virtual DRC · " +
            (profiles[p.parent_id]?.name || "DRC") +
            (children.length ? " · " + children.length + " subunits" : ""),
        ),
      );
      for (const [k, label] of [
        ["population", "WorldPop 2025"],
        ["density", "People / km²"],
        ["rwi", "RWI"],
        ["facilities", "Listed facilities"],
        ["settlements", "Named settlements"],
      ]) {
        const line = make("div", label);
        line.append(make("span", fmt(p.metrics[k])));
        profile.append(line);
      }
      const r = byId.get(p.id);
      const counts = ["f", "m"].map((sex) =>
        data.strata.reduce(
          (sum, t, i) => sum + (t.sex === sex ? r.population[i] : 0),
          0,
        ),
      );
      const children5 = data.strata.reduce(
        (sum, t, i) => sum + (t.age_start < 5 ? r.population[i] : 0),
        0,
      );
      profile.append(
        make(
          "p",
          "Under 5 · " +
            fmt(Math.round(children5)) +
            " / Female · " +
            fmt(Math.round(counts[0])) +
            " / Male · " +
            fmt(Math.round(counts[1])),
        ),
      );
      const link = make("a", "Open regional atlas →");
      link.href = "#virtual-drc";
      link.onclick = () =>
        window.dispatchEvent(new CustomEvent("atlas-focus", { detail: p }));
      profile.append(
        make(
          "p",
          "GRID3 v9 · current context only. Historical match unverified. No rates.",
        ),
        link,
      );
    }
    set("series-label", metricTitle() + " · " + (model ? "whole grid" : name));
    set(
      "curve-note",
      model
        ? (model.forecast_origin
            ? "Blue · reconstructed   /   purple dashed · forecast   /   "
            : "") +
            (total(f).lower_interval != null
              ? interval()
              : "No aggregate interval")
        : +dsv() === 0
          ? "Report cutoffs · revisions retained · not onset incidence"
          : "Grey ticks = missing · reports by cutoff",
    );
    $("citation").href = tableSource(f, selected);
    set("citation", source() + " ↗");
    $("citation").title = f.source || source();
    $("map-source").hidden = !!model || +dsv() === 0;
    if (!model) $("map-source").href = tableSource(f, data.zones[0].id);
    set(
      "period",
      model
        ? model.time_resolution +
            " · " +
            model.spatial_resolution +
            " · " +
            model.aggregation_method
        : (f.report_no ? f.report_no + " · " : "") +
            "Cutoff " +
            f.reference_date +
            " · Published " +
            (f.reporting_date || "unknown") +
            " · " +
            ds.time_resolution,
    );
  }
  function interval() {
    return (
      (model.interval_level ? fmt(model.interval_level * 100) + "% " : "") +
      (model.interval_type || "No interval")
    );
  }
  function regions(id = "COD") {
    selected = id;
    const listed = [...data[level]].sort((a, b) =>
      a.name.localeCompare(b.name),
    );
    opt("region", [
      ["COD", "All reports · DRC"],
      ...listed.map((r) => [
        r.id,
        r.name + (r.province ? " · " + r.province : ""),
      ]),
    ]);
    $("region").value = selected;
  }
  function render() {
    const f = frames[at];
    $("tip").hidden = true;
    $("time").value = at;
    $("jump").value = f.reference_date;
    set("counter", at + 1 + " / " + frames.length);
    $("replay").style.setProperty("--accent", activeColor());
    for (const b of $("layers").children) {
      const layer = b.dataset.layer;
      const uncertainty = layer === "uncertainty";
      b.disabled = uncertainty
        ? !model || (!model.interval_type && model.models.length < 2)
        : model
          ? !frames.some((x) => x.phase === layer)
          : layer !== "observed";
      const active = uncertainty ? !!model && stat() !== "value" : phase() === layer;
      b.classList.toggle("active", active);
      b.setAttribute("aria-pressed", String(active));
    }
    set(
      "attribution",
      synthetic()
        ? "DEMO · synthetic values only"
        : "GRID3 / CIESIN / DRC Ministry of Health · CC BY 4.0 · display boundaries",
    );
    facts();
    key();
    chart();
    map();
  }
  async function seek(i, animate = false) {
    const seq = ++token;
    i = Math.max(0, Math.min(frames.length - 1, i));
    pending = true;
    try {
      const next = model ? await reader(i) : null;
      if (token !== seq) return;
      cancelAnimationFrame(fadeId);
      prior =
        animate &&
        $("fade").checked &&
        i === at + 1 &&
        phase() === frames[i].phase
          ? raster
          : null;
      raster = next;
      at = i;
      render();
      if (prior) {
        fadeStart = performance.now();
        const tick = (t) => {
          const a = Math.min(
            1,
            Math.max(
              0,
              (t - fadeStart) /
                Math.min(280, 420 / parseFloat($("speed").value)),
            ),
          );
          map(a);
          if (a < 1) fadeId = requestAnimationFrame(tick);
        };
        tick(fadeStart);
      }
    } catch (e) {
      if (seq === token) {
        fail(e);
        $("time").value = at;
      }
    } finally {
      if (seq === token) pending = false;
    }
  }
  function calculateScale() {
    scaleMax = model
      ? model.scale_max
      : Math.max(
          1,
          ...frames.map((f) =>
            Math.max(
              0,
              ...Object.entries(f.values)
                .filter(([k]) => profiles[k].level === "zones")
                .map(([, a]) => a[metric] ?? 0),
            ),
          ),
        );
  }
  function configure(m, load) {
    model = m;
    reader = load;
    frames = m.frames;
    raster = null;
    opt(
      "model",
      m.models.map((x, i) => [i, x.model_id + " · v" + x.model_version]),
    );
    opt("field", [
      ["value", "Point estimate"],
      ...(m.interval_type
        ? [
            ["lower_interval", "Lower bound"],
            ["upper_interval", "Upper bound"],
            ["width", "Interval width"],
          ]
        : []),
      ...(m.models.length > 1
        ? [["difference", "Model spread · max − min"]]
        : []),
    ]);
    set(
      "surface-badge",
      synthetic()
        ? "SYNTHETIC · DEMO"
        : "LOCAL PREVIEW · " + m.validation_status,
    );
    set(
      "surface-note",
      interval() + " · " + m.unit + " · " + m.spatial_resolution,
    );
  }
  async function choose(initial = false) {
    stop();
    cancelAnimationFrame(fadeId);
    const generation = ++token;
    pending = true;
    $("tip").hidden = true;
    set("notice", "Loading frames…");
    $("studio").hidden = true;
    const i = +dsv(),
      params = new URLSearchParams(initial ? location.search : "");
    model = null;
    raster = null;
    reader = null;
    if (i < 2) {
      ds = index.datasets[i];
      const rows = (await Promise.all(ds.files.map(get))).flat();
      if (token !== generation) return;
      frames = rows;
      opt(
        "indicator",
        ds.indicators.map((v, i) => [i, v]),
      );
    } else if (i === 2) {
      const m = Surface.validate(await get("island.manifest.json"));
      if (token !== generation) return;
      configure(m, Surface.reader(m));
    } else configure(external.m, external.load);
    for (const id of [
      "indicator",
      "backdrop",
      "country",
      "borders",
      "focus",
      "labels",
      "contours",
      "fade",
    ])
      $(id).disabled =
        id === "indicator"
          ? !!model
          : ["contours", "fade"].includes(id)
            ? !model
            : !!synthetic();
    document.querySelector(".viewport-left").hidden = !!synthetic();
    $("surface-tools").hidden = !model;
    $("indicator").hidden = !!model;
    set(
      "availability",
      model
        ? "Visual fades between supplied frames"
        : "No reviewed DRC model surfaces registered.",
    );
    $("time").max = frames.length - 1;
    $("jump").min = frames[0].reference_date;
    $("jump").max = frames.at(-1).reference_date;
    for (const [id, def] of Object.entries({
      borders: "zones",
      indicator: "0",
      range: "1",
      backdrop: "",
      field: "value",
      model: "0",
      speed: "1×",
    })) {
      const target = params.get(id) || def;
      if ([...$(id).options].some((o) => o.value === target))
        $(id).value = target;
    }
    $("opacity").value = params.get("opacity") || 95;
    for (const id of ["labels", "edges", "contours", "fade"])
      $(id).checked = params.has(id)
        ? params.get(id) === "true"
        : id !== "contours";
    metric = Number($("indicator").value);
    level = $("borders").value;
    const id = params.get("region");
    regions(!synthetic() && profiles[id]?.level === level ? id : "COD");
    focus();
    const v = (params.get("view") || "").split(",").map(Number);
    if (
      v.length === 5 &&
      v.every(Number.isFinite) &&
      v[2] > 0 &&
      v[3] > 0 &&
      v[4] >= 0.15 &&
      v[4] <= 80
    )
      view = { x: v[0], y: v[1], w: v[2], h: v[3], z: v[4] };
    calculateScale();
    const jump = frames.findIndex(
      (f) => f.reference_date === params.get("date"),
    );
    const start =
      jump >= 0
        ? jump
        : i === 0
          ? 40
          : i === 1
            ? frames.length - 1
            : i === 2
              ? 16
              : 0;
    $("studio").hidden = false;
    set("notice", "");
    at = start;
    await seek(start);
  }

  function haltAndSeek(i) {
    stop();
    seek(i);
  }
  async function advance() {
    if (!playing) return;
    if (at === frames.length - 1) {
      stop();
      return;
    }
    await seek(at + 1, true);
    if (playing)
      timer = setTimeout(advance, 650 / parseFloat($("speed").value));
  }
  $("play").onclick = async () => {
    if (playing) return stop();
    if (pending) return;
    playing = true;
    set("play", "Ⅱ Pause");
    if (at === frames.length - 1) await seek(0);
    timer = setTimeout(advance, 350);
  };
  Surface.transport($,()=>at,haltAndSeek);
  $("jump").onchange = (e) => {
    const d = e.target.value;
    const i = frames.findIndex((f) => f.reference_date >= d);
    haltAndSeek(i < 0 ? frames.length - 1 : i);
    set(
      "notice",
      frames.some((f) => f.reference_date === d)
        ? ""
        : "No frame for this date. Snapped to the next available cutoff or series limit.",
    );
  };
  curve.onclick = (e) => {
    const x = e.clientX - curve.getBoundingClientRect().left;
    haltAndSeek(
      plotPos.reduce(
        (k, u, i) => (Math.abs(x - u) < Math.abs(x - plotPos[k]) ? i : k),
        0,
      ),
    );
  };
  for (const b of $("layers").children)
    b.onclick = () => {
      if (!model) return;
      const layer = b.dataset.layer;
      if (layer === "uncertainty") {
        $("field").value = stat() === "value"
          ? (model.interval_type ? "width" : "difference")
          : "value";
        render();
      } else {
        $("field").value = "value";
        haltAndSeek(phase() === layer ? at : frames.findIndex(f => f.phase === layer));
      }
    };
  $("outbreak").onchange = () => choose().catch(fail);
  for (const a of document.querySelectorAll("[data-open]"))
    a.onclick = () => {
      if(!index){$("outbreak").value=a.dataset.open;return;}
      $("outbreak").value = a.dataset.open;
      choose().catch(fail);
    };
  $("indicator").onchange = () => {
    metric = +$("indicator").value;
    calculateScale();
    render();
  };
  $("borders").onchange = () => {
    level = $("borders").value;
    regions();
    render();
  };
  $("region").onchange = () => {
    selected = $("region").value;
    render();
  };
  for (const id of [
    "model",
    "field",
    "contours",
    "edges",
    "labels",
    "range",
    "backdrop",
    "opacity",
  ])
    $(id).oninput = () => render();
  $("country").onclick = () => {
    fit(country);
    map();
  };
  $("focus").onclick = () => {
    focus();
    map();
  };
  function zoom(r, x = scene.clientWidth / 2, y = scene.clientHeight / 2) {
    const p = projection(),
      lon = p.lon(x),
      lat = p.lat(y);
    view.z = Math.max(0.15, Math.min(80, view.z * r));
    const q = projection();
    view.x += lon - q.lon(x);
    view.y += lat - q.lat(y);
    map();
  }
  $("plus").onclick = () => zoom(1.5);
  $("minus").onclick = () => zoom(1 / 1.5);
  scene.onwheel = (e) => {
    e.preventDefault();
    zoom(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.offsetX, e.offsetY);
  };
  function hit(x, y, which) {
    const p = projection(),
      lon = p.lon(x),
      lat = p.lat(y);
    const c = scene.getContext("2d");
    c.save();
    c.resetTransform();
    const r = data[which].find((r) => {
      const { box: b, path } = projectFeature(r);
      return (
        lon >= b[0] &&
        lon <= b[2] &&
        lat >= b[1] &&
        lat <= b[3] &&
        c.isPointInPath(path, lon, -lat, "evenodd")
      );
    });
    c.restore();
    return r;
  }
  let drag;
  scene.onpointerdown = (e) => {
    scene.setPointerCapture(e.pointerId);
    drag = [e.clientX, e.clientY, view.x, view.y];
    $("tip").hidden = true;
  };
  scene.onpointermove = (e) => {
    if (drag) {
      view.x = drag[2] - (e.clientX - drag[0]) / projection().k;
      view.y = drag[3] + (e.clientY - drag[1]) / projection().k;
      map();
      return;
    }
    const x = e.offsetX,
      y = e.offsetY,
      p = projection();
    let msg = "";
    if (model && raster) {
      const [w, s, a, n] = model.bounds,
        i = Math.floor(((p.lon(x) - w) / (a - w)) * model.width),
        j = Math.floor(((n - p.lat(y)) / (n - s)) * model.height);
      if (i >= 0 && i < model.width && j >= 0 && j < model.height) {
        const z = cell(raster, i + j * model.width);
        if (z != null) msg = z === -1 ? "Missing" : fmt(z) + " " + model.unit;
      }
    } else {
      const r = hit(x, y, "zones");
      if (r)
        msg =
          r.name +
          " · " +
          (current(r.id) == null ? "No report" : fmt(current(r.id)));
    }
    const tip = $("tip");
    tip.hidden = !msg;
    tip.textContent = msg;
    tip.style.left =
      Math.max(2, Math.min(x + 14, p.w - tip.offsetWidth - 5)) + "px";
    tip.style.top = Math.max(5, y - 43) + "px";
  };
  scene.onpointerleave = () => ($("tip").hidden = true);
  scene.onpointercancel = () => (drag = null);
  scene.onpointerup = (e) => {
    if (
      drag &&
      Math.hypot(e.clientX - drag[0], e.clientY - drag[1]) < 4 &&
      !synthetic()
    ) {
      selected = hit(e.offsetX, e.offsetY, level)?.id || "COD";
      $("region").value = selected;
      render();
    }
    drag = null;
  };
  $("full").onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await $("replay").requestFullscreen();
    } catch {
      set("notice", "Fullscreen is unavailable in this browser.");
    }
  };
  for (const [id, target] of [
    ["options", "options-panel"],
    ["save", "export-tools"],
  ])
    $(id).onclick = () => ($(target).hidden = !$(target).hidden);
  function settings() {
    const fields = [
      "outbreak",
      "borders",
      "region",
      "indicator",
      "model",
      "field",
      "range",
      "opacity",
      "backdrop",
      "speed",
    ];
    return {
      ...Object.fromEntries(fields.map((id) => [id, $(id).value])),
      ...Object.fromEntries(
        ["labels", "edges", "contours", "fade"].map((id) => [
          id,
          $(id).checked,
        ]),
      ),
      date: frames[at].reference_date,
      view: [view.x, view.y, view.w, view.h, view.z].join(","),
    };
  }
  $("share").onclick = async () => {
    if (+dsv() === 3)
      return set(
        "notice",
        "Local inputs cannot be shared by URL. Export view JSON instead.",
      );
    const url = new URL(location.href);
    url.search = new URLSearchParams(settings());
    url.hash = "replay";
    try {
      await navigator.clipboard.writeText(url.href);
      set("notice", "View link copied.");
    } catch {
      set("notice", url.href);
    }
  };
  function save(blob, name) {
    const a = make("a", "");
    a.href = URL.createObjectURL(blob);
    a.download = "replay-" + frames[at].reference_date + "-" + name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  function png(canvas, name) {
    stop();
    cancelAnimationFrame(fadeId);
    map();
    const out = document.createElement("canvas");
    out.width = Math.max(900, canvas.width);
    out.height = canvas.height + 120;
    const c = out.getContext("2d");
    c.fillStyle = "white";
    c.fillRect(0, 0, out.width, out.height);
    c.fillStyle = "#17374d";
    c.font = "bold 18px Arial";
    c.fillText(
      [
        title(),
        kind(),
        frames[at].reference_date,
        metricTitle(),
        model
          ? canvas === scene
            ? modeName()
            : "Grid total"
          : selected === "COD"
            ? "DRC"
            : profiles[selected].name,
      ].join("   ·   "),
      15,
      27,
      out.width - 30,
    );
    c.font = "14px Arial";
    c.fillText(
      source() + "  /  " + $("period").textContent,
      15,
      50,
      out.width - 30,
    );
    c.drawImage(canvas, 0, 63);
    c.fillText(
      model
        ? $("surface-note").textContent +
            " · " +
            $("model").selectedOptions[0].text +
            " · origin " +
            (model.forecast_origin || "—")
        : "GRID3 v9 · CC BY 4.0 · Health Zone boundaries for display only · " +
            ds.case_definition,
      15,
      out.height - 12,
      out.width - 30,
    );
    if (canvas === scene) {
      for (let i = 0; i < 100; i++) {
        c.fillStyle = color((scaleMax * +$("range").value * i) / 99);
        c.fillRect(15 + 2 * i, out.height - 45, 2, 10);
      }
      c.fillStyle = "#17374d";
      c.fillText(
        "0 – " +
          fmt(scaleMax * +$("range").value) +
          " · grey = missing" +
          (!model ? " · blue = negative revision" : ""),
        225,
        out.height - 35,
      );
    }
    out.toBlob((b) => save(b, name + ".png"));
  }
  $("png").onclick = () => png(scene, "map");
  $("plot").onclick = () => png(curve, "curve");
  $("settings").onclick = () =>
    save(
      new Blob([
        JSON.stringify(
          {
            settings: settings(),
            dataset: model?.dataset_id || ds.dataset_id,
            version: model?.data_version || ds.data_version,
            source: $("citation").href,
            model_output_id: model?.models[member()].model_output_id,
            indicator: metricTitle(),
            unit: model?.unit || "persons",
            kind: kind(),
            source_id: model?.source_id || ds.source_id,
          },
          null,
          2,
        ),
      ]),
      "settings.json",
    );
  $("csv").onclick = () => {
    const rows = [
      [
        "dataset_id",
        "reference_date",
        "reporting_date",
        "geography_id",
        "indicator",
        "unit",
        "value_kind",
        "phase",
        "value",
        "lower",
        "upper",
        "interval",
        "source",
        "quality",
        "version",
        "model_output_id",
      ],
    ];
    for (const f of frames)
      rows.push([
        model?.dataset_id || ds.dataset_id,
        f.reference_date,
        f.reporting_date,
        model ? model.geography_id : selected,
        metricTitle(),
        model
          ? model.aggregation_method.startsWith("sum")
            ? "persons"
            : model.unit
          : "persons",
        model?.value_kind || "observed",
        f.phase,
        series(f),
        model && total(f).lower_interval,
        model && total(f).upper_interval,
        model && interval(),
        tableSource(f, selected),
        f.quality_flag || model?.quality_flag,
        model?.data_version || ds.data_version,
        model?.models[member()].model_output_id,
      ]);
    const quote = (x) =>
      '"' +
      (typeof x === "string" && /^[=+@-]/.test(x) ? "'" : "") +
      String(x ?? "").replaceAll('"', '""') +
      '"';
    save(
      new Blob([rows.map((r) => r.map(quote).join(",")).join("\r\n")], {
        type: "text/csv",
      }),
      "series.csv",
    );
  };
  $("open-import").onclick = () => {
    const panel = $("validation");
    panel.hidden = !panel.hidden;
    $("open-import").setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) $("import-surface").focus();
  };
  $("import-surface").onchange = async (e) => {
    stop();
    set("import-status", "Checking frames…");
    $("import-surface").disabled = true;
    try {
      external = await Surface.open(e.target.files);
      if (!$("outbreak").querySelector('option[value="3"]'))
        $("outbreak").add(new Option("Local surface · private preview", "3"));
      $("outbreak").value = "3";
      await choose();
      set("import-status", "Files checked. No upload.");
      location.hash = "replay";
    } catch (err) {
      set("import-status", "Import rejected · " + err.message);
    } finally {
      e.target.value = "";
      e.target.disabled = false;
    }
  };
  new ResizeObserver(() => {
    if (currentScreen==="replay" && !pending && frames) {
      map();
      chart();
    }
  }).observe(scene);
  const catalogData=()=>datasetFor("./replay/catalog.json");
  onFirstScreen("library").then(catalogData).then(catalog=>{
      const recent = catalog.datasets[1].coverage,
        last = recent.last;
      set(
        "recent-coverage",
        recent.first +
          " – " +
          last.reference_date +
          " · " +
          recent.length +
          " national reports · " +
          last.report_no +
          " published " +
          last.reporting_date +
          ". Mapped cumulative counts on " +
          recent.mapped +
          " dates. No live feed.",
      );
  }).catch(e=>set("recent-coverage",e.message));
  window.addEventListener("screen",()=>{
    if(currentScreen!=="replay"){stop();cancelAnimationFrame(fadeId);}
  });
  window.addEventListener("atlas-loaded", async (e) => {
    try {
      data = e.detail.data;
      profiles = e.detail.integrated.profiles;
      for (const group of ["zones", "areas", "provinces"])
        for (const r of data[group]) byId.set(r.id, r);
      await onFirstScreen("replay");
      index = await catalogData();
      if (index.snapshot_id !== e.detail.integrated.contract.snapshot_id)
        throw Error("Data versions differ. Reload after release update.");
      const id = new URLSearchParams(location.search).get("outbreak");
      // Only explicit archive links open the preserved synthetic fixture.
      if (id === "2") $("outbreak").add(new Option("Archive · Synthetic island", "2"));
      if (["0", "1", "2"].includes(id)) $("outbreak").value = id;
      await choose(location.search.length > 0);
      $("open-import").disabled = false;
    } catch (e) {
      fail(e);
    }
  });
})();
