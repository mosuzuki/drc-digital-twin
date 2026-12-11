/* Presentation only; scientific calculations and Starsim execution stay in Python. */
(()=>{
const el=id=>document.getElementById(id);
const node=(tag,value)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;return n;};
const fmt=v=>v==null?'Unavailable':Number(v).toLocaleString('en',{maximumFractionDigits:2});
const get=async path=>{const r=await fetch(path);if(!r.ok)throw Error(`${path}: ${r.status}`);return r.json();};
const link=(url,label)=>{const a=node('a',label);a.href=url;return a;};
function table(id,heads,rows){const t=node('table'),head=node('thead'),hr=node('tr');for(const h of heads){const th=node('th',h);th.scope='col';hr.append(th);}head.append(hr);t.append(head);const body=node('tbody');for(const row of rows){const tr=node('tr');for(const value of row){const td=node('td');td.append(value instanceof Node?value:document.createTextNode(value??'Unknown'));tr.append(td);}body.append(tr);}t.append(body);el(id).replaceChildren(t);}
Promise.all([get('./virtual-drc.json'),get('./study.json')]).then(([v,study])=>{
  el('platform-version').textContent=`Virtual DRC 0.5.0 · ${v.contract.snapshot_id}`;
  function region(p){let province=p;while(province.level!=='provinces'&&province.parent_id)province=v.profiles[province.parent_id];const n=study.records.filter(r=>r.context_region_ids.includes(province.id)).length;el('region-evidence').replaceChildren(node('span',`${n} historical reports reference this province as context. `),link('#epidemiology','Inspect linkage limits'));}
  window.addEventListener('vdr-region',e=>region(e.detail));const id=el('area-name').dataset.region;if(id)region(v.profiles[id]);
  function draw(){const records=study.records.filter(r=>r.outbreak_id===el('ebola-outbreak').value),ids=[...new Set(records.flatMap(r=>r.context_region_ids))];el('study-context').replaceChildren(node('p','Current regional context: '+ids.map(id=>v.profiles[id].name).join(', ')),node('p','Historical boundary match: unverified. Current population years do not match the outbreaks. Incidence rates are unavailable.'));
    const b=node('button','View current region in atlas');b.type='button';b.onclick=()=>{el('level').value='provinces';el('filter').value=v.profiles[ids[0]].name;el('filter').dispatchEvent(new Event('change'));location.hash='virtual-drc';};el('study-context').append(b);
    table('study-reports',['Report','Published','Cutoff','Definition','Cases','Deaths','Revision'],records.map(r=>[link(r.source.url,r.report_id),r.reported_on||'Unknown',r.data_as_of||'Unknown',r.case_definition,fmt(r.cases),fmt(r.deaths),r.revision_status||'Unverified']));}
  el('ebola-outbreak').addEventListener('change',draw);draw();
}).catch(e=>el('study-context').textContent='Context unavailable: '+e.message);
get('./experiment.json').then(d=>{
  for(const r of d.config.regions)el('experiment-region').append(new Option(r.name,r.region_id));
  for(const s of d.config.scenarios)el('experiment-scenario').append(new Option(`β = ${s.beta_per_day} / day`,s.id));
  function draw(){const runs=d.runs.filter(r=>r.region_id===el('experiment-region').value&&r.scenario===el('experiment-scenario').value);
    const series=runs[0].trajectory.map((r,i)=>{const xs=runs.map(x=>x.trajectory[i].infected);return{day:r.day,mean:xs.reduce((a,b)=>a+b,0)/xs.length,min:Math.min(...xs),max:Math.max(...xs)};});
    el('experiment-status').textContent=`${runs.length} executed seeds · ${runs[0].population} hypothetical people · ${d.config.days} days · model output`;
    const W=680,H=280,pad=42,max=Math.max(1,...series.map(r=>r.max));
    const xx=day=>pad+day/(series.length-1)*(W-pad-15),yy=n=>H-pad-n/max*(H-2*pad);
    const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('aria-label','Infected count: mean and range across seeds');
    function shape(tag,attrs){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);svg.append(n);return n;}
    shape('path',{d:`M ${pad} ${pad} V ${H-pad} H ${W-15}`,fill:'none',stroke:'#8fa99a'});
    shape('polygon',{points:[...series.map(r=>`${xx(r.day)},${yy(r.max)}`),...series.slice().reverse().map(r=>`${xx(r.day)},${yy(r.min)}`)].join(' '),fill:'#d8e8dd'});
    shape('polyline',{points:series.map(r=>`${xx(r.day)},${yy(r.mean)}`).join(' '),fill:'none',stroke:'#215b47','stroke-width':3});
    for(const day of [0,10,20,30].filter(t=>t<series.length))shape('text',{x:xx(day),y:H-15,'text-anchor':day===series.length-1?'end':day===0?'start':'middle','font-size':12,fill:'#52675f'}).textContent=`Day ${day}`;
    for(const n of [0,max/2,max])shape('text',{x:pad-6,y:yy(n)+4,'text-anchor':'end','font-size':12,fill:'#52675f'}).textContent=Math.round(n);
    el('experiment-chart').replaceChildren(svg);
    table('experiment-summary',['Seed','Female count','Peak infected','Final recovered','Run ID'],runs.map(r=>[r.seed,r.female_count,Math.max(...r.trajectory.map(t=>t.infected)),r.trajectory.at(-1).recovered,r.run_id]));}
  for(const id of ['experiment-region','experiment-scenario'])el(id).addEventListener('change',draw);draw();
  el('experiment-meta').replaceChildren(node('p',`${d.engine} ${d.engine_version} · MIT · ${d.runs.length} runs`),node('p',`Attribute transfer: ${d.verification.input_attributes?'pass':'unverified'} · conservation: ${d.verification.conservation?'pass':'unverified'} · replay: ${d.verification.replay}`),node('p',`Initialization ${fmt(d.performance.initialization_seconds)} s · computation ${fmt(d.performance.compute_seconds)} s · peak RSS ${fmt(d.performance.peak_rss_kib/1024)} MiB`),node('p','Machine-specific measurements with framework overhead. No national-scale extrapolation.'));
  for(const a of d.assumptions)el('experiment-assumptions').append(node('p',a));el('experiment-assumptions').append(node('p',d.uncertainty));
}).catch(e=>el('experiment-status').textContent='Study unavailable: '+e.message);
get('./dynamic.json').then(d=>{const rows=d.temporal.records;for(const code of new Set(rows.map(r=>r.indicator))){const r=rows.find(r=>r.indicator===code);el('context-indicator').append(new Option(r.label,code));}function update(){table('context-series',['Year','National estimate'],rows.filter(r=>r.indicator===el('context-indicator').value).map(r=>[r.valid_time,fmt(r.value)]));}el('context-indicator').onchange=update;update();}).catch(e=>el('context-series').textContent=e.message);
})();
