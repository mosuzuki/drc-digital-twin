(()=>{
const el=id=>document.getElementById(id), text=(tag,t)=>{const n=document.createElement(tag);n.textContent=t;return n;};
function table(id,heads,rows){const table=document.createElement('table'),head=document.createElement('tr');heads.forEach(h=>head.append(text('th',h)));table.append(head);rows.forEach(row=>{const tr=document.createElement('tr');row.forEach(v=>tr.append(text('td',v===null?'Unavailable':v)));table.append(tr);});el(id).replaceChildren(table);}
fetch('./dynamic.json').then(r=>{if(!r.ok)throw Error('data unavailable');return r.json();}).then(d=>{
 const codes=[...new Set(d.temporal.records.map(r=>r.indicator))];for(const code of codes){const o=text('option',d.temporal.records.find(r=>r.indicator===code).label);o.value=code;el('time-indicator').append(o);}
 function draw(){const rows=d.temporal.records.filter(r=>r.indicator===el('time-indicator').value).sort((a,b)=>a.valid_time.localeCompare(b.valid_time));table('time-series',['Year','National estimate'],rows.map(r=>[r.valid_time,r.value]));}
 el('time-indicator').onchange=draw;draw();
 table('historical-time',['Report date / cutoff','Cumulative cases','Deaths','Source'],d.historical.map(r=>[r.reported_on||r.data_as_of,r.cases,r.deaths,r.source_url]));
}).catch(e=>el('time-series').textContent=e.message);
let results=[];
el('dynamic-run').onclick=()=>{try{const p=Number(el('transition-p').value);results=Array.from({length:10},(_,seed)=>DynamicEngine.run({population:1000,steps:60,forward:p,reverse:.1,seed}));table('dynamic-results',['Step','Mean state B','Minimum','Maximum','Expected state B'],results[0].trajectory.map((r,i)=>{const v=results.map(x=>x.trajectory[i].b);const expected=1000*p/(p+.1)*(1-Math.pow(1-p-.1,i));return[i,(v.reduce((a,b)=>a+b,0)/10).toFixed(1),Math.min(...v),Math.max(...v),expected.toFixed(1)];}));el('dynamic-download').disabled=false;el('dynamic-message').textContent='10 runs completed. Ranges show seed variability, not empirical confidence intervals.';}catch(e){el('dynamic-message').textContent=e.message;}};
el('dynamic-download').onclick=()=>{const blob=new Blob([JSON.stringify(results,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='hypothetical-dynamic-experiments.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);};
})();
