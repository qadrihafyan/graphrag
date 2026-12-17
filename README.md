# Semantic GraphRAG — Katalog Buku (Neo4j + NeoVis + Groq)

Proyek praktikum **GraphRAG (Graph Retrieval-Augmented Generation)** untuk katalog buku. Sistem menggabungkan pencarian vektor (embedding) dengan ekspansi relasi graph Neo4j, lalu memakai LLM Groq untuk menjawab pertanyaan **hanya berdasarkan bukti yang ditemukan**. Jawaban divalidasi sitasinya, sedangkan di browser pengguna melihat **chatbot dua kolom** dengan **sub-graf bukti NeoVis** yang berubah sesuai pertanyaan.

> Dokumentasi ini mencakup fitur, arsitektur, skema data, logika retrieval/generasi, alur UI, API, cara menjalankan, hasil pengujian, batasan, dan ide pengembangan — disusun agar mudah dijadikan bahan laporan.

---

## 1. Ringkasan Cepat

| Aspek | Nilai |
|---|---|
| Dataset | `data/books_new.csv` (211 baris) → subset **26 buku** (`data/books_subset26.csv`) |
| Graph Neo4j | **59 node**, **137 relasi** |
| Node | Book 26, Author 15, Genre 5, SubGenre 8, Publisher 5 |
| Relasi | `WRITTEN_BY`, `IN_GENRE`, `IN_SUBGENRE`, `PUBLISHED_BY`, `PART_OF`, `SAME_AUTHOR_AS` |
| Vector index | `book_embedding_idx` pada `Book.embedding_book` (384 dimensi, cosine, ONLINE) |
| Embedding model | `intfloat/multilingual-e5-small` (lokal via `sentence-transformers`) |
| LLM | Groq, model kerja proyek ini: `openai/gpt-oss-20b` |
| Backend | FastAPI + Uvicorn (`webApp.py`) |
| Retrieval library | `neo4j-graphrag` (`VectorRetriever`, `VectorCypherRetriever`) |
| Frontend | Jinja2 + Tailwind CSS (CDN) + NeoVis.js lokal yang dipatch |
| Mode pencarian | `graph` = Vector + Graph EXPAND (default), `vector` = Vector-Only baseline |
| Evaluasi | Hit@1 **6/7**, Hit@3 **7/7**, Hit@5 **7/7** untuk vector & graph |
| Verifikasi UI | 8 pertanyaan uji + mode vector `top_k=5` + klik node + panel evaluasi |

Contoh tampilan:

![Overview chatbot dan graf penuh](screenshot/01_overview.png)

![Contoh jawaban Q7 dan sub-graf bukti](screenshot/09_Q7_wiley.png)

---

## 2. Fitur Utama

### 2.1 Chatbot dua kolom
- **Kolom kiri**: percakapan chat (gelembung user/AI), indikator mengetik, tombol saran pertanyaan, textarea input, pilihan mode retrieval (`Vector + Graph (EXPAND)` / `Vector-Only`), pilihan `top_k` (3 atau 5), tombol **Kirim**, dan tombol **Percakapan Baru**.
- **Kolom kanan**: kartu **Sub-Graf Bukti (NeoVis.js)**, panel detail node saat node diklik, dan kartu **Bukti Retrieval & Sitasi** berisi tabel kandidat + status validasi sitasi + tombol ringkasan evaluasi.
- Layout responsif: dua kolom pada layar lebar (`lg:grid-cols-12`, chat 5/12 dan kanan 7/12), menumpuk satu kolom pada layar kecil. Kolom kanan dapat di-scroll.

### 2.2 Dua mode retrieval
- **Vector-Only (baseline)**: `VectorRetriever` mengambil `top_k` buku paling mirip dari vector index dan mengembalikan `book_id`, `title`, `text_profile`.
- **Vector + Graph EXPAND**: `VectorCypherRetriever` mengambil `top_k` buku dari vector index lalu mengekspansi 1-hop ke `Author`, `Genre`, `SubGenre`, `Publisher`, dan mengumpulkan buku lain dengan penulis yang sama (`SAME_AUTHOR_AS`) hingga maksimal `MAX_RELATED = 10` buku per hasil.

### 2.3 Jawaban LLM dengan sitasi tervalidasi
- Groq dipanggil dengan `temperature=0` dan system prompt ketat: jawab **hanya dari BUKTI**, wajib sitasi `[Bxx]`, dan katakan `Informasi tidak tersedia pada data.` bila bukti tidak memuat jawaban.
- Sitasi diambil dari jawaban dengan regex `[Bxx]` maupun `【Bxx】`, lalu dicek apakah ID buku tersebut benar-benar ada dalam bukti retrieval.
- Status sitasi yang dikembalikan: `OK`, `CITATION_INVALID`, `NO_CITATION`, `REFUSED`, atau `NO_EVIDENCE`.

### 2.4 Sub-graf bukti dinamis per pertanyaan
- Graf di sisi kanan **tidak** selalu menampilkan seluruh database.
- Setelah jawaban masuk, frontend membangun Cypher dinamis dari `book_id` kandidat retrieval + semua `book_id` di `same_author_books`, lalu memanggil `neoViz.renderWithCypher(cypher)`.
- Hasilnya hanya node/relasi yang relevan dengan pertanyaan tersebut. Contoh: Q7 “Wiley” menyusut dari 59 node / 137 relasi menjadi **15 node / 14 relasi**.
- Tombol **Graf Penuh** mengembalikan graf overview seluruh database (`MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 300`).
- Untuk pertanyaan tanpa kandidat (mis. di luar data), ditampilkan overlay “Tidak ada kandidat graph untuk dijawab” dan status `0 node • 0 relasi`.

### 2.5 Klik node → data sumber asli
- Klik node pada canvas NeoVis membuka panel detail di bawah graf.
- Panel menampilkan judul node dan field yang sudah dirapikan:
  - **Book**: `book_id`, penulis, genre, subgenre, penerbit, `height`, dan skor cosine jika node berasal dari kandidat retrieval.
  - **Author / Genre / SubGenre / Publisher**: nama.
- Data pengayaan diambil dari `candidateById` (hasil `/api/ask`); bila tidak ada, fallback mengekstrak penulis/genre/subgenre/penerbit dari `text_profile`.
- Properti mentah Neo4j ditampilkan dalam blok JSON (`Data Sumber Asli`), tetapi properti vektor (`embedding_book`, `embedding`) dihapus agar tidak memenuhi panel.

### 2.6 Bukti retrieval & transparansi
- Tabel bukti menampilkan **ID, Judul, Penulis, Genre/Subgenre, Penerbit, Skor Cosine, Ekspansi `SAME_AUTHOR_AS`**.
- Badge sitasi (`Status: OK` / `REFUSED` / dll.) dan daftar sitasi ditampilkan di header kartu bukti dan di gelembung jawaban.
- Tombol **Lihat ringkasan evaluasi (results.json)** memanggil `/api/evaluation` dan menampilkan JSON hasil evaluasi di panel.

### 2.7 Visualisasi NeoVis yang sudah diperbaiki
- Memakai **NeoVis.js 2.0.2 lokal** di `static/neovis.js` (bukan CDN) yang sudah dipatch agar kompatibel dengan `neo4j-driver` baru.
- Tanpa patch, relasi dari driver baru memiliki `identity: null` sehingga semua edge dianggap ber-ID sama dan graf “runtuh” menjadi satu relasi. Patch menambahkan fallback ID relasi: `elementId` atau gabungan `start-type-end`.
- Pewarnaan node per label: Book (indigo), Author (amber), Genre (emerald), SubGenre (cyan), Publisher (pink).
- Label node Book memakai `title`; tooltip memakai callback `title` NeoVis yang menerima node Neo4j mentah.
- Edge berwarna sesuai tipe, melengkung dinamis (`smooth.type: dynamic`), dengan panah; `SAME_AUTHOR_AS` putus-putus.
- Physics Barnes–Hut dijalankan saat render, lalu setelah stabil grafik di-`fit` otomatis dan physics dimatikan agar posisi tidak bergeser. Ambang zoom berbeda untuk graf kecil (≤ 28 node) dan graf besar (> 28 node).

### 2.8 Cache & resume embedding
- `src/ingest.py` menyimpan embedding di `.cache/embeddings.json` dengan kunci `book_id` dan hash SHA-1 dari `text_profile`.
- Saat ingest dijalankan ulang, hanya teks yang berubah yang dihitung ulang embedding-nya (resume/cache). Proses ini juga berguna saat eksperimen mengubah deskripsi profil buku.

---

## 3. Arsitektur Sistem

```
┌──────────────────────────┐
│ data/books_new.csv       │  211 baris data mentah
│ (Title, Author, Genre,   │
│  SubGenre, Height,       │
│  Publisher)              │
└─────────────┬────────────┘
              │ src/build_subset.py
              ▼
┌──────────────────────────┐      results/data_stats.json
│ data/books_subset26.csv  │─────► (statistik dataset)
│ 26 buku + text_profile   │
└─────────────┬────────────┘
              │ src/ingest.py + cypher/01_schema.cypher, 02_load.cypher
              ▼
┌──────────────────────────────────────────────┐
│ Neo4j lokal (neo4j://localhost:7687)         │
│  • Graph: 59 node, 137 relasi                │
│  • Vector index: book_embedding_idx (384-d)  │
│  • Properti: Book.embedding_book             │
└───────┬──────────────────────────────▲───────┘
        │ neo4j-graphrag               │ Bolt (NeoVis di browser)
        ▼                              │
┌──────────────────────────┐           │
│ src/retrieval.py         │           │
│  VectorRetriever         │           │
│  VectorCypherRetriever   │           │
└─────────────┬────────────┘           │
              │ items (bukti)          │
              ▼                        │
┌──────────────────────────┐           │
│ src/generate.py          │           │
│  Groq LLM + validasi     │           │
│  sitasi [Bxx]            │           │
└─────────────┬────────────┘           │
              │ JSON jawaban + bukti   │
              ▼                        │
┌──────────────────────────┐           │
│ webApp.py (FastAPI)      │           │
│  GET  /                  │           │
│  POST /api/ask           │           │
│  GET  /api/evaluation    │           │
└─────────────┬────────────┘           │
              │ HTTP                   │
              ▼                        │
┌──────────────────────────────────────┴──────┐
│ Browser: templates/index.html + static/     │
│ neovis.js                                   │
│  • Chat & tabel bukti                       │
│  • Sub-graf bukti (Cypher dinamis)          │
│  • Detail node sumber                       │
└─────────────────────────────────────────────┘
```

Penjelasan singkat:
1. **Data preparation** (`build_subset.py`): memilih 26 judul dari CSV, memberi `book_id` (`B01`–`B26`), membuat `text_profile`, dan menulis statistik dataset.
2. **Ingest** (`ingest.py`): membuat constraint & vector index, memuat node/relasi ke Neo4j, menghitung embedding E5 secara batch dengan cache, menulis properti vektor ke Neo4j, lalu menunggu index `ONLINE`.
3. **Retrieval** (`retrieval.py`): mengubah pertanyaan menjadi vektor query E5, mencari `top_k` buku terdekat, dan (pada mode graph) mengekspansi relasi 1-hop.
4. **Generation** (`generate.py`): mengirim bukti + pertanyaan ke Groq, mengambil jawaban, memvalidasi sitasi.
5. **Web API** (`webApp.py`): menyajikan halaman, memproses pertanyaan, mengembalikan kandidat + jawaban + status sitasi, dan menyajikan results evaluasi.
6. **Browser**: menampilkan chat dan tabel bukti, lalu meminta NeoVis menggambar sub-graf bukti langsung dari Neo4j via Bolt.

---

## 4. Skema Graph & Dataset

### 4.1 Node

| Label | Kunci unik | Properti | Jumlah |
|---|---|---|---|
| `Book` | `book_id` | `title`, `height`, `text_profile`, `embedding_book` (list 384 float), `embed_model`, `embed_dim`, `embed_at` | 26 |
| `Author` | `name` | `name` | 15 |
| `Genre` | `name` | `name` | 5 |
| `SubGenre` | `name` | `name` | 8 |
| `Publisher` | `name` | `name` | 5 |

Constraint dibuat di `cypher/01_schema.cypher`:
- `book_id` (Book) UNIQUE
- `author_nm` (Author.name) UNIQUE
- `genre_nm` (Genre.name) UNIQUE
- `sub_nm` (SubGenre.name) UNIQUE
- `pub_nm` (Publisher.name) UNIQUE
- Vector index `book_embedding_idx` pada `Book.embedding_book` dengan `vector.dimensions: 384`, `vector.similarity_function: 'cosine'`.

### 4.2 Relasi

| Tipe relasi | Arah | Jumlah | Makna |
|---|---|---|---|
| `WRITTEN_BY` | `(Book)-[:WRITTEN_BY]->(Author)` | 26 | Buku ditulis oleh penulis |
| `IN_GENRE` | `(Book)-[:IN_GENRE]->(Genre)` | 26 | Genre buku |
| `IN_SUBGENRE` | `(Book)-[:IN_SUBGENRE]->(SubGenre)` | 26 | Subgenre buku |
| `PUBLISHED_BY` | `(Book)-[:PUBLISHED_BY]->(Publisher)` | 26 | Penerbit buku |
| `PART_OF` | `(SubGenre)-[:PART_OF]->(Genre)` | 10 | Subgenre merupakan bagian dari genre |
| `SAME_AUTHOR_AS` | `(Book)-[:SAME_AUTHOR_AS]->(Book)` | 23 | Dua buku ditulis penulis yang sama |

Catatan:
- `SAME_AUTHOR_AS` dibuat satu arah dengan syarat `b1.book_id < b2.book_id` agar tidak duplikat; query retrieval memakai pencocokan relasi dua arah (`-[:SAME_AUTHOR_AS]-`).
- Total node = 26 + 15 + 5 + 8 + 5 = **59**; total relasi = 26 + 26 + 26 + 26 + 10 + 23 = **137**.

### 4.3 Dataset dan `text_profile`

`src/build_subset.py`:
- Membaca `data/books_new.csv` (211 baris) dengan kolom `Title, Author, Genre, SubGenre, Height, Publisher`.
- Menghapus duplikat judul (`keep="first"`), lalu memfilter 26 judul pada konstanta `SUBSET_TITLES`.
- Mengurutkan berdasarkan `author`, `title`, memberi `book_id` `B01`…`B26`.
- Membuat satu teks profil per buku **hanya dari fakta CSV**:

```text
Buku berjudul "<title>" ditulis oleh <author>. Genre: <genre>; subgenre: <subgenre>. Penerbit: <publisher>. Tinggi buku: <height> (satuan sesuai data sumber).
```

- Statistik tersimpan di `results/data_stats.json`:
  - `rows_raw`: 211
  - `duplicate_titles`: 1
  - `subset_books`: 26
  - `authors`: 15, `genres`: 5, `subgenres`: 8, `publishers`: 5
  - `books_per_author`: Steinbeck 6, Sen 3, Tharoor 3, Dubner 2, Capra 2, sisanya 1
  - `same_author_pairs`: 23

`text_profile` inilah yang di-embed menjadi vektor pencarian semantik. Karena hanya memuat fakta dari CSV, pertanyaan seperti “tahun terbit” atau “isi ringkasan novel” memang tidak dapat dijawab dan diharapkan ditolak (Q8).

---

## 5. Alur dan Logika Pipeline Data

### 5.1 `src/build_subset.py`
1. Baca CSV mentah.
2. Pilih 26 judul, beri `book_id`.
3. Bangun `text_profile` per buku.
4. Tulis `data/books_subset26.csv` dan `results/data_stats.json`.

### 5.2 `cypher/01_schema.cypher` dan `cypher/02_load.cypher`
- `01_schema.cypher`: membuat 5 constraint unik dan vector index `book_embedding_idx`.
- `02_load.cypher`:
  - `UNWIND $rows AS r` lalu `MERGE` Book dan properti `title`, `height`, `text_profile`; `MERGE` Author/Genre/SubGenre/Publisher dan relasinya.
  - `MERGE (s)-[:PART_OF]->(g)` menghubungkan SubGenre ke Genre.
  - Query kedua `MATCH ... WHERE b1.book_id < b2.book_id MERGE (b1)-[:SAME_AUTHOR_AS]->(b2)` membuat relasi buku sepenulis.

### 5.3 `src/ingest.py`
1. Membaca `data/books_subset26.csv`.
2. Membuka driver Neo4j memakai konfigurasi `.env`.
3. Menjalankan statement di `cypher/01_schema.cypher` dan dua bagian `cypher/02_load.cypher`.
4. Menghitung embedding:
   - `todo` = buku yang belum ada di cache atau hash SHA-1 `text_profile`-nya berubah.
   - Memanggil `embed_passages` dengan prefix `passage: `, `normalize_embeddings=True`, batch 16.
   - Menyimpan `{book_id: {"h": hash, "v": vektor}}` ke `.cache/embeddings.json`.
5. Menulis vektor ke Neo4j untuk seluruh baris cache:
   ```cypher
   UNWIND $rows AS r MATCH (b:Book {book_id:r.id})
   CALL db.create.setNodeVectorProperty(b, $prop, r.v)
   SET b.embed_model=$m, b.embed_dim=$d, b.embed_at=datetime()
   ```
6. Menunggu hingga 30 × 2 detik sampai `book_embedding_idx` berstatus `ONLINE` dan `populationPercent == 100`.
7. Mencetak jumlah `Book.embedding_book` dan jumlah embedding yang baru dihitung.

### 5.4 `cypher/03_verify.cypher` (verifikasi manual)
Berisi query untuk mengecek index, jumlah buku ter-embed, dan jumlah relasi per tipe. Hasil aktual proyek:
- Index vektor `book_embedding_idx`: `ONLINE`, population 100%.
- `26 Book`, `26 embedded`.
- 137 relasi sesuai tabel §4.2.

---

## 6. Logika Retrieval

File: `src/retrieval.py`

### 6.1 Embedding query
`src/embedder.py` membungkus `sentence-transformers`:
- Model: `intfloat/multilingual-e5-small` (384 dimensi).
- Passage: `"passage: " + teks` (dipakai saat ingest).
- Query: `"query: " + pertanyaan` (dipakai `E5Embedder.embed_query`).
- Semua vektor dinormalisasi (`normalize_embeddings=True`) dan similarity index memakai **cosine**.

### 6.2 Mode `vector` (baseline)
```python
baseline = VectorRetriever(
    driver, INDEX_NAME, embedder,
    return_properties=["book_id", "title", "text_profile"]
)
res = baseline.search(query_text=question, top_k=k)
```
- Hanya melakukan similarity search pada vector index.
- Hasil berisi `top_k` buku dengan properti `book_id`, `title`, `text_profile` (dan skor cosine dari neo4j-graphrag).
- Karena tidak ada ekspansi relasi, field seperti `author`, `genre`, `subgenre`, `publisher`, `height`, `same_author_books` tidak tersedia dan akan diserialisasi sebagai `"-"` / `[]` oleh `webApp.py`.

### 6.3 Mode `graph` (Vector + Graph EXPAND)
```python
EXPAND = """
MATCH (node)-[:WRITTEN_BY]->(a:Author)
MATCH (node)-[:IN_GENRE]->(g:Genre)
MATCH (node)-[:IN_SUBGENRE]->(s:SubGenre)
MATCH (node)-[:PUBLISHED_BY]->(p:Publisher)
OPTIONAL MATCH (node)-[:SAME_AUTHOR_AS]-(o:Book)
WITH node, score, a, g, s, p,
     collect(DISTINCT {id:o.book_id, title:o.title})[..$max_related] AS same_author
RETURN node.book_id AS book_id, node.title AS title, node.height AS height,
       a.name AS author, g.name AS genre, s.name AS subgenre, p.name AS publisher,
       same_author AS same_author_books, score
"""
graph = VectorCypherRetriever(driver, INDEX_NAME, EXPAND, embedder)
res = graph.search(query_text=question, top_k=k, query_params={"max_related": MAX_RELATED})
```
Alurnya:
1. Vector index mencari `top_k` node `Book` terdekat (sama seperti baseline).
2. Untuk setiap Book kandidat, telusuri 1-hop ke Author, Genre, SubGenre, Publisher.
3. Cari buku lain yang terhubung `SAME_AUTHOR_AS` (dua arah), kumpulkan `{id, title}` unik, batasi maksimal `MAX_RELATED = 10` (dari `src/config.py`).
4. Kembalikan satu baris per kandidat berisi metadata lengkap + `same_author_books` + `score`.
5. `webApp.py` menyerialisasi hasil ini ke JSON; `same_author_books` dipakai untuk membangun sub-graf bukti (buku sepenulis ikut ditampilkan di graf meskipun bukan kandidat vektor langsung).

### 6.4 Perbedaan praktis kedua mode

| Hal | `vector` | `graph` |
|---|---|---|
| Sumber kandidat | Vector index saja | Vector index + ekspansi 1-hop |
| Metadata kandidat | `book_id`, `title`, `text_profile` | `book_id`, `title`, `height`, `author`, `genre`, `subgenre`, `publisher`, `same_author_books`, `score` |
| Bukti yang dikirim ke LLM | `text_profile` | hasil `RETURN` Cypher (metadata + `same_author_books`) |
| Graf bukti | Hanya node buku kandidat + relasinya | Kandidat + buku sepenulis + relasinya |
| Kegunaan | Baseline eksperimen | Mode utama untuk pertanyaan relasional (mis. “buku lain penulis yang sama”) |

---

## 7. Logika Generasi Jawaban & Validasi Sitasi

File: `src/generate.py`

### 7.1 Pemanggilan LLM
```python
SYSTEM = (
  "Anda asisten katalog buku. Jawab HANYA dari BUKTI. Setiap fakta wajib diberi sitasi [Bxx] "
  "sesuai book_id. Jika bukti kosong atau tidak memuat jawaban, katakan "
  "'Informasi tidak tersedia pada data.' dan jangan menebak. Jangan menambah fakta di luar bukti."
)
```
- Bukti = `[item.content for item in items]`.
- Jika bukti kosong → langsung `{"answer": "Informasi tidak tersedia pada data.", "status": "NO_EVIDENCE", "cited": []}` tanpa memanggil Groq.
- Jika ada bukti → `client.chat.completions.create(model=GROQ_MODEL, temperature=0, messages=[system, user dengan BUKTI + PERTANYAAN])`.

### 7.2 Ekstraksi & validasi sitasi
1. Cari sitasi dalam teks jawaban dengan regex `[\[\u3010](B\d{2})[\]\u3011]` → mendukung `[B07]` maupun `【B07】`.
2. Kumpulkan semua ID buku valid dari bukti (`re.findall(r"B\d{2}", json.dumps(ev))`).
3. `bad` = sitasi yang tidak ada di bukti.
4. Status awal:
   - `OK` jika ada sitasi dan tidak ada sitasi invalid.
   - `CITATION_INVALID` jika ada sitasi yang tidak ada di bukti.
   - `NO_CITATION` jika tidak ada sitasi sama sekali.
5. Jika teks jawaban mengandung frasa `tidak tersedia` (case-insensitive), status diubah menjadi `REFUSED`.

| Status | Arti | Penanganan UI |
|---|---|---|
| `OK` | Ada sitasi dan semuanya valid terhadap bukti | Badge hijau, chip sitasi tampil |
| `CITATION_INVALID` | Ada sitasi yang tidak ditemukan di bukti | Badge amber |
| `NO_CITATION` | Jawaban tidak menyertakan sitasi | Badge amber |
| `REFUSED` | LLM menyatakan informasi tidak tersedia | Badge amber, tanpa sitasi |
| `NO_EVIDENCE` | Tidak ada bukti retrieval untuk pertanyaan | Badge amber, tanpa sitasi, graf kosong |

> Catatan: validasi sitasi memeriksa **keberadaan ID** di bukti, bukan verifikasi semantik klaim terhadap isi bukti. Ini batasan yang bisa dikembangkan (lihat §14).

### 7.3 Temuan evaluasi: Q6
Pada Q6 (“Selain The Tao of Physics, buku apa lagi yang ditulis oleh penulis yang sama…?”), retrieval berhasil menemukan kandidat yang diharapkan (Hit@1/3/5 = ya), tetapi LLM mengembalikan `Informasi tidak tersedia pada data.` sehingga status menjadi `REFUSED`. Ini **false refusal** dari sisi LLM, konsisten pada `src/evaluate.py` maupun pengujian UI. Bukan kegagalan retrieval atau visualisasi.

---

## 8. Alur Aplikasi Web & API

File: `webApp.py`, `templates/index.html`

### 8.1 Endpoint FastAPI

| Method | Path | Fungsi |
|---|---|---|
| `GET` | `/` | Merender `templates/index.html`; mengirim konteks `test_questions`, `has_results`, dan konfigurasi koneksi NeoVis (`neo4j_browser_url`, `neo4j_user`, `neo4j_password`) dari environment. |
| `POST` | `/api/ask` | Menjalankan retrieval + generasi + serialisasi kandidat; mengembalikan JSON. |
| `GET` | `/api/evaluation` | Membaca `results/results.json`; mengembalikan `{"status":"ok","data":[...]}` atau `{"status":"not_found", ...}`. |
| Static | `/static/*` | Mount `StaticFiles` untuk `static/neovis.js` (NeoVis lokal yang sudah dipatch). |

#### Request `POST /api/ask`
```json
{
  "question": "Buku apa saja dari penerbit Wiley?",
  "top_k": 3,
  "mode": "graph"
}
```
- `mode`: `"graph"` (default) atau `"vector"` (nilai selain `"vector"` akan masuk cabang graph di `search`).
- `top_k`: integer, default 3; UI menyediakan pilihan 3 dan 5.

#### Response `POST /api/ask`
```json
{
  "status": "success",
  "question": "Buku apa saja dari penerbit Wiley?",
  "mode": "graph",
  "top_k": 3,
  "candidates": [
    {
      "book_id": "B14",
      "title": "Identity & Violence",
      "author": "Sen, Amartya",
      "genre": "philosophy",
      "subgenre": "philosophy",
      "publisher": "Penguin",
      "height": 219,
      "score": 0.9177,
      "same_author_books": [
        {"id": "B15", "title": "Rationality & Freedom"},
        {"id": "B13", "title": "Idea of Justice, The"}
      ],
      "content": "..."
    }
  ],
  "answer": "Buku yang diterbitkan oleh Wiley adalah ...",
  "citations": ["B07", "B09"],
  "invalid_citations": [],
  "citation_status": "OK"
}
```
Jika terjadi exception di backend, endpoint mengembalikan HTTP 500:
```json
{"status": "error", "message": "..."}
```

### 8.2 Parsing & serialisasi kandidat (`webApp.py`)
Karena `item.content` dari `neo4j-graphrag` bisa berupa `dict`, string JSON, string `key: value`, atau representasi `Record`:
- `_parse_record_string(text)` mencoba:
  1. `ast.literal_eval` bila teks berbentuk `{...}`;
  2. parsing baris `key: value` (termasuk nilai list `[...]`);
  3. regex pola `key='value'` / `key="value"` / `key=value` untuk format `Record`.
- `_serialize_item(item)`:
  - Mengambil `content` (dict/string) dan `metadata` item.
  - `pick()` mencari field di `content` lalu `metadata`, default `"-"` atau `[]`.
  - Mengembalikan `book_id`, `title`, `author`, `genre`, `subgenre`, `publisher`, `height`, `score`, `same_author_books`, `content` (string).
- `same_author_books` dipastikan berupa list; dimanfaatkan frontend untuk memperluas sub-graf.

### 8.3 Alur satu pertanyaan di UI (end-to-end)

1. **Input pengguna**
   - Pengguna mengetik pertanyaan atau klik chip saran (mengisi textarea via `setQ(i)`).
   - Tekan Enter (tanpa Shift) atau tombol **Kirim** → `runQuery()`.
   - `runQuery` membaca `mode` (`#modeSelect`) dan `top_k` (`#topKSelect`), mencegah permintaan ganda saat `isAsking=true`, menonaktifkan tombol, menambahkan gelembung user, dan indikator mengetik.

2. **Request ke backend**
   - `fetch('/api/ask', {method: 'POST', body: JSON.stringify({question, top_k, mode})})`.

3. **Backend**
   - `search(question, k=top_k, mode=mode)` → daftar `items` bukti.
   - `answer(question, items)` → jawaban Groq + sitasi tervalidasi + status.
   - `candidates = [_serialize_item(it) ...]`.
   - JSON dikembalikan ke frontend.

4. **Render jawaban & bukti**
   - Indikator mengetik dihapus; `addAssistantMessage(data)` menampilkan jawaban, chip sitasi, dan `Status sitasi: ...`.
   - `currentCandidates` dan `candidateById` diperbarui.
   - Badge sitasi & daftar sitasi di kartu bukti diisi.
   - `renderEvidence(candidates)` mengisi `#candidatesTableBody`; jika kosong, `#evidenceEmpty` ditampilkan.

5. **Membangun Cypher sub-graf**
   ```js
   // kumpulkan book_id kandidat + same_author_books[].id
   // sanitasi dengan regex [^A-Za-z0-9_] agar aman disisipkan ke Cypher
   MATCH (b:Book)-[r]-(n)
   WHERE b.book_id IN ['B14','B15','B07','B09']
   RETURN b, r, n
   ```
   - `renderSubgraph(candidates, question)` memperbarui subtitle: `Sub-graf bukti untuk: “...”(N buku kandidat + relasinya)`.
   - Jika tidak ada Cypher (kandidat kosong), overlay kosong ditampilkan, canvas diredupkan, status `0 node • 0 relasi`.

6. **Render NeoVis**
   - Jika `neoViz` belum ada → `initNeo4jGraph(cypher)` membuat instance `NeoVis` dan memanggil `neoViz.render()`.
   - Jika sudah ada → `neoViz.renderWithCypher(cypher)` mengganti data jaringan.
   - Saat event `completed`:
     - Status diperbarui `${nodes.length} node • ${edges.length} relasi`.
     - Physics diaktifkan ulang (`stabilization: 200 iterasi`) agar layout graf baru stabil.
     - Saat `stabilizationIterationsDone`/`stabilized` (atau timeout 1.5 detik), `net.fit(...)` lalu `moveTo(scale * 0.86)` dan physics dimatikan.
     - Untuk graf > 28 node (overview), zoom range 0.42–0.78; untuk graf kecil 0.65–1.05.

7. **Klik node**
   - `attachGraphClick()` memasang listener `click` pada `neoViz.network` (polling hingga network tersedia; diikat ulang setelah `renderWithCypher`).
   - Jika klik mengenai node → `showNodeDetail(node)`:
     - membaca `node.raw.labels` & `node.raw.properties`;
     - mengisi field Book/Author/Genre/SubGenre/Publisher;
     - menampilkan properti mentah tanpa embedding.
   - Klik area kosong canvas → `closeNodeDetail()`.

8. **Reset & overview**
   - Tombol **Percakapan Baru** → `resetChat()`: kosongkan chat, reset bukti/sitasi, tutup detail, panggil `reloadOverview()` → `MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 300` → graf penuh 59 node/137 relasi.
   - Tombol **Graf Penuh** → sama dengan reload overview tanpa menghapus chat.
   - Tombol **Toggle** → sembunyikan/tampilkan panel graf; saat dibuka, `network.fit()` dipanggil.

9. **Panel evaluasi**
   - Tombol **Lihat ringkasan evaluasi (results.json)** → `toggleEval()` menampilkan `#evalSection`, fetch `/api/evaluation`, dan menaruh JSON (`JSON.stringify(data, null, 2)`) ke `#evalJsonBox`.

### 8.4 Detail konfigurasi NeoVis di frontend
- Koneksi Neo4j untuk NeoVis diisi dari environment melalui Jinja di `webApp.py`:
  - `NEO4J_URI` `neo4j://localhost:7687` dikonversi menjadi `bolt://127.0.0.1:7687` oleh `_browser_bolt_uri()` agar cocok dengan NeoVis/driver browser.
  - `NEO4J_USER`, `NEO4J_PASSWORD` diambil dari `.env` dan di-render dengan filter `tojson` ke `config.neo4j` (tidak lagi hardcode di template).
- `labels` NeoVis:
  - `Book`: label `title`, value `height`, group `bookGroup`.
  - `Author`, `Genre`, `SubGenre`, `Publisher`: label `name`.
  - Warna static per label (lihat §2.7).
- `relationships`: label tipe relasi, warna static, `SAME_AUTHOR_AS` dengan `dashes: true`.
- `visConfig`: node scaling 8–22 px, label 10–15 px, font Arial 14 dengan stroke putih; edge smooth dynamic roundness 0.35 + panah; physics Barnes–Hut (`gravitationalConstant -1300`, `centralGravity 0.6`, `springLength 90`, `springConstant 0.1`, `damping 0.35`, `avoidOverlap 0.55`), `randomSeed: 42`.
- `static/neovis.js`: NeoVis 2.0.2 lokal; patch ID relasi ada di sekitar pembuatan objek relationship (fallback `t.elementId` atau `String(t.start)+"-"+String(t.type)+"-"+String(t.end)` jika `C.id` null).

---

## 9. Struktur Proyek

```text
Praktikum_Baru_GraphRAG/
├── README.md                    # Dokumentasi lengkap (file ini)
├── PROJECT_SETUP.md             # Catatan setup awal / referensi lama
├── requirements-lock.txt        # Daftar dependensi (range versi)
├── .env.example                 # Template variabel environment (tanpa secret)
├── .gitignore                   # Mengecualikan .env, .venv, cache, dsb.
├── webApp.py                    # FastAPI: route /, /api/ask, /api/evaluation, mount /static
├── test_health.py               # Cek koneksi Neo4j + status semua index
├── data/
│   ├── books_new.csv            # Dataset mentah 211 baris
│   ├── books_subset26.csv       # Subset 26 buku + book_id + text_profile
│   └── test_questions.json      # 8 pertanyaan uji (Q1–Q8) + expected book_id
├── cypher/
│   ├── 01_schema.cypher         # Constraint unik + vector index
│   ├── 02_load.cypher           # Load CSV ke graph + SAME_AUTHOR_AS
│   └── 03_verify.cypher         # Verifikasi index, jumlah embed, relasi
├── src/
│   ├── config.py                # Membaca .env + konstanta index/dim/MAX_RELATED
│   ├── build_subset.py          # Subset 26 buku + text_profile + data_stats.json
│   ├── embedder.py              # Adapter E5 (query/passage, 384-d, normalized)
│   ├── ingest.py                # Load graph, embedding cache/resume, tunggu index ONLINE
│   ├── retrieval.py             # VectorRetriever & VectorCypherRetriever (EXPAND)
│   ├── generate.py              # Groq + system prompt + validasi sitasi
│   └── evaluate.py              # Evaluasi Hit@k/Recall@k + generasi
├── templates/
│   └── index.html               # UI chatbot 2 kolom + logika chat, bukti, graf, detail node
├── static/
│   └── neovis.js                # NeoVis 2.0.2 lokal + patch ID relasi
├── results/
│   ├── data_stats.json          # Statistik dataset subset
│   └── results.json             # Hasil evaluasi terbaru (Q1–Q8)
├── screenshot/                  # Screenshot hasil uji + log pengujian
├── .cache/                      # Cache embedding (dibuat ingest.py; di-ignore git)
└── .venv/                       # Virtual environment (di-ignore git)
```

File di root seperti `start`, `stop`, `query`, `webapp.out` dan folder `.playwright-mcp/` adalah artefak lokal/pengujian dan tidak diperlukan untuk menjalankan aplikasi.

---

## 10. Konfigurasi Environment (`.env`)

Salin `.env.example` menjadi `.env`, lalu isi kredensial lokal Anda:

| Variabel | Contoh / Default | Keterangan |
|---|---|---|
| `NEO4J_URI` | `neo4j://localhost:7687` | URI Neo4j **lokal** (jangan memakai cloud URI) |
| `NEO4J_USER` | `neo4j` | User Neo4j |
| `NEO4J_PASSWORD` | `your_neo4j_password` | Password Neo4j lokal Anda |
| `NEO4J_DATABASE` | `neo4j` | Nama database |
| `GROQ_API_KEY` | `your_groq_api_key` | API key Groq (gratis/berbayar sesuai akun) |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Model Groq yang dipakai; proyek ini berjalan dengan model tersebut |
| `EMBED_MODEL` | `intfloat/multilingual-e5-small` | Model embedding lokal 384 dimensi |

Konstanta di `src/config.py` (bukan environment):
- `INDEX_NAME = "book_embedding_idx"`
- `VECTOR_PROP = "embedding_book"`
- `DIM = 384`
- `MAX_RELATED = 10`

> **Keamanan:** `.env` sudah masuk `.gitignore`; `.env.example` hanya berisi placeholder; `src/config.py` tidak lagi menyimpan kredensial cloud; `webApp.py` menyuntikkan kredensial Neo4j ke template dari environment. Jangan pernah commit `.env` atau API key asli. Jika sebuah API key pernah terlanjur dibagikan/publik, segera rotate/regenerate key tersebut di dashboard Groq.

---

## 11. Cara Menjalankan Proyek

Prasyarat:
- Python 3.12 (proyek ini diuji di Python 3.12.0).
- Neo4j lokal berjalan di `neo4j://localhost:7687`, database `neo4j`.
- API key Groq yang valid.

Langkah di Windows PowerShell (dari root proyek):

```powershell
# 1. Virtual environment & dependensi
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt

# 2. Konfigurasi environment
Copy-Item .env.example .env
# Edit .env, isi NEO4J_PASSWORD dan GROQ_API_KEY (serta GROQ_MODEL bila perlu)

# 3. Bangun subset dataset (26 buku + text_profile + statistik)
.\.venv\Scripts\python.exe src\build_subset.py

# 4. Ingest graph + embedding + tunggu vector index ONLINE
#    Output: embedded: N baru dihitung: M
.\.venv\Scripts\python.exe src\ingest.py

# 5. Evaluasi (menghasilkan results/results.json + cetak Hit@k)
.\.venv\Scripts\python.exe src\evaluate.py

# 6. Jalankan web app (disarankan tanpa reloader; startup awal 30–40 detik)
.\.venv\Scripts\python.exe -u -m uvicorn webApp:app --host 127.0.0.1 --port 8000
```

Buka browser ke <http://127.0.0.1:8000>.

Alternatif: `python webApp.py` juga bisa, tetapi memakai `reload=True`. Untuk pengujian manual, mode tanpa reloader lebih stabil (menghindari proses ganda dan startup berulang).

Cek kesehatan backend (terminal terpisah):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe test_health.py
```

Output yang diharapkan: `Neo4j connectivity test: PASSED`, semua index `ONLINE`, `populationPercent 100.0` untuk `book_embedding_idx`.

### Memperbarui embedding
Jika `text_profile` atau CSV diubah:
1. Ubah sumber teks/CSV.
2. Jalankan ulang `python src\ingest.py`.
3. Cache hash di `.cache/embeddings.json` membuat hanya teks yang berubah yang dihitung ulang; vektor di Neo4j diperbarui dan index ditunggu kembali ONLINE.

---

## 12. Pengujian & Bukti Verifikasi

Screenshot dan log lengkap tersimpan di folder [`screenshot/`](screenshot).

### 12.1 Pengujian backend

| Uji | Hasil |
|---|---|
| `test_health.py` | **PASS** — koneksi Neo4j lokal OK; semua index ONLINE |
| Pemeriksaan graph | **PASS** — 59 node, 137 relasi; Wiley → B07, B09; Steinbeck → B17–B22 |
| `src/evaluate.py` | **PASS** — lihat tabel di bawah |

Log: [`screenshot/log_test_health.txt`](screenshot/log_test_health.txt), [`screenshot/log_graph_check.txt`](screenshot/log_graph_check.txt), [`screenshot/log_evaluate.txt`](screenshot/log_evaluate.txt).

### 12.2 Evaluasi retrieval & generasi (`results/results.json`)

Metrik: untuk setiap `k ∈ {1,3,5}` dan `mode ∈ {vector, graph}`, dihitung apakah minimal satu `book_id` hasil retrieval ada di `expected` (Hit@k). Q8 tidak punya expected (di luar data), sehingga tidak dihitung di Hit@k.

| ID | Pertanyaan (ringkas) | Expected | Hit@1 V/G | Hit@3 V/G | Hit@5 V/G | Status generasi | Sitasi |
|---|---|---|---|---|---|---|---|
| Q1 | Buku karya John Steinbeck? | B17–B22 | ✔ / ✔ | ✔ / ✔ | ✔ / ✔ | OK | B17, B19, B22 |
| Q2 | Buku Amartya Sen terbitan Springer? | B15 | ✔ / ✔ | ✔ / ✔ | ✔ / ✔ | OK | B15 |
| Q3 | Genre tech, subgenre signal_processing + penerbit? | B08, B09 | ✔ / ✔ | ✔ / ✔ | ✔ / ✔ | OK | B08, B09 |
| Q4 | Fiksi klasik terbitan Penguin? | B17, B18, B19, B22 | ✔ / ✔ | ✔ / ✔ | ✔ / ✔ | OK | B17, B18, B22 |
| Q5 | Selain Freakonomics, penulis sama + penerbit? | B04, B05 | ✔ / ✔ | ✔ / ✔ | ✔ / ✔ | OK | B05 |
| Q6 | Selain The Tao of Physics, penulis sama + penerbit? | B01, B02 | ✔ / ✔ | ✔ / ✔ | ✔ / ✔ | **REFUSED** | – |
| Q7 | Buku dari penerbit Wiley? | B07, B09 | ✘ / ✘ | ✔ / ✔ | ✔ / ✔ | OK | B07, B09 |
| Q8 | Isi ringkasan The Moon is Down & tahun terbit? | – | – | – | – | REFUSED (benar) | – |

Ringkasan Hit@k (7 pertanyaan berjawaban):
- **Hit@1**: vector 6/7, graph 6/7 (Q7 baru muncul di peringkat ≥ 2)
- **Hit@3**: vector 7/7, graph 7/7
- **Hit@5**: vector 7/7, graph 7/7

### 12.3 Pengujian UI end-to-end (Playwright, Chrome terhubung)

Semua pertanyaan Q1–Q8 dijalankan melalui UI (mode Vector + Graph, `top_k=3`), ditambah uji mode vector-only `top_k=5`, klik node, toggle, reset, dan panel evaluasi. Error console pada halaman aktif: **0**.

| Skenario | Status | Bukti |
|---|---|---|
| Load awal/overview | 59 node • 137 relasi, 8 chip saran | `screenshot/01_overview.png` |
| Klik Book B01 | Detail field + properti mentah tanpa embedding | `screenshot/02_node_detail_book.png` |
| Q1 Steinbeck | OK, sitasi B17/B19/B22, sub-graf 10 node/24 relasi | `screenshot/03_Q1_steinbeck.png` |
| Q2 Amartya Sen + Springer | OK, B15, 10/15 | `screenshot/04_Q2_amartya_sen.png` |
| Q3 tech signal_processing | OK, B08/B09, 12/12 | `screenshot/05_Q3_tech_signal_processing.png` |
| Q4 fiksi klasik Penguin | OK, B17/B18/B22, 10/24 | `screenshot/06_Q4_fiksi_penguin.png` |
| Q5 selain Freakonomics | OK, B05, 11/13 | `screenshot/07_Q5_freakonomics.png` |
| Q6 selain Tao of Physics | REFUSED (false refusal), 16/15, 3 baris bukti | `screenshot/08_Q6_tao_of_physics.png` |
| Q7 penerbit Wiley | OK, B07/B09, 15/14 | `screenshot/09_Q7_wiley.png` |
| Q8 The Moon is Down | REFUSED (benar), 16/23 | `screenshot/10_Q8_out_of_data.png` |
| Klik B19 setelah query | Detail B19 + Skor Cosine 0.9320 | `screenshot/11_node_detail_after_query.png` |
| Panel evaluasi | JSON `/api/evaluation` tampil | `screenshot/12_eval_summary.png` |
| Vector-Only `top_k=5` Q7 | OK, B07/B09, 20 node/23 relasi, 5 baris bukti | `screenshot/13_vector_baseline_topk5.png` |

Log rinci pengujian UI: [`screenshot/log_ui_tests.txt`](screenshot/log_ui_tests.txt).

### 12.4 Catatan temuan untuk laporan
1. **Q6 false refusal**: LLM Groq menolak padahal bukti tersedia. Dapat dijadikan bahan analisis kelemahan prompting/LLM.
2. **Q7 Hit@1 meleset**: B07/B09 tidak muncul di peringkat 1, tetapi masuk pada `top_k=3` dan `top_k=5`. Menunjukkan pentingnya `top_k` dan/atau reranking.
3. **Q8 benar ditolak**: sesuai desain, karena `text_profile` hanya memuat fakta CSV dan tidak memuat tahun terbit/isi ringkasan.
4. **Validasi sitasi** membuktikan ID yang dikutip ada di bukti, tetapi belum memverifikasi kebenaran relasi klaim terhadap isi bukti.

---

## 13. Troubleshooting

| Gejala | Penyebab umum | Solusi |
|---|---|---|
| Server lama sekali siap / pertanyaan pertama lambat | Import `torch`/`sentence-transformers` dan model embedding dimuat pertama kali | Tunggu 30–40 detik setelah start; gunakan `uvicorn` tanpa `--reload` |
| Ada beberapa proses Python / port 8000 ganda | `reload=True` di `python webApp.py` atau proses lama belum mati | Hentikan proses lama, jalankan `.\.venv\Scripts\python.exe -u -m uvicorn webApp:app --host 127.0.0.1 --port 8000` |
| `404 /static/neovis.js` | Mount `/static` belum ada di `webApp.py` (kode lama) atau browser cache | Pastikan `app.mount("/static", ...)`, template memakai `/static/neovis.js?v=6`; hard refresh |
| Semua relasi graf terlihat jadi satu / edge menumpuk | NeoVis 2.0.2 + `neo4j-driver` baru: `relationship.identity` null | Gunakan `static/neovis.js` hasil patch (ID fallback `elementId` / `start-type-end`) |
| Graf tidak muncul / tidak bisa konek Neo4j dari browser | Neo4j lokal mati, kredensial `.env` salah, atau template lama hardcode | Cek Neo4j lokal, isi `.env`, restart server; kredensial NeoVis di-render dari environment |
| `book_embedding_idx` belum ONLINE | Proses embedding/populasi index belum selesai | Tunggu loop `ingest.py` (30×2s), cek `cypher/03_verify.cypher` |
| `Pydantic`/import error | Dependensi belum terpasang di venv / salah interpreter | Aktifkan `.venv`, `pip install -r requirements-lock.txt`, jalankan `.\.venv\Scripts\python.exe` |
| Groq error/rate limit | API key tidak valid/limit akun | Periksa `GROQ_API_KEY`; ganti `GROQ_MODEL` ke model Groq lain yang tersedia |
| Q6 selalu ditolak | Keterbatasan model/prompt | Dapat diterima sebagai temuan; lihat ide pengembangan di §14 |
| HF Hub warning saat load model | Tidak ada token Hugging Face (opsional) | Warning tidak fatal; model lama tetap bisa diunduh/di-cache |

---

## 14. Keterbatasan & Ide Pengembangan (untuk Laporan)

### Keterbatasan saat ini
- Dataset hanya **26 buku** hasil subset; relasi dibentuk dari kolom CSV (`author`, `genre`, `subgenre`, `publisher`), bukan hasil ekstraksi semantik dari teks bebas.
- Relasi `SAME_AUTHOR_AS` hanya untuk penulis yang punya ≥2 buku di subset (23 pasangan); buku penulis tunggal tidak punya relasi ini.
- Retrieval hanya similarity search cosine + ekspansi 1-hop; belum ada reranker, hybrid BM25+vector, filter metadata, atau graph traversal multi-hop.
- Prompt LLM hanya menerima `item.content`; mode `vector` tidak memuat metadata lengkap sehingga tabel bukti menampilkan sebagian field `-`.
- Validasi sitasi hanya berbasis regex ID dan keberadaan ID di bukti; belum melakukan verifikasi klaim/fakta per kalimat.
- Evaluasi berukuran kecil (8 pertanyaan, 7 berjawaban) dan belum ada metrik kualitas jawaban (faithfulness/answer correctness) otomatis.
- State chat hanya di memori browser; tidak ada penyimpanan riwayat, autentikasi, atau multi-user.
- NeoVis terhubung langsung ke Neo4j dari browser; untuk produksi sebaiknya kredensial DB tidak diekspos ke client (buat endpoint graf di backend atau layer aman).
- Tampilan dioptimalkan untuk desktop; layout satu kolom pada layar kecil sudah ada tetapi belum diuji mendalam.

### Ide pengembangan
- **Retrieval**: hybrid search (vector + full-text/BM25), reranker (cross-encoder), filter metadata (genre/publisher/tahun), graph traversal 2-hop dengan scoring, atau query graph khusus (mis. rekomendasi buku sepenulis/segenre).
- **LLM**: few-shot prompt untuk mencegah false refusal (Q6), retry dengan instruksi berbeda, streaming jawaban, atau model Groq lain untuk membandingkan.
- **Validasi**: verifikasi setiap klaim kalimat terhadap bukti (NLI/LLM judge), tampilkan sumber per kalimat, atau highlight kutipan bukti.
- **Evaluasi**: perluas `test_questions.json`, tambah metrik answer correctness & faithfulness, evaluasi otomatis UI/regresi, simpan riwayat metrik per model.
- **Visualisasi**: export graf (PNG/SVG), highlight jalur relasi yang mendukung jawaban, klik edge untuk detail relasi, filter label node, atau tampilkan label relasi saat hover.
- **Engineering**: Docker Compose untuk Neo4j + app, `.env` terkelola, unit test API dengan FastAPI TestClient, CI GitHub Actions, linting/formatting, serta proxy endpoint graf agar kredensial DB tidak bocor ke browser.

---

## 15. Checklist Singkat Sebelum Push ke GitHub

- [ ] `.env` tidak ikut ter-commit (sudah di `.gitignore`).
- [ ] `.env.example` hanya placeholder; `src/config.py` tanpa kredensial asli.
- [ ] Kredensial NeoVis di `templates/index.html` dirender dari environment via `webApp.py`, bukan hardcode.
- [ ] Model embedding (`intfloat/multilingual-e5-small`) diunduh saat pertama kali `ingest.py`/app jalan; tidak perlu commit cache model.
- [ ] `.cache/embeddings.json` tidak perlu di-commit karena `.cache/` di-ignore dan dapat dibuat ulang oleh `ingest.py`.
- [ ] Screenshot di folder `screenshot/` dan `results/results.json` boleh di-commit sebagai bukti laporan.
- [ ] Jika API key Groq pernah terlanjur tersimpan di file lama, regenerate key di dashboard Groq sebelum repo dipublikasikan.
