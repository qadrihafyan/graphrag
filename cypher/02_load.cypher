// Dipanggil dari src/ingest.py dengan $rows = list of map (semua berparameter)
UNWIND $rows AS r
MERGE (b:Book {book_id: r.book_id})
  SET b.title = r.title, b.height = r.height, b.text_profile = r.text_profile
MERGE (a:Author {name: r.author})       MERGE (b)-[:WRITTEN_BY]->(a)
MERGE (g:Genre {name: r.genre})         MERGE (b)-[:IN_GENRE]->(g)
MERGE (s:SubGenre {name: r.subgenre})   MERGE (b)-[:IN_SUBGENRE]->(s)
MERGE (s)-[:PART_OF]->(g)
MERGE (p:Publisher {name: r.publisher}) MERGE (b)-[:PUBLISHED_BY]->(p);

// Relasi bermakna domain: buku sepenulis (satu arah, tanpa duplikasi)
MATCH (a:Author)<-[:WRITTEN_BY]-(b1:Book), (a)<-[:WRITTEN_BY]-(b2:Book)
WHERE b1.book_id < b2.book_id
MERGE (b1)-[:SAME_AUTHOR_AS]->(b2);
