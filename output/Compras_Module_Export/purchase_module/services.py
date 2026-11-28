from __future__ import annotations

from decimal import Decimal

from .balances import apply_purchase_movement, latest_saldos_fundos, parse_valor_brasileiro, revert_purchase_movement
from .fund_classifier import classificar_compras_por_fundo


STATUS_LABELS = {
    "aberta": "Aberta",
    "solicitado": "Solicitado",
    "em_cotacao": "Em cotacao",
    "aprovado": "Aprovado",
    "em_andamento": "Em andamento",
    "comprado": "Comprado",
    "concluida": "Concluida",
}
KANBAN_COLUMNS = [
    ("aberta", "Aberta"),
    ("solicitado", "Solicitado"),
    ("em_cotacao", "Em cotacao"),
    ("aprovado", "Aprovado"),
    ("em_andamento", "Em andamento"),
    ("comprado", "Comprado"),
    ("concluida", "Concluida"),
]


def purchase_status_label(status):
    return STATUS_LABELS.get(status, status)


def get_purchase_fund_for_balance(item):
    if item.selected_fund:
        return item.selected_fund
    classification = classificar_compras_por_fundo([item]).get(item.id, {})
    fund = str(classification.get("fundo_de_benfeitorias") or "").strip()
    return None if not fund or fund == "Fundo nao encontrado" else fund


def validate_purchase_fund_balance(item, fund):
    if not fund or not item.estimated_value:
        return {"ok": True}
    current_balance = parse_valor_brasileiro(latest_saldos_fundos().get(fund))
    if current_balance is None:
        return {"ok": True}
    post_purchase_balance = current_balance - Decimal(item.estimated_value or 0)
    if post_purchase_balance <= 0:
        return {"ok": False, "error": "ATENCAO! Nao e possivel efetivar a compra deste item pois o saldo resultante sera negativo."}
    return {"ok": True}


def mark_purchase_bought(item, checked):
    balance_result = {"applied": False}
    if checked:
        if item.status != "comprado":
            fund = get_purchase_fund_for_balance(item)
            validation = validate_purchase_fund_balance(item, fund)
            if not validation["ok"]:
                item.status = "em_cotacao"
                item.previous_status = None
                return {"ok": False, "error": validation["error"], "balance": balance_result}
            item.previous_status = item.status or "solicitado"
            item.status = "comprado"
            if fund and item.estimated_value:
                balance_result = apply_purchase_movement(item.id, fund, item.estimated_value)
    else:
        if item.status == "comprado":
            item.status = item.previous_status or "solicitado"
            item.previous_status = None
            balance_result = revert_purchase_movement(item.id)
    return {"ok": True, "balance": balance_result}


def revert_before_delete(item):
    return revert_purchase_movement(item.id)


def kanban_payload(items):
    grouped = {column_id: [] for column_id, _label in KANBAN_COLUMNS}
    for item in items:
        grouped.setdefault(item.status, []).append(item)
    return [{"id": column_id, "label": label, "items": sorted(grouped.get(column_id, []), key=lambda row: (row.kanban_position or 0, row.created_at))} for column_id, label in KANBAN_COLUMNS]
