import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncpg
from app.infrastructure.local_embedder import get_local_embedding

env = {}
with open(r"c:\Users\harin\Downloads\sales_engine\.env") as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()

_, rest = env["DATABASE_URL"].split("://", 1)
userinfo, hostpart = rest.rsplit("@", 1)
user, password = userinfo.split(":", 1)
hostport, dbname = hostpart.split("/", 1)
host, port = hostport.split(":", 1)

async def apply_005_and_reembed():
    with open(r"c:\Users\harin\Downloads\sales_engine\backend\scripts\005_bge_m3_vector_1024.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = await asyncpg.connect(user=user, password=password, host=host, port=int(port), database=dbname, ssl="require")
    try:
        await conn.execute(sql_script)
        print("[MIGRATION] 005_bge_m3_vector_1024.sql applied successfully.")

        rows = await conn.fetch("SELECT chunk_id, chunk_text FROM rag_chunks;")
        for row in rows:
            vec = get_local_embedding(row["chunk_text"])
            assert len(vec) == 1024, f"Expected 1024 dims, got {len(vec)}"
            vec_literal = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
            await conn.execute(
                "UPDATE rag_chunks SET embedding = CAST($1 AS vector) WHERE chunk_id = $2;",
                vec_literal, row["chunk_id"]
            )
            print(f"[RE-EMBED] Updated chunk {row['chunk_id']} with 1024-dim BAAI/bge-m3 vector.")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(apply_005_and_reembed())

