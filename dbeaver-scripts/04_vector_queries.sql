-- Embedding sanity checks for JSONB vectors (Windows PostgreSQL without pgvector).

SELECT id, title, LEFT(content, 120) AS preview,
       CASE WHEN embedding IS NULL THEN 'missing' ELSE 'ok' END AS embedding_status,
       jsonb_array_length(embedding) AS dimensions
FROM knowledge_documents
ORDER BY id;

SELECT COUNT(*) AS documents,
       COUNT(embedding) AS with_embeddings
FROM knowledge_documents;
