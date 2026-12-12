/* Presentation only; scientific calculations and Starsim execution stay in Python. */
(()=>{
const el=id=>document.getElementById(id);
const node=(tag,value)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;return n;};
const fmt=v=>v==null?'Unavailable':Number(v).toLocaleString('en',{maximumFractionDigits:2});
const get=async path=>{const r=await fetch(path);if(!r.ok)throw Error(`${path}: ${r.status}`);return r.json();};
const link=(url,label)=>{const a=node('a',label);a.href=url;return a;};
function table(id,heads,rows){const t=node('table'),head=node('thead'),hr=node('tr');for(const h of heads){const th=node('th',h);th.scope='col';hr.append(th);}head.append(hr);t.append(head);const body=node('tbody');for(const row of rows){const tr=node('tr');for(const value of row){const td=node('td');td.append(value instanceof Node?value:document.createTextNode(value??'Unknown'));tr.append(td);}body.append(tr);}t.append(body);el(id).replaceChildren(t);}
onFirstScreen('virtual-drc','library','methods').then(()=>Promise.all([datasetFor('./virtual-drc.json'),get('./study.json')])).then(([v,study])=>{
  el('platform-version').textContent=`Virtual DRC 0.5.0 · ${v.contract.snapshot_id}`;
  function region(p){let province=p;while(province.level!=='provinces'&&province.parent_id)province=v.profiles[province.parent_id];const n=study.records.filter(r=>r.context_region_ids.includes(province.id)).length;el('region-evidence').replaceChildren(node('span',`${n} historical reports reference this province as context. `),link('#epidemiology','Inspect linkage limits'));}
  window.addEventListener('vdr-region',e=>region(e.detail));const id=el('area-name').dataset.region;if(id)region(v.profiles[id]);
  function draw(){const records=study.records.filter(r=>r.outbreak_id===el('ebola-outbreak').value),ids=[...new Set(records.flatMap(r=>r.context_region_ids))];el('study-context').replaceChildren(node('p','Current regional context: '+ids.map(id=>v.profiles[id].name).join(', ')),node('p','Historical boundary match: unverified. Current population years do not match the outbreaks. Incidence rates are unavailable.'));
    const b=node('button','View current region in atlas');b.type='button';b.onclick=()=>{el('level').value='provinces';el('filter').value=v.profiles[ids[0]].name;el('filter').dispatchEvent(new Event('change'));location.hash='virtual-drc';};el('study-context').append(b);
    table('study-reports',['Report','Published','Cutoff','Definition','Cases','Deaths','Revision'],records.map(r=>[link(r.source.url,r.report_id),r.reported_on||'Unknown',r.data_as_of||'Unknown',r.case_definition,fmt(r.cases),fmt(r.deaths),r.revision_status||'Unverified']));}
  el('ebola-outbreak').addEventListener('change',draw);draw();
}).catch(e=>el('study-context').textContent='Context unavailable: '+e.message);
onFirstScreen('methods').then(()=>get('./dynamic.json')).then(d=>{const rows=d.temporal.records;for(const code of new Set(rows.map(r=>r.indicator))){const r=rows.find(r=>r.indicator===code);el('context-indicator').append(new Option(r.label,code));}function update(){table('context-series',['Year','National estimate'],rows.filter(r=>r.indicator===el('context-indicator').value).map(r=>[r.valid_time,fmt(r.value)]));}el('context-indicator').onchange=update;update();}).catch(e=>el('context-series').textContent=e.message);
})();
