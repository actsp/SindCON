from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .balances import latest_saldos_fundos


FUNDO_NAO_ENCONTRADO = "Fundo nao encontrado"
SALDO_NAO_ENCONTRADO = "Saldo nao encontrado"
IGNORED_WORDS = {"smart", "comprar", "compra", "novo", "nova", "de", "da", "do", "das", "dos", "para", "com", "a", "o", "os", "as", "e"}


def limpar_texto(value):
    text = str(value or "").lower()
    text = re.sub(r"\d+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    words = [word for word in text.split() if word not in IGNORED_WORDS]
    return " ".join(dict.fromkeys(words))


def normalizar_texto(value):
    normalized = unicodedata.normalize("NFD", str(value or "").strip().lower())
    without_accents = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", without_accents).strip()


def textos_correspondem(item_pesquisado, item_cadastrado):
    searched_words = set((item_pesquisado or "").split())
    registered_words = set((item_cadastrado or "").split())
    if not searched_words or not registered_words:
        return False
    return item_pesquisado == item_cadastrado or searched_words.issubset(registered_words) or registered_words.issubset(searched_words) or any(word in registered_words for word in searched_words)


def carregar_fundos_condominiais_itens(path=None):
    json_path = Path(path) if path else Path.cwd() / "fundos_condominiais_itens.json"
    if not json_path.exists():
        return {}
    with json_path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    funds = {}
    for record in data.get("fundos", []):
        fund = str(record.get("fundo", "")).strip()
        items = record.get("itens", [])
        if fund and isinstance(items, list):
            funds[fund] = [str(item).strip() for item in items if str(item).strip()]
    return funds


def parse_valor_brasileiro(value):
    raw = str(value or "").strip()
    if not raw or raw == SALDO_NAO_ENCONTRADO:
        return None
    raw = raw.replace("R$", "").replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        return None


def formatar_valor_brasileiro(value):
    if value is None:
        return SALDO_NAO_ENCONTRADO
    amount = Decimal(value).quantize(Decimal("0.01"))
    integer_part, decimal_part = f"{abs(amount):.2f}".split(".")
    groups = []
    while integer_part:
        groups.insert(0, integer_part[-3:])
        integer_part = integer_part[:-3]
    formatted = f"{'.'.join(groups)},{decimal_part}"
    return f"-{formatted}" if amount < 0 else formatted


def encontrar_fundo_do_item(item_title, fundos_itens=None, saldos_fundos=None):
    item_limpo = normalizar_texto(limpar_texto(item_title))
    funds = fundos_itens if fundos_itens is not None else carregar_fundos_condominiais_itens()
    balances = saldos_fundos if saldos_fundos is not None else latest_saldos_fundos()
    for fund, items in funds.items():
        matching = [item for item in items if textos_correspondem(item_limpo, normalizar_texto(limpar_texto(item)))]
        if matching:
            return {"fundo_de_benfeitorias": fund, "Saldo_Fundo": balances.get(fund, SALDO_NAO_ENCONTRADO), "Saldo_Fundo_Pos_Compra": "", "itens_correspondentes": matching}
    return {"fundo_de_benfeitorias": FUNDO_NAO_ENCONTRADO, "Saldo_Fundo": SALDO_NAO_ENCONTRADO, "Saldo_Fundo_Pos_Compra": SALDO_NAO_ENCONTRADO, "itens_correspondentes": []}


def classificar_compras_por_fundo(items):
    funds = carregar_fundos_condominiais_itens()
    balances = latest_saldos_fundos()
    results = {}
    running = {fund: parse_valor_brasileiro(balance) for fund, balance in balances.items()}
    for item in sorted(items, key=lambda row: normalizar_texto(row.description or row.title or "")):
        suggested = encontrar_fundo_do_item(item.title, funds, balances)
        selected_fund = str(item.selected_fund or "").strip()
        if selected_fund:
            suggested["fundo_de_benfeitorias"] = selected_fund
            suggested["Saldo_Fundo"] = balances.get(selected_fund, SALDO_NAO_ENCONTRADO)
            suggested["selecionado_manualmente"] = True
        fund = suggested.get("fundo_de_benfeitorias")
        current = running.get(fund)
        if current is None or fund == FUNDO_NAO_ENCONTRADO:
            suggested["Saldo_Fundo_Pos_Compra_Status"] = "indisponivel"
        else:
            value = Decimal(item.estimated_value or 0)
            suggested["Saldo_Fundo"] = formatar_valor_brasileiro(current)
            if item.status == "comprado":
                suggested["Saldo_Fundo_Pos_Compra"] = formatar_valor_brasileiro(current)
                suggested["Saldo_Fundo_Pos_Compra_Status"] = "compra_aplicada"
            else:
                after = current - value
                suggested["Saldo_Fundo_Pos_Compra"] = formatar_valor_brasileiro(after)
                suggested["Saldo_Fundo_Pos_Compra_Status"] = "sem_saldo" if after <= 0 else "com_saldo"
                running[fund] = after
        results[item.id] = suggested
    return results
