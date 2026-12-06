"""Restaura backup READ ONLY de 22 tabelas em PostgreSQL 15.18 descartável e valida migração Avisos V2."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_postgresql_validation as infra
from test_promotions_8003_avisos_v2_preparation import AvisosV2PreparationCases
from preparar_promocoes_8003 import integrity_sql

OriginalCase = infra.PostgreSQLValidationTests
BACKUP = None


def own_container():
    for identifier in infra.docker('ps', '--filter', 'label=agenda.validation', '--format', '{{.ID}}').split():
        if not re.fullmatch(r'[a-f0-9]{12,64}', identifier):
            continue
        ports = json.loads(infra.docker('inspect', identifier, '--format', '{{json .NetworkSettings.Ports}}'))
        if any(
            p['HostIp'] == '127.0.0.1' and int(p['HostPort']) == infra.STATE['port']
            for p in (ports.get('5432/tcp') or [])
        ):
            return identifier
    raise RuntimeError('Contêiner exclusivo desta validação não encontrado; restauração recusada.')


class AvisosV2PreparationPostgreSQLTests(AvisosV2PreparationCases, unittest.IsolatedAsyncioTestCase):
    remove_schema = OriginalCase.remove_schema

    async def asyncSetUp(self):
        await OriginalCase.asyncSetUp(self)

    async def test_restore_backup_22_tabelas_e_migracao_aditiva_avisos_v2(self):
        from sqlalchemy import text, inspect
        from app.models.ofertas_whatsapp import BaseOfertas
        from migrar_avisos_8003 import aplicar_avisos, validar_instalacao_avisos

        archive = Path(BACKUP)
        manifest_path = archive.parent / 'manifesto.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), manifest['archive_sha256'])
        self.assertEqual(len(manifest['tables']), 22)

        target = own_container()
        with archive.open('rb') as data:
            result = subprocess.run(
                infra.DOCKER + [
                    'exec', '-i', target, 'pg_restore',
                    '--exit-on-error', '--no-owner', '--no-acl',
                    '-U', 'agenda_teste', '-d', 'agenda_teste',
                ],
                stdin=data,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=90,
            )
        self.assertEqual(result.returncode, 0, 'Restauração descartável falhou; nenhum conteúdo de registro será exibido.')

        engine = infra.engine()
        self.addAsyncCleanup(engine.dispose)

        async def digest():
            async with engine.connect() as conn:
                await conn.execute(text("SET TIME ZONE 'UTC'"))
                return (await conn.execute(text(integrity_sql(manifest['tables'])))).scalar_one()

        before = await digest()
        self.assertEqual(before, manifest['source_integrity'])

        async with engine.begin() as conn:
            await aplicar_avisos(conn, autorizado=True)

        # Hashes e contagens de todas as 22 tabelas restauradas permanecem idênticos após a migração aditiva!
        self.assertEqual(await digest(), before)

        esperadas_aditivas = len(BaseOfertas.metadata.sorted_tables)
        async with engine.connect() as conn:
            await validar_instalacao_avisos(conn)
            total = len(await conn.run_sync(lambda sync: inspect(sync).get_table_names()))
        self.assertEqual(total, len(manifest['tables']) + esperadas_aditivas)

        manifest['restore_verified'] = True
        manifest['validation'] = {
            'postgresql': '15',
            'base_tables_verified': len(before),
            'added_tables': esperadas_aditivas,
            'total_tables_after_migration': total,
            'original_rows_and_values_preserved': True,
            'source_written': False,
        }
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        print(
            f'BACKUP/RESTAURAÇÃO AVISOS V2 OK: {len(before)} tabelas comparadas pelo mesmo snapshot; '
            f'migração adicionou {esperadas_aditivas} tabelas (total {total}) e preservou contagens e SHA256.',
            flush=True,
        )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Validação Avisos V2 sobre backup 8003 em PostgreSQL temporário.')
    parser.add_argument('--backup', required=True)
    parsed, remaining = parser.parse_known_args()
    BACKUP = parsed.backup
    sys.argv = [sys.argv[0], *remaining]
    infra.PostgreSQLValidationTests = AvisosV2PreparationPostgreSQLTests
    raise SystemExit(infra.main())
