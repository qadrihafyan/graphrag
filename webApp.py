import os
import sys
import json
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BASE_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from retrieval import search
from generate import answer
from config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

app = FastAPI(title="Semantic GraphRAG — Katalog Buku")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


def _browser_bolt_uri(uri: str) -> str:
    """NeoVis berjalan di browser dan memakai driver Bolt; ubah skema neo4j:// ke bolt://."""
    if uri.startswith("neo4j://"):
        uri = "bolt://" + uri[len("neo4j://"):]
    return uri.replace("localhost", "127.0.0.1")


class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: str = "graph"  # "graph" atau "vector"


import ast
import re


def _parse_record_string(text: str) -> dict:
    data = {}
    if not isinstance(text, str):
        return data

    stripped = text.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = ast.literal_eval(stripped)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

    # Format baris "key: value" (umum pada output VectorCypherRetriever neo4j-graphrag)
    for line in stripped.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if k and v:
                if v.startswith("[") and v.endswith("]"):
                    try:
                        parsed_list = ast.literal_eval(v)
                        if isinstance(parsed_list, list):
                            data[k] = parsed_list
                            continue
                    except Exception:
                        pass
                data[k] = v

    # Format <Record key='val' ...>
    for match in re.finditer(r"(\w+)=('(?:\\'|[^'])*'|\"(?:\\\"|[^\"])*\"|[^,\s>]+)", text):
        key = match.group(1)
        raw_val = match.group(2)
        try:
            data[key] = ast.literal_eval(raw_val)
        except Exception:
            data[key] = raw_val.strip("'\"")

    return data


def _serialize_item(item) -> dict:
    meta = getattr(item, "metadata", None) or {}
    content = getattr(item, "content", "")

    parsed = {}
    if isinstance(content, dict):
        parsed = content
    elif isinstance(content, str):
        try:
            loaded = json.loads(content)
            if isinstance(loaded, dict):
                parsed = loaded
        except Exception:
            parsed = _parse_record_string(content)

    def pick(*keys, default="-"):
        for k in keys:
            if k in parsed and parsed[k] is not None and parsed[k] != "":
                return parsed[k]
            if isinstance(meta, dict) and k in meta and meta[k] is not None and meta[k] != "":
                return meta[k]
        return default

    score = pick("score", default=None)
    same_author = pick("same_author_books", "same_author", default=[])
    if not isinstance(same_author, list):
        same_author = []

    content_str = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, default=str)

    return {
        "book_id": pick("book_id", "id", default="-"),
        "title": pick("title", default="-"),
        "author": pick("author", default="-"),
        "genre": pick("genre", default="-"),
        "subgenre": pick("subgenre", default="-"),
        "publisher": pick("publisher", default="-"),
        "height": pick("height", default="-"),
        "score": score,
        "same_author_books": same_author,
        "content": content_str,
    }


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    test_questions = []
    q_path = os.path.join(BASE_DIR, "data", "test_questions.json")
    if os.path.exists(q_path):
        with open(q_path, "r", encoding="utf-8") as f:
            test_questions = json.load(f)

    res_path = os.path.join(BASE_DIR, "results", "results.json")
    has_results = os.path.exists(res_path)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "test_questions": test_questions,
            "has_results": has_results,
            "neo4j_browser_url": _browser_bolt_uri(NEO4J_URI),
            "neo4j_user": NEO4J_USER,
            "neo4j_password": NEO4J_PASSWORD,
        },
    )


@app.post("/api/ask")
async def ask_question(payload: QueryRequest):
    try:
        items = search(payload.question, k=payload.top_k, mode=payload.mode)
        gen = answer(payload.question, items)
        candidates = [_serialize_item(it) for it in items]

        return JSONResponse({
            "status": "success",
            "question": payload.question,
            "mode": payload.mode,
            "top_k": payload.top_k,
            "candidates": candidates,
            "answer": gen.get("answer", ""),
            "citations": gen.get("cited", []),
            "invalid_citations": gen.get("invalid", []),
            "citation_status": gen.get("status", "OK"),
        })
    except Exception as e:
        return JSONResponse(
            {"status": "error", "message": str(e)},
            status_code=500,
        )


@app.get("/api/evaluation")
async def get_evaluation():
    res_path = os.path.join(BASE_DIR, "results", "results.json")
    if not os.path.exists(res_path):
        return JSONResponse({
            "status": "not_found",
            "message": "Jalankan python src/evaluate.py terlebih dahulu.",
        })
    with open(res_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return JSONResponse({"status": "ok", "data": data})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("webApp:app", host="127.0.0.1", port=8000, reload=True)