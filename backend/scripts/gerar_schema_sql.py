"""Gera o script DDL do banco (modelo relacional) a partir dos modelos SQLAlchemy.

Uso: python -m scripts.gerar_schema_sql
Saída: docs/banco/schema_sqlite.sql e docs/banco/schema_postgresql.sql
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.dialects import postgresql, sqlite  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

from app import models  # noqa: E402,F401
from app.db import Base  # noqa: E402

DESTINO = Path(__file__).resolve().parents[2] / "docs" / "banco"


def gerar(dialeto, nome: str) -> None:
    linhas = [f"-- Fevira - modelo relacional ({nome})", "-- Gerado automaticamente a partir de backend/app/models.py", ""]
    for tabela in Base.metadata.sorted_tables:
        linhas.append(str(CreateTable(tabela).compile(dialect=dialeto)).strip() + ";\n")
        for indice in sorted(tabela.indexes, key=lambda i: i.name or ""):
            linhas.append(str(CreateIndex(indice).compile(dialect=dialeto)).strip() + ";")
        linhas.append("")
    DESTINO.mkdir(parents=True, exist_ok=True)
    (DESTINO / f"schema_{nome}.sql").write_text("\n".join(linhas), encoding="utf-8")
    print(f"Gerado {DESTINO / f'schema_{nome}.sql'}")


if __name__ == "__main__":
    gerar(sqlite.dialect(), "sqlite")
    gerar(postgresql.dialect(), "postgresql")
