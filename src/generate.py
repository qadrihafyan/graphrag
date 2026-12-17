"""Generasi jawaban Groq + validasi sitasi [B01]."""
import re, json
from groq import Groq
from config import *
client=Groq(api_key=GROQ_API_KEY)
SYSTEM=("Anda asisten katalog buku. Jawab HANYA dari BUKTI. Setiap fakta wajib diberi sitasi [Bxx] "
        "sesuai book_id. Jika bukti kosong atau tidak memuat jawaban, katakan "
        "'Informasi tidak tersedia pada data.' dan jangan menebak. Jangan menambah fakta di luar bukti.")
def answer(question, items):
    ev=[i.content for i in items]
    if not ev: return {"answer":"Informasi tidak tersedia pada data.","status":"NO_EVIDENCE","cited":[]}
    r=client.chat.completions.create(model=GROQ_MODEL, temperature=0,
        messages=[{"role":"system","content":SYSTEM},
                  {"role":"user","content":f"BUKTI:\n{ev}\n\nPERTANYAAN: {question}"}])
    txt=r.choices[0].message.content
    cited=sorted(set(re.findall(r"[\[\u3010](B\d{2})[\]\u3011]",txt)))
    ids=set(re.findall(r"B\d{2}", json.dumps(ev, default=str)))
    bad=[c for c in cited if c not in ids]
    status="OK" if cited and not bad else ("CITATION_INVALID" if bad else "NO_CITATION")
    if "tidak tersedia" in txt.lower(): status="REFUSED"
    return {"answer":txt,"status":status,"cited":cited,"invalid":bad}
