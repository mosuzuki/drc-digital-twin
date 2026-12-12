/* Display precomputed experiments. Simulation code runs in Python, outside the browser. */
(() => {
  const el = id => document.getElementById(id);
  const fmt = (v, digits = 0) => Number(v).toLocaleString('en-US', {maximumFractionDigits: digits});
  const node = (tag, value) => {const n = document.createElement(tag); if (value !== undefined) n.textContent = value; return n;};
  function table(target, headings, rows) {
    const t = node('table'), cap = node('caption', headings.join(' · '));cap.className = 'sr-only';t.append(cap);
    const h = node('thead'), tr = node('tr');headings.forEach(v => {const th = node('th', v);th.scope = 'col';tr.append(th);});h.append(tr);t.append(h);
    const body = node('tbody');rows.forEach(row => {const r = node('tr');row.forEach(v => {const td = node('td');td.append(v instanceof Node ? v : document.createTextNode(String(v)));r.append(td);});body.append(r);});t.append(body);target.replaceChildren(t);
  }
  function link(url, label) {const a = node('a',label);a.href = url;return a;}
  function renderLab(d) {
    if (el('lab-seed')) {
    el('lab-seed').replaceChildren(...Array.from({length: 10}, (_,i) => {const o = node('option',i);o.value=i;return o;}));
    function update() {
      const run=d.runs.find(r => r.config.tail_size===+el('lab-tail').value && r.config.seed===+el('lab-seed').value);
      const m=run.metrics;
      table(el('lab-run'), ['Hypothetical people','Mean household size','Female-headed households'], [[fmt(m.people),fmt(m.mean_household_size,3),fmt(m.female_head_percent,1)+'%']]);
      const p=node('p','Run '+run.run_id+' · seed '+run.config.seed+' · '+run.config.model_version);p.className='note';el('lab-run').append(p);
    }
    el('lab-tail').addEventListener('change',update);el('lab-seed').addEventListener('change',update);update();
    table(el('lab-summary'),['9+ assumption','Mean female-head %','Seed range %','Standard deviation (pp)'],d.summary.map(s=>[s.tail_size,fmt(s.female_head_mean,2),fmt(s.female_head_min,1)+'–'+fmt(s.female_head_max,1),fmt(s.female_head_sd,2)]));
    table(el('lab-ipf'),['Seed table','Marginal residual','Joint total variation'],d.ipf_benchmark.fits.map(f=>[f.name,fmt(f.marginal_residual,9),fmt(f.joint_total_variation,3)]));
    el('lab-ipf').append(node('p','Both seed tables fit the same row and column controls. Only the seed containing the hypothetical joint structure recovers that structure. A good marginal fit does not validate household relationships.'));
    }
    const p=d.population_comparison;
    table(el('model-totals'),['GRID3 · mixed years','WorldPop · 2025 assigned'],[[fmt(p.grid3_mixed_year_total),fmt(p.worldpop_assigned_total)]]);
    table(el('model-table'),['Province','GRID3 year','GRID3 people','WorldPop 2025','Difference %'],p.provinces.map(r=>[r.province,r.grid3_reference_year,fmt(r.grid3_population),fmt(r.worldpop_population),fmt(r.relative_difference_percent,1)]));
    const age=d.controls.worldpop_age_comparison;
    table(el('dhs-age-table'),['Age','DHS male %','WorldPop male %','DHS female %','WorldPop female %'],d.controls.age_sex.age_groups.map((name,i)=>[name,fmt(age[0].dhs_percent[i],1),fmt(age[0].worldpop_percent[i],1),fmt(age[1].dhs_percent[i],1),fmt(age[1].worldpop_percent[i],1)]));
    const q=d.topology;
    el('phase3-qa').replaceChildren(node('h3','Additional geographic checks'),node('p',`Legacy IDs are missing for ${q.crosswalk_summary.without_uid} zones. ${q.crosswalk_summary.without_uid_top_iou_over_09} have a top candidate with intersection-over-union above 0.90; these remain unapproved candidates.`),node('p','Nationwide overlap and parent coverage were screened at 10 m simplification. The 20 largest overlap pairs at each level were rechecked without simplification; all had zero intersection area. Simplification slivers must not be read as confirmed source defects. Detailed coverage results and limitations are in the validation record.'));
    if(el('lab-content'))el('lab-content').hidden=false;if(el('lab-status'))el('lab-status').textContent='30 completed experiments · synthetic data · reproducible offline';
  }
  function renderEbola(d) {
    function update() {
      const rows=d.records.filter(r=>r.outbreak_id===el('ebola-outbreak').value);
      table(el('ebola-table'),['Source','Reported / cutoff','Observation interval','Cases','Deaths','Deaths / cases'],rows.map(r=>{
        const s=d.sources.find(s=>s.id===r.source_id);
        return [link(s.url,r.source_id),r.reported_on || (r.report_id==='WHO-NK-20200703' ? r.data_as_of+' cutoff' : 'Entry date unknown'),r.observation_start+' – '+r.observation_end,fmt(r.cases),fmt(r.deaths),fmt(100*r.case_fatality_proportion,1)+'%'];
      }));
    }
    el('ebola-outbreak').addEventListener('change',update);update();
  }
  async function get(path) {const r=await fetch(path);if(!r.ok) throw new Error(path+' '+r.status);return r.json();}
  const gate=window.onFirstScreen||(()=>Promise.resolve());
  gate('virtual-drc','methods').then(()=>get('./laboratory.json')).then(renderLab).catch(e=>{if(el('lab-status'))el('lab-status').textContent='Laboratory data could not be loaded. Please reload or use repository downloads.';console.error(e);});
  gate('library').then(()=>get('./ebola.json')).then(renderEbola).catch(e=>{el('ebola-table').textContent='Historical evidence could not be loaded.';console.error(e);});
})();
