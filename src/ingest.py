"""CSV subset -> Neo4j, lalu buat embedding (cache + resume) dan cek index ONLINE."""
import json, os, time, hashlib, pandas as pd
from neo4j import GraphDatabase
from config import *
from embedder import embed_passages

CACHE=".cache/embeddings.json"
def main():
    df=pd.read_csv("data/books_subset26.csv")
    drv=GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER,NEO4J_PASSWORD), database=NEO4J_DATABASE)
    with drv.session() as s:
        for st in open("cypher/01_schema.cypher").read().split(";"):
            if st.strip(): s.run(st)
        load=open("cypher/02_load.cypher").read().split(";\n")
        s.run(load[0].strip().rstrip(";"), rows=df.to_dict("records"))
        s.run(load[1].strip().rstrip(";"))
        # embedding dengan cache + resume (hash teks sebagai kunci)
        os.makedirs(".cache",exist_ok=True)
        cache=json.load(open(CACHE)) if os.path.exists(CACHE) else {}
        todo=[(r.book_id,r.text_profile,hashlib.sha1(r.text_profile.encode()).hexdigest()) for r in df.itertuples()
              if cache.get(r.book_id,{}).get("h")!=hashlib.sha1(r.text_profile.encode()).hexdigest()]
        if todo:
            vecs=embed_passages([t[1] for t in todo])
            for (bid,_,h),v in zip(todo,vecs): cache[bid]={"h":h,"v":v.tolist()}
            json.dump(cache,open(CACHE,"w"))
        rows=[{"id":k,"v":c["v"]} for k,c in cache.items()]
        s.run("UNWIND $rows AS r MATCH (b:Book {book_id:r.id}) "
              "CALL db.create.setNodeVectorProperty(b,$prop,r.v) "
              "SET b.embed_model=$m, b.embed_dim=$d, b.embed_at=datetime()",
              rows=rows, prop=VECTOR_PROP, m=EMBED_MODEL, d=DIM)
        for _ in range(30):   # tunggu index ONLINE
            r=s.run("SHOW INDEXES YIELD name,state,populationPercent WHERE name=$n RETURN state,populationPercent",n=INDEX_NAME).single()
            if r and r["state"]=="ONLINE" and r["populationPercent"]==100: print("Index ONLINE",r.data()); break
            time.sleep(2)
        print("embedded:", s.run("MATCH (b:Book) RETURN count(b.embedding_book) AS n").single()["n"], "baru dihitung:",len(todo))
if __name__=="__main__": main()
