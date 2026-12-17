import os
from dotenv import load_dotenv
load_dotenv()
NEO4J_URI=os.getenv("NEO4J_URI","neo4j://localhost:7687")
NEO4J_USER=os.getenv("NEO4J_USER","neo4j")
NEO4J_PASSWORD=os.getenv("NEO4J_PASSWORD","")
NEO4J_DATABASE=os.getenv("NEO4J_DATABASE","neo4j")
GROQ_API_KEY=os.getenv("GROQ_API_KEY","")
GROQ_MODEL=os.getenv("GROQ_MODEL","openai/gpt-oss-20b")
EMBED_MODEL=os.getenv("EMBED_MODEL","intfloat/multilingual-e5-small")
INDEX_NAME="book_embedding_idx"; VECTOR_PROP="embedding_book"; DIM=384
MAX_RELATED=10   # batas ekspansi graph (hop=1 via penulis/penerbit/subgenre)
