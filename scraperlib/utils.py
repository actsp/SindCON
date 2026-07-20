from pathlib import Path
import json
import re

import pandas as pd


def load_profile(path):
    path = Path(path)
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_profile(path, profile):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(profile, file, ensure_ascii=False, indent=2)


def format_brl(value):
    if value is None:
        return "Não disponível"
    formatted = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def export_excel(result, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    safe_name = re.sub(r"[^a-zA-Z0-9]+", "_", result.term).strip("_") or "pesquisa"
    path = output_dir / f"resultado_{safe_name}.xlsx"

    def rows(products):
        return [
            {
                "DESCRIÇÃO": p.description,
                "VALOR": p.price_text,
                "VALOR_NUMÉRICO": p.price,
                "LOJA": p.store,
                "LINK": p.link,
                "MOTIVO": p.reason,
            }
            for p in products
        ]

    stats = [
        {"INDICADOR": "Termo", "RESULTADO": result.term},
        {"INDICADOR": "Compatíveis", "RESULTADO": len(result.accepted)},
        {"INDICADOR": "Rejeitados", "RESULTADO": len(result.rejected)},
        {"INDICADOR": "Média", "RESULTADO": format_brl(result.average_price)},
        {"INDICADOR": "Mínimo", "RESULTADO": format_brl(result.minimum_price)},
        {"INDICADOR": "Máximo", "RESULTADO": format_brl(result.maximum_price)},
    ]

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame(rows(result.accepted)).to_excel(
            writer, sheet_name="Compatíveis", index=False
        )
        pd.DataFrame(rows(result.rejected)).to_excel(
            writer, sheet_name="Rejeitados", index=False
        )
        pd.DataFrame(stats).to_excel(
            writer, sheet_name="Estatísticas", index=False
        )

    return path
