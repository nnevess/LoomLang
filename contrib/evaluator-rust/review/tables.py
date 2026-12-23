"""tables.py FOLDER   the tables of the main comparison, from the files that campaign.py wrote there.
They must be called GENERATOR-PROFILE-*.json, for example mine-a3a-pair-31000000.json."""
import collections, glob, json, sys
sys.dont_write_bytecode=True
import rules
cells=[(g,p) for g in ("mine","author") for p in ("a3a-pair","a3b-pair")]
data={c:[json.load(open(f)) for f in sorted(glob.glob(sys.argv[1]+f"/{c[0]}-{c[1]}-*.json"))] for c in cells}
def total(c,k):
    out=collections.Counter()
    for d in data[c]: out.update(d[k])
    return out
print("cell | documents | distinct | seeds | differences | errors | known")
seen=set(); every=0
for c in cells:
    ds=data[c]; digests=[x for d in ds for x in d["digests"]]; every+=len(digests); seen|=set(digests)
    seeds=sorted((d["first"],d["count"]) for d in ds)
    print(*c,"|",sum(d["documents"] for d in ds),"|",len(set(digests)),"|",f"{seeds[0][0]}..{seeds[-1][0]+seeds[-1][1]-1}" if seeds else "","|",sum(len(d["diffs"]) for d in ds),"|",sum(len(d["errors"]) for d in ds),"|",dict(total(c,"known")))
print("all",every,"distinct",len(seen))
for observer in ("ordinary","linked-exact"):
    kinds=sorted({k.split(" | ")[1] for c in cells for k in total(c,"kinds") if k.startswith(observer)})
    print("\n"+observer,*[f"{g} {p[:3]}" for g,p in cells],"all",sep=" | ")
    for k in kinds:
        row=[total(c,"kinds").get(observer+" | "+k,0) for c in cells]; print(k,*row,sum(row),sep=" | ")
print("\nevents (linked-exact runs)")
rows=sorted({e for c in cells for e in total(c,"events")})
for e in rows: r=[total(c,"events").get(e,0) for c in cells]; print(e,*r,sum(r),sep=" | ")
print("sum",*[sum(total(c,"events").values()) for c in cells],sep=" | ")
tags={g:collections.Counter() for g in ("mine","author")}
for (g,p) in cells: tags[g].update(total((g,p),"tags"))
print("\nrule points",len(rules.R),"mine",sum(1 for t in rules.R if tags["mine"][t]),"author",sum(1 for t in rules.R if tags["author"][t]),"either",sum(1 for t in rules.R if tags["mine"][t]+tags["author"][t]))
print("not reached by either:",[t for t in rules.R if not tags["mine"][t]+tags["author"][t]])
print("only by the author's:",[t for t in rules.R if tags["author"][t] and not tags["mine"][t]])
print("reached fewer than 5 times:",sorted((tags["mine"][t]+tags["author"][t],t) for t in rules.R if 0<tags["mine"][t]+tags["author"][t]<5))
print("not reached by the author's, by family:",dict(collections.Counter(t.split(".")[0] for t in rules.R if not tags["author"][t])))
print("not in the list:",[t for g in tags for t in tags[g] if t not in rules.R])
