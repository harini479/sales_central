-- Migration 005: Switch rag_chunks.embedding to VECTOR(1024) for local BAAI/bge-m3 embeddings
-- Clears any legacy 1536-dim placeholder vectors before altering column dimension

UPDATE rag_chunks SET embedding = NULL;

ALTER TABLE rag_chunks
ALTER COLUMN embedding TYPE VECTOR(1024);

