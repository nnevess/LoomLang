"""wide.py   counts, visits, case numbers and grants near 2^64, 2^128 and 10^30, three ways."""
import json, sys
import harness, model
B=10**30
def doc(**k):
    c={"admission":"A","admission_map":"M","build":"B0","descriptors":{"canonical":"K0","hash":"H0","profile":"a3b-pair"},"export":"b","program":"P","schedule":k.get("schedule","no-external-interruption"),"scope":"serial-root"}
    return {"batch":"E3","start":"wide","context":c,"pool":k.get("pool",{"v":3}),"admissions":{"h":"v"},"offered":["h"],"grant":k.get("grant",{"W":100,"C":100}),"declarations":k.get("decl",[]),
    "program":{"entry":"d","definitions":{"d":{"parameters":["p"],"root":"r","sites":k.get("sites",{"r":["local","d.p"]})}}},"selection":["d","entry",k.get("visit",1)],"builtin_pool":k.get("builtin",[])}
T={
"selection visit 10^30":doc(visit=B),
"schedule visit 10^30":doc(schedule={"selection":["d","r",B],"after":"commit","cause":"x"}),
"schedule visit 2^64+1":doc(schedule={"selection":["d","r",2**64+1],"after":"commit","cause":"x"}),
"choice count 10^30, case number 10^30-1":doc(decl=[["a",B]],sites={"r":["case","a",B-1,"x"],"x":["local","d.p"]}),
"choice count 10^30, case number 10^30":doc(decl=[["a",B]],sites={"r":["case","a",B,"x"],"x":["local","d.p"]}),
"branch 10^30-1 of an analysis with else":doc(decl=[["a",B]],sites={"r":["case_of","y","a",[[B-1,"b"]],"e"],"y":["case","a",B-1,"x"],"x":["local","d.p"],"b":["local","d.r.b0"],"e":["local","d.p"]}),
"no else, one branch of 10^30":doc(decl=[["a",B]],sites={"r":["case_of","y","a",[[B-1,"b"]],None],"y":["case","a",B-1,"x"],"x":["local","d.p"],"b":["local","d.r.b0"]}),
"pool case with count and number near 2^64":doc(decl=[["a",2**64+5]],pool={"v":3,"c":["case","a",2**64+5,2**64+4,"v"]},sites={"r":["literal","c"]}),
"pool case, stored count 2^64 too small by 2^64":doc(decl=[["a",2**64+5]],pool={"v":3,"c":["case","a",5,4,"v"]},sites={"r":["literal","c"]}),
"pool case number equal to its count modulo 2^64":doc(decl=[["a",5]],pool={"v":3,"c":["case","a",5,2**64+4,"v"]},sites={"r":["literal","c"]}),
"get with index 2^64":doc(pool={"v":3,"i":2**64,"t":["tuple",["v","i"]]},sites={"r":["get","t","i"],"t":["literal","t"],"i":["literal","i"]}),
"get with index 2^64+1":doc(pool={"v":3,"i":2**64+1,"t":["tuple",["v","i"]]},sites={"r":["get","t","i"],"t":["literal","t"],"i":["literal","i"]}),
"grant 2^64 and 2^128":doc(grant={"W":2**64,"C":2**128}),
"grant W=2^64+1, a run of price 2":doc(grant={"W":2**64+1,"C":0}),
"natural of width 10^30 with two digits":doc(pool={"v":["natural",B,"11"]}),
}
bad=0
for name,d in T.items():
    data=(json.dumps(d,separators=(",",":"))+"\n").encode(); model.TAGS.clear()
    found,kinds=harness.one(data); m,r,o=kinds[1]; bad+=bool(found)
    print(f"{name}: "+" ".join(f"{k}={o[k]}" for k in ("end","kind","result","axis","cause","paid","selected_debit","available","report") if k in o)[:210],"| differences",[(f[0],f[1],f[2]) for f in found])
print(len(T),"cases,",bad,"with a difference"); sys.exit(bool(bad))
