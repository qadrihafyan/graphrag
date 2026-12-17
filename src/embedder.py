"""Adapter embedding lokal (multilingual-e5-small, 384 dim) untuk neo4j-graphrag."""
from sentence_transformers import SentenceTransformer
from neo4j_graphrag.embeddings.base import Embedder
from config import EMBED_MODEL
_model=None
def model():
    global _model
    if _model is None: _model=SentenceTransformer(EMBED_MODEL)
    return _model
class E5Embedder(Embedder):
    def embed_query(self, text: str) -> list[float]:
        return model().encode("query: "+text, normalize_embeddings=True).tolist()
def embed_passages(texts):
    return model().encode(["passage: "+t for t in texts], normalize_embeddings=True, batch_size=16)
