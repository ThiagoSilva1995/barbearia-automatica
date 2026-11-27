"""Verifica o inicializador local em processo independente, sem servidor."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LocalEnvironmentTests(unittest.TestCase):
    def run_local(self, **overrides):
        environment = os.environ.copy()
        environment.update({
            "PYTHONIOENCODING": "utf-8",
            "FLY_APP_NAME": "",
            "FLY_MACHINE_ID": "",
            # Valores fictícios que jamais devem ser usados pelo inicializador.
            "DATABASE_URL": "postgresql+asyncpg://bloqueado.invalid/banco",
            "EVOLUTION_API_URL": "https://bloqueado.invalid",
            "EVOLUTION_API_KEY": "valor-ficticio-que-deve-ser-substituido",
            "ADMIN_PASSWORD": "senha-herdada-ficticia",
        })
        environment.update(overrides)
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "local_dev.py"), "--check"],
            cwd=ROOT, env=environment, capture_output=True,
            encoding="utf-8", timeout=90,
        )

    def test_local_environment_ignores_inherited_connections(self):
        result = self.run_local()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("CHECK OK", result.stdout)
        self.assertIn("robôs desativados", result.stdout)

    def test_local_launcher_refuses_fly_environment(self):
        result = self.run_local(FLY_APP_NAME="app-ficticia")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Inicialização local recusada", result.stderr)


if __name__ == "__main__":
    unittest.main()
