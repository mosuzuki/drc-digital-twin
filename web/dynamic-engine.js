/* Hypothetical two-state benchmark. PRNG is versioned independently of Python. */
(function(root){
function run(c){
 if(!Number.isInteger(c.population)||c.population<1||c.population>5000||!Number.isInteger(c.steps)||c.steps<1||c.steps>100||!Number.isInteger(c.seed)||!Number.isFinite(c.forward)||!Number.isFinite(c.reverse)||Math.min(c.forward,c.reverse)<0||Math.max(c.forward,c.reverse)>1)throw Error('Invalid bounded configuration');
 let seed=c.seed>>>0,b=0;const rows=[{step:0,a:c.population,b:0}];
 const random=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296;};
 for(let t=1;t<=c.steps;t++){let enter=0,leave=0;for(let i=0;i<c.population-b;i++)enter+=random()<c.forward;for(let i=0;i<b;i++)leave+=random()<c.reverse;b+=enter-leave;rows.push({step:t,a:c.population-b,b});}
 return {model_version:'browser-transition-0.4.0-lcg32',value_kind:'synthetic',config:c,trajectory:rows};
}
if(typeof module!=='undefined')module.exports={run};else root.DynamicEngine={run};
})(typeof self!=='undefined'?self:this);
