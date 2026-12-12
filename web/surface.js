// surface-1: display native cells, never interpolate missing cells or add quantiles.
window.Surface = (() => {
  const require = (test, msg) => {
    if (!test) throw Error(msg);
  };
  const iso = (s) =>
    typeof s === "string" &&
    /^\d{4}-\d\d-\d\d$/.test(s) &&
    Number.isFinite(Date.parse(s)) &&
    new Date(s).toISOString().slice(0, 10) === s;
  const valid = (n) => Number.isFinite(n) && n >= 0;
  const hasRange = (m) => !!m.interval_type;
  function validate(m) {
    require(m.schema_version === "surface-1" &&
      m.spatial_representation === "raster_surface", "Expected surface-1 grid");
    require(["estimated", "forecast", "synthetic"].includes(
      m.value_kind,
    ), "Not a model grid");
    for (const key of [
      "source_id",
      "dataset_id",
      "data_version",
      "outbreak_id",
      "disease_id",
      "indicator",
      "unit",
      "time_resolution",
      "spatial_resolution",
      "validation_status",
      "generated_at",
      "geography_id",
      "boundary_version",
      "quality_flag",
    ])
      require(typeof m[key] === "string" && m[key].trim(), "Missing " + key);
    require(/^https:\/\//.test(m.source_url) &&
      Number.isFinite(
        Date.parse(m.generated_at),
      ), "Supply HTTPS source and generation date");
    const local = m.value_kind === "synthetic";
    require(local
      ? m.coordinate_reference_system === "LOCAL" &&
          m.spatial_support === "synthetic_geography"
      : m.coordinate_reference_system === "EPSG:4326" &&
          m.spatial_support === "grid" &&
          m.geography_id === "COD", "Unsupported geography or CRS");
    const [w, s, e, n] = m.bounds;
    require(m.bounds.length === 4 &&
      m.bounds.every(Number.isFinite) &&
      w < e &&
      s < n &&
      (local ||
        (w >= -180 &&
          e <= 180 &&
          s >= -90 &&
          n <= 90 &&
          e > 12 &&
          w < 32 &&
          s < 6 &&
          n > -14)), "Check grid extent");
    require([m.width, m.height].every((x) => Number.isInteger(x) && x > 0) &&
      m.width * m.height <= 1000000 &&
      m.nodata === -1 &&
      valid(m.scale_max) &&
      m.scale_max > 0, "Bad dimensions, missing code or scale");
    require(m.models.length > 0 &&
      m.models.length <= 8 &&
      m.models.every(
        (x) => x.model_id && x.model_version && x.model_output_id,
      ) &&
      new Set(m.models.map((x) => x.model_output_id)).size ===
        m.models.length, "Check model IDs");
    require(m.frames.length > 0 &&
      m.frames.length <= 2000, "Check frame count");
    require(!m.forecast_origin || iso(m.forecast_origin), "Bad origin");
    require(["sum of available cells", "supplied aggregate"].includes(
      m.aggregation_method,
    ), "Unsupported aggregation");
    if (m.aggregation_method.startsWith("sum"))
      require(m.unit ===
        "persons per cell", "Only person counts can be summed");
    if (hasRange(m))
      require([
        "scenario range",
        "confidence",
        "credible",
        "prediction",
        "seed range",
        "ensemble spread",
      ].includes(m.interval_type) &&
        (!["confidence", "credible", "prediction"].includes(m.interval_type) ||
          (m.interval_level > 0 &&
            m.interval_level < 1)), "Specify interval meaning and level");
    const seen = new Set();
    m.frames.forEach((f, i) => {
      require(iso(f.reference_date) &&
        (!i ||
          f.reference_date >
            m.frames[i - 1].reference_date), "Cutoffs must increase");
      require(["estimated", "forecast"].includes(f.phase) &&
        (local || f.phase === m.value_kind), "Invalid frame phase");
      require(f.phase === "forecast"
        ? m.forecast_origin && f.reference_date > m.forecast_origin
        : !m.forecast_origin ||
            f.reference_date <= m.forecast_origin, "Check forecast origin");
      require(/^[\w-]+\.json$/.test(f.file) &&
        !seen.has(f.file) &&
        /^[a-f0-9]{64}$/.test(f.sha256), "Frame name/hash invalid");
      seen.add(f.file);
      require(f.totals.length === m.models.length &&
        f.totals.every(
          (x) =>
            valid(x.value) &&
            ((x.lower_interval == null && x.upper_interval == null) ||
              (hasRange(m) &&
                valid(x.lower_interval) &&
                valid(x.upper_interval) &&
                x.lower_interval <= x.value &&
                x.value <= x.upper_interval)),
        ), "Check time-series aggregates");
    });
    return m;
  }
  function check(m, f, arr) {
    require(Array.isArray(arr) &&
      arr.length === m.models.length, "Missing member");
    arr.forEach((a, k) => {
      const keys = hasRange(m)
        ? ["value", "lower_interval", "upper_interval"]
        : ["value"];
      if (!hasRange(m))
        require(!a.lower_interval && !a.upper_interval, "Undeclared limits");
      for (const key of keys)
        require(a[key]?.length === m.width * m.height, "Wrong grid size");
      let sum = 0,
        count = 0;
      a.value.forEach((v, i) => {
        if (v === null || v === -1) {
          require(keys.every((key) => a[key][i] === v), "Inconsistent mask");
          return;
        }
        require(keys.every((key) => valid(a[key][i])) &&
          (!hasRange(m) ||
            (a.lower_interval[i] <= v &&
              a.upper_interval[i] >= v)), "Invalid cell or bounds");
        sum += v;
        count++;
      });
      if (m.aggregation_method.startsWith("sum"))
        require(count > 0 &&
          Math.abs(sum - f.totals[k].value) <
            Math.max(
              0.00001,
              sum * 1e-9,
            ), "Person-count total does not match grid");
    });
    return arr;
  }
  function reader(m, files) {
    const cache = new Map();
    async function load(i) {
      if (cache.has(i)) return cache.get(i);
      const f = m.frames[i];
      const raw = files
        ? await files.get(f.file).arrayBuffer()
        : await (await fetch("./replay/" + f.file)).arrayBuffer();
      const hash = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", raw)),
        (x) => x.toString(16).padStart(2, "0"),
      ).join("");
      require(hash === f.sha256, "Frame checksum mismatch");
      const data = check(m, f, JSON.parse(new TextDecoder().decode(raw)));
      if (cache.size >= 6) cache.delete(cache.keys().next().value);
      cache.set(i, data);
      return data;
    }
    return load;
  }
  async function open(list) {
    const files = new Map(Array.from(list, (f) => [f.name, f]));
    const manifests = [...files.keys()].filter((f) =>
      f.endsWith(".manifest.json"),
    );
    require(manifests.length ===
      1, "Select one *.manifest.json with its frame files");
    const m = validate(JSON.parse(await files.get(manifests[0]).text()));
    const load = reader(m, files);
    for (let i = 0; i < m.frames.length; i++) {
      require(files.has(m.frames[i].file), "Missing " + m.frames[i].file);
      await load(i);
    }
    return { m, load };
  }
  const ramp = (v, max, colors) => {
    let t = Math.min(1, Math.max(0, v / max)) * (colors.length - 1),
      i = Math.min(colors.length - 2, Math.floor(t));
    return (
      "rgb(" +
      colors[i]
        .map((n, j) => Math.round(n + (colors[i + 1][j] - n) * (t - i)))
        .join(",") +
      ")"
    );
  };
  function transport(get, position, seek) {
    get("reset").onclick = () => seek(0);
    get("prev").onclick = () => seek(position() - 1);
    get("next").onclick = () => seek(position() + 1);
    get("time").oninput = (e) => seek(+e.target.value);
  }
  return { validate, reader, open, check, ramp, transport };
})();
