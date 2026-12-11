"""Disease-independent synchronous stochastic state transitions in hypothetical groups."""
import hashlib,json,random
VERSION='dynamic-0.4.0'
def run(config):
    n=config['population'];steps=config['steps'];p=config['forward'];q=config['reverse'];seed=config['seed']
    if not isinstance(n,int) or not 1<=n<=100000 or not isinstance(steps,int) or not 1<=steps<=365 or not 0<=p<=1 or not 0<=q<=1:raise ValueError('Invalid bounded experiment')
    rng=random.Random(seed);b=0;rows=[{'step':0,'a':n,'b':0}]
    for t in range(1,steps+1):
        enter=sum(rng.random()<p for _ in range(n-b));leave=sum(rng.random()<q for _ in range(b));b+=enter-leave
        rows.append({'step':t,'a':n-b,'b':b})
    result={'model_version':VERSION,'value_kind':'synthetic','config':config,'trajectory':rows}
    result['sha256']=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return result
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    results=[run(dict(population=1000,steps=60,forward=p,reverse=.1,seed=s)) for p in [.02,.05,.1] for s in range(10)]
    open(args.output,'w').write(json.dumps(results,indent=2)+'\n')
