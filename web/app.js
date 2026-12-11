"use strict";

const byId = id => document.getElementById(id);
const formatter = new Intl.NumberFormat("en", {maximumFractionDigits: 2});
const palette = ["#d3e8cd", "#a4cda3", "#6ea987", "#3d7c62", "#205343"];
const metrics = {
  population: {unit: "people", cuts: [25000, 75000, 150000, 300000]},
  density: {unit: "people/km²", cuts: [5, 25, 100, 500]},
  wealth: {unit: "median RWI", cuts: [-0.75, -0.25, 0.25, 0.75]}
};

function node(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}

function link(label, href) {
  const item = node("a", label);
  item.href = href;
  return item;
}

async function json(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`HTTP ${response.status} for ${path}`);
  return response.json();
}

function showCatalogue(catalogue) {
  for (const [id, entry] of Object.entries(catalogue.sources)) {
    const card = node("article");
    card.className = "card detail";
    card.id = `source-${id}`;
    card.append(node("h2", entry.title), node("p", entry.provider));
    const fields = node("dl");
    for (const [label, value] of Object.entries({
      Type: entry.kind === "observed" ? "Mapped reference geography" : "Estimate",
      Access: entry.access === "public" ? "Public" : "Local review",
      Version: entry.version,
      Retrieved: entry.retrieved_on,
      Resolution: entry.resolution,
      Licence: entry.license_url ? link(entry.license, entry.license_url) : "Unverified",
      Uncertainty: entry.uncertainty
    })) {
      const description = node("dd");
      description.append(value);
      fields.append(node("dt", label), description);
    }
    card.append(fields, link("Source documentation", entry.source_url));
    byId("catalogue").append(card);
  }
}

function mapPath(geometry, project) {
  const path = new Path2D();
  const polygons = geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates;
  for (const polygon of polygons) {
    for (const ring of polygon) {
      path.moveTo(...project(ring[0]));
      for (const point of ring.slice(1)) path.lineTo(...project(point));
      path.closePath();
    }
  }
  return path;
}

function initMap(provinces, zones, manifest) {
  const canvas = byId("map");
  const context = canvas.getContext("2d");
  const area = byId("area");
  const layer = byId("layer");
  let records = [];
  let paths = [];
  let width;
  let height;
  let selected;
  const label = props => props.shapeName ?? `${props.zone_name} · ${props.province}`;

  function draw() {
    const rectangle = canvas.getBoundingClientRect();
    width = rectangle.width;
    height = rectangle.height;
    if (!width || !height) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    const scale = Math.min((width - 28) / 19, (height - 28) / 18.5);
    const project = ([lon, lat]) => [width / 2 + (lon - 21.2) * scale, height / 2 - (lat + 4.2) * scale];
    paths = records.map(record => mapPath(record.geometry, project));
    const metric = metrics[layer.value];
    for (const [i, path] of paths.entries()) {
      const value = records[i].properties[layer.value];
      const band = metric?.cuts.findIndex(cut => value < cut);
      context.fillStyle = metric ? (value == null ? "#e2e1d8" : palette[band === -1 ? 4 : band]) : "#a9c9ab";
      context.fill(path, "evenodd");
      context.strokeStyle = "#4d735e";
      context.lineWidth = .65;
      context.stroke(path);
    }
    if (paths[selected]) {
      context.strokeStyle = "#8c4523";
      context.lineWidth = 2.5;
      context.stroke(paths[selected]);
    }
  }

  function select(index) {
    selected = index;
    area.value = String(index);
    const props = records[index].properties;
    const metric = metrics[layer.value];
    const value = props[layer.value];
    byId("area-name").textContent = label(props);
    byId("area-value").textContent = metric
      ? (value == null ? "No matched estimate" : `${formatter.format(value)} ${metric.unit} · estimate`)
      : `${props.shapeISO} · ADM1`;
    draw();
  }

  function changeLayer() {
    const metric = metrics[layer.value];
    records = [...(metric ? zones.features : provinces.features)];
    records.sort((a, b) => label(a.properties).localeCompare(label(b.properties), "en"));
    area.replaceChildren(...records.map((record, index) => new Option(label(record.properties), index)));
    byId("map-title").textContent = metric ? "Health-zone explorer" : "Province explorer";
    byId("map-caption").textContent = metric ? (layer.value === "wealth" ? "Legacy RWI · vintage unverified" :
      `Legacy estimates · ${manifest.legacy_month}`) : "26 provinces · ADM1 boundaries (2017)";
    const legend = byId("legend");
    legend.replaceChildren();
    if (metric) {
      const labels = [`< ${metric.cuts[0]}`, ...metric.cuts.slice(1).map((cut, i) => `${metric.cuts[i]} to < ${cut}`),
        `≥ ${metric.cuts.at(-1)}`, "Unavailable"];
      labels.forEach((text, index) => {
        const swatch = node("span");
        swatch.className = "swatch";
        swatch.style.background = palette[index] ?? "#e2e1d8";
        legend.append(swatch, node("span", text));
      });
    } else {
      legend.textContent = "Select a province on the map or from the area menu.";
    }
    select(0);
  }

  canvas.addEventListener("click", event => {
    const rect = canvas.getBoundingClientRect();
    const index = paths.findIndex(path => context.isPointInPath(path,
      (event.clientX - rect.left) * canvas.width / width,
      (event.clientY - rect.top) * canvas.height / height, "evenodd"));
    if (index >= 0) select(index);
  });
  area.addEventListener("change", () => select(Number(area.value)));
  layer.addEventListener("change", changeLayer);
  new ResizeObserver(draw).observe(canvas);
  changeLayer();
}

async function main() {
  const [manifest, provinces] = await Promise.all([json("./manifest.json"), json("./adm1.geojson")]);
  const local = manifest.mode === "local_review";
  const zones = local ? await json("./health-zones.geojson") : null;
  byId("layer-control").hidden = !local;
  byId("status").hidden = !local;
  if (local) byId("status").textContent = "Local review · legacy health-zone data have unverified redistribution terms and provenance. Some health-zone geometries are invalid.";
  const year = byId("year");
  year.replaceChildren(...Object.keys(manifest.national_population).reverse().map(value => new Option(value)));
  const showPopulation = () => {
    byId("total").textContent = formatter.format(manifest.national_population[year.value]);
  };
  year.addEventListener("change", showPopulation);
  showPopulation();
  showCatalogue(manifest.catalog);
  byId("atlas").hidden = false;
  initMap(provinces, zones, manifest);
}

main().catch(error => {
  byId("atlas").hidden = true;
  byId("status").hidden = false;
  byId("status").textContent = "The atlas could not load. Reload the page or check the site build.";
  console.error(error);
});
