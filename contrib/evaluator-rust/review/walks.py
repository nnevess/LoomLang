"""walks.py [NUMBER...]   the three walk limits of contract 36, at the bound and one above, on model, Rust and reference."""
import json, sys, time
import harness, model
harness.limit_children(8)
def doc(pool,sites,offered="v",builtin=(),decl=()):
    return {"batch":"E3","start":"walk","context":{"admission":"A","admission_map":"M","build":"B0","descriptors":{"canonical":"K0","hash":"H0","profile":"a3b-pair"},"export":"b","program":"P","schedule":"no-external-interruption","scope":"serial-root"},
    "pool":pool,"admissions":{"h":offered},"offered":["h"],"grant":{"W":10,"C":10},"declarations":list(decl),
    "program":{"entry":"d","definitions":{"d":{"parameters":["p"],"root":"r","sites":sites}}},"selection":["d","entry",1],"builtin_pool":list(builtin)}
P={"r":["local","d.p"]}
def visits(n):      # the offered tuple holds n-1 equal fields: n visits
    return doc({"v":3,"t":["tuple",["v"]*(n-1)]},P,"t")
def split(n):       # the visits are shared between the input and a literal of the entry
    k=n//2+3
    return doc({"v":3,"t":["tuple",["v"]*(k-1)],"u":["tuple",["v"]*(n-k-1)]},{"r":["let","l","b"],"l":["literal","u"],"b":["local","d.p"]},"t")
def labels(n):      # n fresh labels below one reserved tuple
    pool={"v":3}; pool.update({f"n{i}":i+10 for i in range(n-1)}); pool["t"]=["tuple",[f"n{i}" for i in range(n-1)]]
    return doc(pool,P,"v",["t"])
def again(n):       # the same label many times in builtin_pool is no fresh label
    return doc({"v":3},P,"v",["v"]*n)
def grounds(n):     # n paths to one faulty case from builtin_pool
    return doc({"v":3,"c":["case","zz",2,0,"v"],"t":["tuple",["c"]*n]},P,"v",["t"])
def both(n):        # one ground from the input besides n from builtin_pool
    return doc({"v":3,"c":["case","zz",2,0,"v"],"t":["tuple",["c"]*n]},P,"c",["t"])
B=100000
tests=[("visits from the input",visits,B),("visits from the input",visits,B+1),("visits from input and literal",split,B),("visits from input and literal",split,B+1),
("labels from builtin_pool",labels,B),("labels from builtin_pool",labels,B+1),("one label repeated in builtin_pool",again,B+5),
("grounds from builtin_pool",grounds,B),("grounds from builtin_pool",grounds,B+1),("grounds from builtin_pool and one from the input",both,B)]
def show(o): return " ".join(str(o[k]) for k in ("end","kind","count","result","paid") if o.get(k) is not None)[:90]
from concurrent.futures import ProcessPoolExecutor
def run(i):
    name,f,n=tests[i]; data=(json.dumps(f(n),separators=(",",":"))+"\n").encode(); t=time.time(); model.TAGS.clear()
    found,kinds=harness.one(data,limit=10**6); m,r,o=kinds[0]
    return bool(found),f"{name}, {n}: {len(data)} bytes; model: {show(m)}; Rust: {show(r)}; reference: {show(o)}; differences {[(f[0],f[1],f[2]) for f in found]}; {time.time()-t:.0f} s"
if __name__=="__main__":
    bad=0
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(run,map(int,sys.argv[1:]) if sys.argv[1:] else range(len(tests))): bad+=line[0]; print(line[1],flush=True)
    sys.exit(bool(bad))
