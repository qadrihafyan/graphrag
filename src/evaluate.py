"""Eksperimen top-k 1/3/5 + Hit@k + simpan JSON hasil AKTUAL."""
import json, time
from retrieval import search
from generate import answer
Q=json.load(open("data/test_questions.json"))
import re
def book_id(i):
    """Ambil book_id dari dict (vector) atau string Record (graph)."""
    c=i.content
    if isinstance(c,dict): return c.get("book_id")
    m=re.search(r"book_id'?[=:] ?'(B\d\d)'",str(c)); return m.group(1) if m else None
def score_of(i):
    s=(i.metadata or {}).get("score")
    if s is None:
        m=re.search(r"score=([0-9.]+)",str(i.content)); s=float(m.group(1)) if m else None
    return s
def main():
    out=[]
    for q in Q:
        row={"id":q["id"],"question":q["question"],"expected":q["expected"],"runs":{}}
        for k in (1,3,5):
            for mode in ("vector","graph"):
                t=time.time(); items=search(q["question"],k,mode)
                got=[book_id(i) for i in items]
                row["runs"][f"{mode}_k{k}"]={"retrieved":got,"scores":[score_of(i) for i in items],
                    "hit":bool(set(got)&set(q["expected"])) if q["expected"] else None,
                    "recall":len(set(got)&set(q["expected"]))/len(q["expected"]) if q["expected"] else None,
                    "sec":round(time.time()-t,3)}
        items=search(q["question"],3,"graph"); row["generation"]=answer(q["question"],items)
        out.append(row)
    json.dump(out,open("results/results.json","w"),indent=2,default=str)
    ans=[r for r in out if r["expected"]]
    for k in (1,3,5):
        for mode in ("vector","graph"):
            h=sum(r["runs"][f"{mode}_k{k}"]["hit"] for r in ans)
            print(f"Hit@{k} {mode}: {h}/{len(ans)}")
if __name__=="__main__": main()
