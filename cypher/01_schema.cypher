CREATE CONSTRAINT book_id   IF NOT EXISTS FOR (b:Book)      REQUIRE b.book_id IS UNIQUE;
CREATE CONSTRAINT author_nm IF NOT EXISTS FOR (a:Author)    REQUIRE a.name IS UNIQUE;
CREATE CONSTRAINT genre_nm  IF NOT EXISTS FOR (g:Genre)     REQUIRE g.name IS UNIQUE;
CREATE CONSTRAINT sub_nm    IF NOT EXISTS FOR (s:SubGenre)  REQUIRE s.name IS UNIQUE;
CREATE CONSTRAINT pub_nm    IF NOT EXISTS FOR (p:Publisher) REQUIRE p.name IS UNIQUE;
// Index vektor BARU untuk dataset buku (bukan index Pokemon)
CREATE VECTOR INDEX book_embedding_idx IF NOT EXISTS
FOR (b:Book) ON (b.embedding_book)
OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}};
