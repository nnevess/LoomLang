"""branches.py   one document for every refusal that the coverage run or the rule-point list showed as not reached.
It compares exit codes only."""
import json, subprocess, sys
import harness
def base(profile="a3b-pair"):
    return {"batch":"E3","start":"b","context":{"admission":"A","admission_map":"M","build":"B0","descriptors":{"canonical":"K0","hash":"H0","profile":profile},"export":"b","program":"P","schedule":"no-external-interruption","scope":"serial-root"},
     "pool":{"v":8,"e":["tuple",[]]},"admissions":{"h":"v"},"offered":["h"],"grant":{"W":1000,"C":1000},"declarations":[["c",2]],
     "program":{"entry":"d","definitions":{"d":{"parameters":["p"],"root":"r","sites":{"r":["tuple",["a"]],"a":["local","d.p"]}},"g":{"parameters":["x"],"rules":[{"patterns":[["var","y"]],"body":"b"}],"sites":{"b":["literal","v"]}}}},
     "selection":["d","entry",1],"builtin_pool":[]}
def with_(path,value):
    d=base(); at=d
    for k in path[:-1]: at=at[k]
    at[path[-1]]=value; return d
D=("program","definitions","d"); G=("program","definitions","g")
sched=lambda t: {"selection":t,"after":"commit","cause":"x"}
cases={
 "plain (must run)":base(),
 "profile not of edition 3":with_(("context","descriptors","profile"),"a2-pair"),
 "admissions not an object":with_(("admissions",),[["h","v"]]),
 "builtin_pool not a list":with_(("builtin_pool",),{"e":0}),
 "schedule target structural":with_(("context","schedule"),sched(["g","y",1])),
 "schedule target unknown":with_(("context","schedule"),sched(["d","nowhere",1])),
 "schedule visit zero":with_(("context","schedule"),sched(["d","r",0])),
 "declaration without a count":with_(("declarations",),[["c"]]),
 "declaration not a pair":with_(("declarations",),["c"]),
 "pool not an object":with_(("pool",),[["v",8]]),
 "binary natural, top digit 0":with_(("pool","v"),["natural",3,"110"]),
 "binary natural, zero of two digits":with_(("pool","v"),["natural",2,"00"]),
 "definitions not an object":with_(("program","definitions"),[]),
 "program has another member":with_(("program","more"),1),
 "parameter named entry":with_(D+("parameters",),["entry"]),
 "parameter has a dot":with_(D+("parameters",),["p.q"]),
 "parameter is empty":with_(D+("parameters",),[""]),
 "parameter twice":with_(D+("parameters",),["p","p"]),
 "root is no site":with_(D+("root",),"nowhere"),
 "rules not a list":with_(G+("rules",),{"0":{}}),
 "rule body is no site":with_(G+("rules",),[{"patterns":[["var","y"]],"body":"nowhere"}]),
 "pattern variable empty":with_(G+("rules",),[{"patterns":[["var",""]],"body":"b"}]),
 "pattern variable has a dot":with_(G+("rules",),[{"patterns":[["var","y.z"]],"body":"b"}]),
 "pattern variable not a string":with_(G+("rules",),[{"patterns":[["var",7]],"body":"b"}]),
}
raw={"closing bracket with nothing open":b"]","member name missing":b"{1:2}","member name missing after a comma":b'{"a":1,}',"wrong closing bracket":b"[1}","two values":b"1 2"}
def run(name,data):
    out=[]
    for observer in ("ordinary","linked-exact"):
        r=subprocess.run([harness.RUST]+(["--linked-exact"] if observer!="ordinary" else []),input=data,capture_output=True)
        o=subprocess.run([harness.REF,"E3/b",observer,"program-stdin",str(len(data))],input=data,capture_output=True); out.append((r.returncode,o.returncode))
    ok=all(a==b for a,b in out); global bad; bad+=not ok
    print("same" if ok else "DIFF",out[0],name,"|",r.stderr.decode().strip()[:100] or r.stdout.decode().strip()[:90],"|",o.stderr.decode().strip()[:130])
def run_plain():
    data=(json.dumps(base(),separators=(",",":"))+"\n").encode()
    return [(subprocess.run([harness.RUST]+o,input=data,capture_output=True).returncode,subprocess.run([harness.REF,"E3/b",x,"program-stdin",str(len(data))],input=data,capture_output=True).returncode) for o,x in (([],"ordinary"),(["--linked-exact"],"linked-exact"))]
bad=0
if __name__=="__main__":
    for k,d in cases.items(): run(k,(json.dumps(d,separators=(",",":"))+"\n").encode())
    assert run_plain()==[(0,0),(0,0)], "the base must run"
    for k,d in raw.items(): run(k,d)
    print(len(cases)+len(raw),"documents,",bad,"with different exit codes"); sys.exit(bool(bad))
