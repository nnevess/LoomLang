"""big.py FIRST COUNT DIGITS [rust]   programs over long naturals: get, add, sub, compare and length on numbers of
up to DIGITS digits, in both spellings, with grants near powers of 2^64. Three-way comparison, or model against
Rust alone with the word rust."""
import collections, json, random, sys, time
sys.set_int_max_str_digits(0)
import harness, model
def number(rng, top):
    size=rng.choice([1,2,17,18,19,20,36,37,38,39,rng.randint(1,60),rng.randint(560,600),rng.randint(1140,1170),rng.randint(1,top),top])
    size=min(size,top); kind=rng.randrange(9)
    if kind==0: return 10**size-1
    if kind==1: return 10**(size-1)
    if kind==2: return 2**rng.randint(1,size*10//3)+rng.choice([-1,0,1])
    if kind==3: return 10**(size-1)+rng.randint(0,9)
    if kind==4: return (2**64)**rng.randint(1,max(1,size//19))-rng.randint(0,2)
    if kind==5: return 10**(18*rng.randint(1,max(1,size//18)))-rng.randint(0,2)
    if kind==6: return int("".join(rng.choice(["000000000000000000","999999999999999999","000000000000000001","1"]) for _ in range(max(1,size//18)))or"0")
    if kind==7: return sum(1<<(60*rng.randint(0,max(1,size//18))) for _ in range(4))
    return rng.randrange(10**size)
def make(seed, top):
    rng=random.Random(f"big {seed}"); n=rng.randint(2,5); numbers=[]
    while len(numbers)<n:
        x=number(rng,top)
        if numbers and rng.random()<.35: x=max(0,rng.choice(numbers)+rng.choice([-1,0,1,2**64,-2**64,10**18]))
        numbers.append(x)
    pool,labels={},{}
    for x in numbers:
        if x in labels: continue
        labels[x]=f"n{len(pool)}"
        pool[labels[x]]=["natural",max(1,x.bit_length()),"".join(reversed(bin(x)[2:]))] if rng.random()<.4 else x
    for i in range(n):
        if i not in labels: labels[i]=f"i{i}"; pool[labels[i]]=i
    pool["t"]=["tuple",[labels[x] for x in numbers]]
    sites,fields={},[]
    def new(form): name=f"s{len(sites)}"; sites[name]=form; return name
    def pick():
        i=rng.randrange(n)
        return new(["get",new(["local","d.p"]),new(["literal",labels[i]])])
    for _ in range(rng.randint(2,6)):
        k=rng.randrange(6)
        if k==0: fields.append(pick())
        elif k==5: fields.append(new(["length",pick()]))
        else:
            left=pick()
            if rng.random()<.25: left=new(["prim",rng.choice(["add","sub"]),[left,pick()]])
            fields.append(new(["prim",["add","sub","compare","sub"][k-1],[left,left if rng.random()<.1 else pick()]]))
    sites["r"]=["tuple",fields]
    base=[2**64,2**128,2**192,10**19,10**38,10**rng.randint(5,60)]
    grant={"W":rng.choice(base)+rng.randrange(20000),"C":rng.choice(base)+rng.randrange(20000)}
    priced=[s for s in sites]
    context={"admission":"A","admission_map":"M","build":"B0","descriptors":{"canonical":"K0","hash":"H0","profile":rng.choice(["a3a-pair","a3b-pair"])},"export":"b","program":"P","schedule":"no-external-interruption","scope":"serial-root"}
    doc={"batch":"E3","start":"big","context":context,"pool":pool,"admissions":{"h":"t"},"offered":["h"],"grant":grant,"declarations":[],
         "program":{"entry":"d","definitions":{"d":{"parameters":["p"],"root":"r","sites":sites}}},"selection":["d",rng.choice(priced),1],"builtin_pool":[]}
    return doc,(json.dumps(doc,separators=(",",":"),ensure_ascii=False)+"\n").encode()
def main():
    first,count,top=map(int,sys.argv[1:4]); only="rust" in sys.argv[4:]; harness.limit_children()
    kinds,bad,start,longest,reruns=collections.Counter(),0,time.time(),0,0
    for seed in range(first,first+count):
        doc,data=make(seed,top); docs=[data]
        # a second grant that runs out inside the program: a part of what the full run pays
        full=harness.expected(data,"ordinary",limit=10**6)
        if full["end"]=="returned":
            rng=random.Random(f"cut {seed}")
            doc["grant"]={"W":max(0,full["paid"][0]-rng.choice([0,1,rng.randint(0,max(1,full["paid"][0]))])),"C":max(0,full["paid"][1]-rng.choice([0,0,1,rng.randint(0,max(1,full["paid"][1]))]))}
            docs.append((json.dumps(doc,separators=(",",":"),ensure_ascii=False)+"\n").encode())
        for data in docs:
            longest=max(longest,len(data)); reruns+=1
            if only:
                for o in harness.OBSERVERS:
                    m,r=harness.expected(data,o,limit=10**6),harness.rust(data,o); names=harness.differences(m,r)
                    kinds[m["end"]]+=1
                    if names: bad+=1; print("DIFF",seed,o,names)
            else:
                found,ks=harness.one(data,limit=10**6)
                for m,r,o in ks: kinds[m["end"]]+=1
                if found: bad+=1; print("DIFF",seed,[(f[0],f[1],f[2]) for f in found])
    print(f"seeds {first}..{first+count-1}, up to {top} digits, {'model/Rust' if only else 'three ways'}: {reruns} documents, longest {longest} bytes, {dict(kinds)}, {bad} differences, {time.time()-start:.0f} s")
    return bool(bad) or not reruns
if __name__=="__main__": sys.exit(main())
