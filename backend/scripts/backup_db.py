"""Backup do banco SQLite (RNF07 - confiabilidade).

Uso: python -m scripts.backup_db [--manter 14]
Gera uma cópia consistente (API de backup do SQLite, segura com o servidor em execução) em backend/backups/
e mantém apenas os N backups mais recentes. Agende no Agendador de Tarefas (Windows) ou cron (Linux/macOS).
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import BASE_DIR, settings  # noqa: E402
from app.core.utils import agora  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup do banco de dados do Fevira")
    parser.add_argument("--manter", type=int, default=14, help="Quantidade de backups a manter")
    args = parser.parse_args()
    if not settings.database_url.startswith("sqlite:///"):
        print("Para PostgreSQL use: pg_dump -Fc fevira > backup.dump")
        return
    origem = Path(settings.database_url.replace("sqlite:///", "", 1))
    if not origem.exists():
        print(f"Banco não encontrado em {origem}")
        return
    pasta = BASE_DIR / "backups"
    pasta.mkdir(exist_ok=True)
    destino = pasta / f"fevira-{agora():%Y%m%d-%H%M%S}.db"
    with sqlite3.connect(origem) as src, sqlite3.connect(destino) as dst:
        src.backup(dst)
    backups = sorted(pasta.glob("fevira-*.db"))
    for antigo in backups[:-args.manter]:
        antigo.unlink()
    print(f"Backup criado: {destino.name} ({destino.stat().st_size / 1024:.0f} KB). Mantidos: "
          f"{min(len(backups), args.manter)}")


if __name__ == "__main__":
    main()
