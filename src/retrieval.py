"""Vector-only (teks profil) vs Vector+Graph (VectorCypherRetriever)."""
from neo4j import GraphDatabase
from neo4j_graphrag.retrievers import VectorRetriever, VectorCypherRetriever
from config import *
from embedder import E5Embedder

drv=GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER,NEO4J_PASSWORD))
emb=E5Embedder()

# Baseline: hanya kandidat vektor + teks profil
baseline=VectorRetriever(drv, INDEX_NAME, emb, return_properties=["book_id","title","text_profile"])

# EXPAND: 1 hop ke Author/Genre/SubGenre/Publisher + buku sepenulis (dibatasi $max_related)
EXPAND = """
MATCH (node)-[:WRITTEN_BY]->(a:Author)
MATCH (node)-[:IN_GENRE]->(g:Genre)
MATCH (node)-[:IN_SUBGENRE]->(s:SubGenre)
MATCH (node)-[:PUBLISHED_BY]->(p:Publisher)
OPTIONAL MATCH (node)-[:SAME_AUTHOR_AS]-(o:Book)
WITH node, score, a, g, s, p, collect(DISTINCT {id:o.book_id, title:o.title})[..$max_related] AS same_author
RETURN node.book_id AS book_id, node.title AS title, node.height AS height,
       a.name AS author, g.name AS genre, s.name AS subgenre, p.name AS publisher,
       same_author AS same_author_books, score
"""
graph=VectorCypherRetriever(drv, INDEX_NAME, EXPAND, emb)

def search(q, k=3, mode="graph"):
    if mode=="vector":
        res=baseline.search(query_text=q, top_k=k)
    else:
        res=graph.search(query_text=q, top_k=k, query_params={"max_related":MAX_RELATED})
    return res.items
