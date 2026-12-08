"""Migração aditiva opcional: adiciona colunas categoria e imagem_url em servicos."""

import argparse
import asyncio
import sys
from sqlalchemy import text
from app.database import engine


async def verificar_colunas() -> tuple[str, set[str]]:
    async with engine.connect() as conn:
        dialect = conn.dialect.name
        if dialect == "postgresql":
            res = await conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND table_name = 'servicos';"
                )
            )
            cols = {row[0] for row in res.fetchall()}
        else:
            res = await conn.execute(text("PRAGMA table_info(servicos);"))
            cols = {row[1] for row in res.fetchall()}
        return dialect, cols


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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Migração aditiva opcional para servicos.categoria e servicos.imagem_url."
    )
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument(
        "--verificar",
        action="store_true",
        help="Apenas verifica se as colunas já existem (somente leitura).",
    )
    grupo.add_argument(
        "--executar",
        action="store_true",
        help="Aplica a migração aditiva de forma explícita no banco configurado.",
    )
    args = parser.parse_args(argv)

    if args.verificar:
        dialect, cols = asyncio.run(verificar_colunas())
        faltando = sorted({"categoria", "imagem_url"} - cols)
        print(f"dialeto={dialect} colunas_faltando={faltando}")
        return 0

    asyncio.run(migrar())
    print("Migração aditiva servicos.categoria/imagem_url aplicada com sucesso.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
