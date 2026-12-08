"""Migração aditiva opcional: adiciona colunas categoria e imagem_url em servicos."""

import asyncio
from sqlalchemy import text
from app.database import engine


async def migrar():
    async with engine.begin() as conn:
        dialect = conn.dialect.name
        if dialect == "postgresql":
            await conn.execute(text("ALTER TABLE servicos ADD COLUMN IF NOT EXISTS categoria VARCHAR(50);"))
            await conn.execute(text("ALTER TABLE servicos ADD COLUMN IF NOT EXISTS imagem_url VARCHAR(500);"))
        else:
            res = await conn.execute(text("PRAGMA table_info(servicos);"))
            cols = {row[1] for row in res.fetchall()}
            if "categoria" not in cols:
                await conn.execute(text("ALTER TABLE servicos ADD COLUMN categoria VARCHAR(50);"))
            if "imagem_url" not in cols:
                await conn.execute(text("ALTER TABLE servicos ADD COLUMN imagem_url VARCHAR(500);"))


if __name__ == "__main__":
    asyncio.run(migrar())
