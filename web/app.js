"use strict";
const el = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat("en", { maximumFractionDigits: 0 });
function text(tag, value) {
  const n = document.createElement(tag);
  n.textContent = value;
  return n;
}
async function main() {
  const response = await fetch("./research.json");
  if (!response.ok) throw new Error("Research data unavailable");
  const data = await response.json();
  let records,
    paths = [],
    selected = 0;
  const canvas = el("map"),
    context = canvas.getContext("2d");
  const colors = ["#d3e8cd", "#a4cda3", "#6ea987", "#3d7c62", "#205343"];
  const sum = (values) => values.reduce((a, b) => a + b, 0);
  const value = (r) =>
    el("metric").value === "population"
      ? sum(r.population)
      : r[el("metric").value];
  for (const p of data.provinces)
    el("filter").append(new Option(p.name, p.name));
  function draw() {
    const { width, height } = canvas.getBoundingClientRect();
    if (!width) return;
    const ratio = devicePixelRatio || 1;
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    let bounds = [12, -14, 32, 6];
    if (el("filter").value) {
      bounds = [Infinity, Infinity, -Infinity, -Infinity];
      for (const record of records) {
        const polygons =
          record.geometry.type === "Polygon"
            ? [record.geometry.coordinates]
            : record.geometry.coordinates;
        for (const polygon of polygons)
          for (const ring of polygon)
            for (const [x, y] of ring) {
              bounds[0] = Math.min(bounds[0], x);
              bounds[1] = Math.min(bounds[1], y);
              bounds[2] = Math.max(bounds[2], x);
              bounds[3] = Math.max(bounds[3], y);
            }
      }
    }
    const scale = Math.min(
      (width - 24) / (bounds[2] - bounds[0]),
      (height - 24) / (bounds[3] - bounds[1]),
    );
    const project = ([x, y]) => [
      width / 2 + (x - (bounds[0] + bounds[2]) / 2) * scale,
      height / 2 - (y - (bounds[1] + bounds[3]) / 2) * scale,
    ];
    const values = records
      .map(value)
      .filter((x) => x != null)
      .sort((a, b) => a - b);
    const cuts = [0.2, 0.4, 0.6, 0.8].map(
      (q) => values[Math.floor(q * (values.length - 1))],
    );
    paths = records.map((r) => {
      const path = new Path2D();
      const polygons =
        r.geometry.type === "Polygon"
          ? [r.geometry.coordinates]
          : r.geometry.coordinates;
      for (const polygon of polygons)
        for (const ring of polygon) {
          path.moveTo(...project(ring[0]));
          for (const point of ring.slice(1)) path.lineTo(...project(point));
          path.closePath();
        }
      return path;
    });
    records.forEach((r, i) => {
      const v = value(r),
        band = cuts.findIndex((cut) => v <= cut);
      context.fillStyle = v == null ? "#ddd" : colors[band < 0 ? 4 : band];
      context.fill(paths[i], "evenodd");
      context.strokeStyle = "#547c65";
      context.lineWidth = 0.35;
      context.stroke(paths[i]);
    });
    if (paths[selected]) {
      context.strokeStyle = "#8c4523";
      context.lineWidth = 2;
      context.stroke(paths[selected]);
    }
    el("legend").textContent = values.length
      ? `Light → dark · quantile cut points ${cuts.map((x) => Number(x).toLocaleString("en", { maximumFractionDigits: 2 })).join(" / ")} · grey = unavailable`
      : "No values for this selection";
  }
  function choose(index) {
    selected = index;
    el("area").value = String(index);
    const r = records[index],
      v = value(r);
    el("area-name").textContent = r.name;
    el("area-value").textContent =
      v == null
        ? "Unavailable"
        : Number(v).toLocaleString("en", { maximumFractionDigits: 2 });
    el("coverage").textContent = `${r.id} · GRID3 v9.0`;
    el("population-title").textContent =
      `${r.name} · ${fmt.format(sum(r.population))} people`;
    el("pyramid").replaceChildren();
    const ages = [...new Set(data.strata.map((s) => s.age_start))].sort(
      (a, b) => b - a,
    );
    const maximum = Math.max(...r.population, 1);
    for (const age of ages) {
      const row = text("div");
      row.className = "age-row";
      row.append(
        text(
          "span",
          age === 0
            ? "<1"
            : age === 1
              ? "1–4"
              : age >= 90
                ? `${age}+`
                : `${age}–${age + 4}`,
        ),
      );
      for (const sex of ["f", "m"]) {
        const count =
          r.population[
            data.strata.findIndex((s) => s.sex === sex && s.age_start === age)
          ];
        const bar = text("div", fmt.format(count));
        bar.className = "bar " + sex;
        bar.style.backgroundSize = `${(100 * count) / maximum}% 100%`;
        row.append(bar);
      }
      el("pyramid").append(row);
    }
    draw();
  }
  function change() {
    const level = el("level").value,
      province = el("filter").value;
    records = data[level].filter(
      (r) => !province || (r.province ?? r.name) === province,
    );
    records.sort((a, b) => a.name.localeCompare(b.name));
    el("area").replaceChildren(...records.map((r, i) => new Option(r.name, i)));
    for (const o of el("metric").options)
      o.disabled =
        (level === "areas" && o.value !== "population") ||
        (level === "provinces" && o.value === "rwi");
    if (el("metric").selectedOptions[0].disabled)
      el("metric").value = "population";
    choose(0);
  }
  el("area").addEventListener("change", () => choose(Number(el("area").value)));
  for (const id of ["filter", "level", "metric"])
    el(id).addEventListener("change", change);
  canvas.addEventListener("click", (event) => {
    const rect = canvas.getBoundingClientRect(),
      ratio = canvas.width / rect.width;
    const i = paths.findIndex((path) =>
      context.isPointInPath(
        path,
        (event.clientX - rect.left) * ratio,
        (event.clientY - rect.top) * ratio,
        "evenodd",
      ),
    );
    if (i >= 0) choose(i);
  });
  new ResizeObserver(draw).observe(canvas);
  for (const [label, n] of [
    ["WorldPop full grid", sum(data.national)],
    ["Assigned to Health Areas", data.qa.population.assigned],
    ["Outside assigned cells", sum(data.unassigned)],
    ["WDI national 2025", 112832473],
  ])
    el("reconciliation").append(text("p", `${label} · ${fmt.format(n)}`));
  data.households.size_categories.forEach((s, i) =>
    el("households").append(
      text("p", `${s} persons · ${data.households.percent[i]}%`),
    ),
  );
  el("society-data").append(
    text(
      "p",
      `${fmt.format(data.qa.health_facilities.records)} facility records · ${fmt.format(data.qa.settlement_names.records)} settlement records · ${fmt.format(data.qa.rwi.records)} RWI points`,
    ),
  );
  el("qa").append(
    text(
      "p",
      `${data.provinces.length} provinces · ${data.zones.length} Health Zones · ${data.areas.length} Health Areas`,
    ),
    text(
      "p",
      `Unresolved Health Area parent links · ${data.qa.areas_without_unique_parent}. RWI spatially unmatched points · ${data.qa.rwi.unmatched}.`,
    ),
  );
  for (const s of data.sources) {
    const p = text("p", `${s.id} · ${s.version} · ${s.license} · `);
    const a = text("a", "Source");
    a.href = s.url;
    p.append(a);
    el("sources").append(p);
  }
  el("atlas").hidden = false;
  el("status").hidden = true;
  change();
}
main().catch((error) => {
  el("status").textContent = "The atlas could not load. Please reload.";
  console.error(error);
});
