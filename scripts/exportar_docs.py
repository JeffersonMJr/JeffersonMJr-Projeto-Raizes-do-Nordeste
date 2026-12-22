"""Gera docs/openapi.json e a fonte do DER a partir do código. Uso: python -m scripts.exportar_docs"""

import json
from pathlib import Path

from sqlalchemy import UniqueConstraint

from app.infrastructure.banco import Base
from app.main import app

DOCS = Path(__file__).resolve().parent.parent / "docs"


def gerar_der() -> str:
    linhas = [
        "@startuml",
        "!pragma layout smetana",
        "skinparam shadowing false",
        "skinparam defaultFontName Liberation Sans",
        "skinparam class {",
        "  BackgroundColor #FFF8EF",
        "  BorderColor #8A4B14",
        "}",
        "hide circle",
        "hide empty members",
    ]
    tabelas = Base.metadata.sorted_tables
    for tabela in tabelas:
        unicas = {
            coluna.name
            for r in tabela.constraints
            if isinstance(r, UniqueConstraint)
            for coluna in r.columns
        }
        linhas.append(f"entity {tabela.name} {{")
        for grupo in (True, False):
            for coluna in tabela.columns:
                if coluna.primary_key != grupo:
                    continue
                marcas = [
                    marca
                    for marca, vale in (
                        ("PK", coluna.primary_key),
                        ("FK", coluna.foreign_keys),
                        ("UK", coluna.name in unicas),
                    )
                    if vale
                ]
                tipo = type(coluna.type).__name__.replace("DataUTC", "datetime").lower()
                sufixo = f" <<{', '.join(marcas)}>>" if marcas else ""
                linhas.append(f"  {coluna.name}: {tipo}{'?' if coluna.nullable else ''}{sufixo}")
            if grupo:
                linhas.append("  --")
        linhas.append("}")
    for tabela in tabelas:
        for fk in sorted(tabela.foreign_keys, key=lambda f: f.parent.name):
            origem = "|o" if fk.parent.nullable else "||"
            destino = "o|" if len(tabela.primary_key) == 1 and fk.parent.primary_key else "o{"
            linhas.append(f"{fk.column.table.name} {origem}--{destino} {tabela.name}")
    return "\n".join([*linhas, "@enduml", ""])


if __name__ == "__main__":
    (DOCS / "diagramas" / "der.puml").write_text(gerar_der(), encoding="utf-8")
    contrato = json.dumps(app.openapi(), ensure_ascii=False, indent=2)
    (DOCS / "openapi.json").write_text(contrato + "\n", encoding="utf-8")
    print("docs/openapi.json e docs/diagramas/der.puml atualizados.")
