SHOW INDEXES YIELD name, type, state, populationPercent WHERE name = 'book_embedding_idx';
MATCH (b:Book) RETURN count(b) AS books, count(b.embedding_book) AS embedded;
MATCH ()-[r]->() RETURN type(r) AS rel, count(*) AS n ORDER BY rel;
