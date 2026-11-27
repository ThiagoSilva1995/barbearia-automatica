"""
Script de migração para adicionar a coluna 'lembrete_24h_enviado' na tabela 'agendamentos'.
Executar este script uma única vez após atualizar o código.
"""
import asyncio
from sqlalchemy import text
from app.database import engine

async def migrar():
    print("🔄 Iniciando migração: adicionando coluna 'lembrete_24h_enviado'...")
    try:
        async with engine.begin() as conn:
            # Verifica se a coluna já existe (PostgreSQL)
            check_column = text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'agendamentos' AND column_name = 'lembrete_24h_enviado'
            """)
            result = await conn.execute(check_column)
            coluna_existe = result.fetchone()

            if coluna_existe:
                print("✅ A coluna 'lembrete_24h_enviado' já existe no banco de dados. Nada a fazer.")
            else:
                # Adiciona a coluna
                await conn.execute(text("ALTER TABLE agendamentos ADD COLUMN lembrete_24h_enviado BOOLEAN DEFAULT FALSE"))
                print("✅ Coluna 'lembrete_24h_enviado' adicionada com sucesso!")
                
    except Exception as e:
        print(f"❌ Erro durante a migração: {e}")
    finally:
        await engine.dispose()
        print("🏁 Migração concluída.")

if __name__ == "__main__":
    asyncio.run(migrar())