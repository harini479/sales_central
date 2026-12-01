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

async def apply_006_007_and_embed():
    with open(r"c:\Users\harin\Downloads\sales_engine\backend\scripts\006_field_rep_schema.sql", "r", encoding="utf-8") as f:
        sql_006 = f.read()
    with open(r"c:\Users\harin\Downloads\sales_engine\backend\scripts\007_seed_field_rep.sql", "r", encoding="utf-8") as f:
        sql_007 = f.read()
    with open(r"c:\Users\harin\Downloads\sales_engine\backend\scripts\008_rep_private_coaching.sql", "r", encoding="utf-8") as f:
        sql_008 = f.read()

    conn = await asyncpg.connect(user=user, password=password, host=host, port=int(port), database=dbname, ssl="require")
    try:
        await conn.execute(sql_006)
        print("[MIGRATION] 006_field_rep_schema.sql applied successfully.")
        await conn.execute(sql_007)
        print("[SEED] 007_seed_field_rep.sql applied successfully.")
        await conn.execute(sql_008)
        print("[MIGRATION] 008_rep_private_coaching.sql applied successfully.")

        rows = await conn.fetch(
            "SELECT playbook_id, objection_category, trigger_keywords, pitch_flaw_diagnosis FROM product_displacement_playbooks;"
        )
        for row in rows:
            keywords = " ".join(row["trigger_keywords"] or [])
            text_to_embed = f"{row['objection_category']} {keywords} {row['pitch_flaw_diagnosis']}"
            vec = get_local_embedding(text_to_embed)
            assert len(vec) == 1024
            vec_literal = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
            await conn.execute(
                "UPDATE product_displacement_playbooks SET embedding = CAST($1 AS vector) WHERE playbook_id = $2;",
                vec_literal, row["playbook_id"]
            )
            print(f"[EMBED] Embedded playbook {row['playbook_id']} ({row['objection_category']}) with BAAI/bge-m3 1024-dim vector.")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(apply_006_007_and_embed())
