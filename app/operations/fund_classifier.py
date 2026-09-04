import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..leitor_ocr.contas_fundos_db import latest_saldos_fundos

BASE_DIR = Path(__file__).resolve().parents[2]
JSON_FUNDOS_ITENS_CANDIDATES = (
    BASE_DIR / "fundos_condominiais_itens.json",
    BASE_DIR / "fundos_condominais_itens.json",
)
JSON_FUNDOS_ITENS = JSON_FUNDOS_ITENS_CANDIDATES[0]

PALAVRAS_IGNORADAS = {
    "smart",
    "comprar",
    "compra",
    "novo",
    "nova",
    "de",
    "da",
    "do",
    "das",
    "dos",
    "para",
    "com",
    "a",
    "o",
    "os",
    "as",
    "e",
}

FUNDO_NAO_ENCONTRADO = "Fundo nao encontrado"
SALDO_NAO_ENCONTRADO = "Saldo nao encontrado"


def limpar_texto(value):
    text = str(value or "").lower()
    text = re.sub(r"\d+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    words = [word for word in text.split() if word not in PALAVRAS_IGNORADAS]
    return " ".join(dict.fromkeys(words))


def normalizar_texto(value):
    normalized = unicodedata.normalize("NFD", str(value or "").strip().lower())
    without_accents = "".join(
        character for character in normalized if unicodedata.category(character) != "Mn"
    )
    return re.sub(r"\s+", " ", without_accents).strip()


def textos_correspondem(item_pesquisado, item_cadastrado):
    if not item_pesquisado or not item_cadastrado:
        return False

    searched_words = set(item_pesquisado.split())
    registered_words = set(item_cadastrado.split())
    if not searched_words or not registered_words:
        return False
    if item_pesquisado == item_cadastrado:
        return True
    if searched_words.issubset(registered_words):
        return True
    if registered_words.issubset(searched_words):
        return True
    return any(word in registered_words for word in searched_words)


def parse_valor_brasileiro(value):
    raw_value = str(value or "").strip()
    if not raw_value or raw_value == SALDO_NAO_ENCONTRADO:
        return None

    negative = raw_value.startswith("(") and raw_value.endswith(")")
    normalized = raw_value.replace("R$", "").replace(" ", "").replace("(", "").replace(")", "")
    normalized = normalized.replace(".", "").replace(",", ".")

    try:
        amount = Decimal(normalized)
    except (InvalidOperation, ValueError):
        return None

    return -amount if negative else amount


def formatar_valor_brasileiro(value):
    if value is None:
        return SALDO_NAO_ENCONTRADO

    amount = Decimal(value).quantize(Decimal("0.01"))
    negative = amount < 0
    amount = abs(amount)
    integer_part, decimal_part = f"{amount:.2f}".split(".")

    groups = []
    while integer_part:
        groups.insert(0, integer_part[-3:])
        integer_part = integer_part[:-3]

    formatted = f"{'.'.join(groups)},{decimal_part}"
    return f"-{formatted}" if negative else formatted


def carregar_fundos_condominiais_itens(path=None):
    if path:
        json_path = Path(path)
    else:
        json_path = next(
            (candidate for candidate in JSON_FUNDOS_ITENS_CANDIDATES if candidate.exists()),
            JSON_FUNDOS_ITENS,
        )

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


def encontrar_fundo_do_item(item_title, fundos_itens=None, saldos_fundos=None):
    item_limpo = normalizar_texto(limpar_texto(item_title))
    if not item_limpo:
        return {
            "fundo_de_benfeitorias": "",
            "Saldo_Fundo": "",
            "Saldo_Fundo_Pos_Compra": "",
            "itens_correspondentes": [],
        }

    funds = fundos_itens if fundos_itens is not None else carregar_fundos_condominiais_itens()
    balances = saldos_fundos if saldos_fundos is not None else latest_saldos_fundos()

    for fund, items in funds.items():
        matching_items = []
        for registered_item in items:
            registered_clean = normalizar_texto(limpar_texto(registered_item))
            if textos_correspondem(item_limpo, registered_clean):
                matching_items.append(registered_item)
        if matching_items:
            return {
                "fundo_de_benfeitorias": fund,
                "Saldo_Fundo": balances.get(fund, SALDO_NAO_ENCONTRADO),
                "Saldo_Fundo_Pos_Compra": "",
                "itens_correspondentes": matching_items,
            }

    return {
        "fundo_de_benfeitorias": FUNDO_NAO_ENCONTRADO,
        "Saldo_Fundo": SALDO_NAO_ENCONTRADO,
        "Saldo_Fundo_Pos_Compra": SALDO_NAO_ENCONTRADO,
        "itens_correspondentes": [],
    }


def montar_classificacao_com_fundo_selecionado(task, classificacao_sugerida, saldos_fundos):
    selected_fund = str(task.selected_fund or "").strip()

    if not selected_fund:
        return classificacao_sugerida

    itens_correspondentes = (
        classificacao_sugerida.get("itens_correspondentes", [])
        if classificacao_sugerida.get("fundo_de_benfeitorias") == selected_fund
        else []
    )

    return {
        "fundo_de_benfeitorias": selected_fund,
        "Saldo_Fundo": saldos_fundos.get(selected_fund, SALDO_NAO_ENCONTRADO),
        "Saldo_Fundo_Pos_Compra": "",
        "itens_correspondentes": itens_correspondentes,
        "selecionado_manualmente": True,
    }


def descricao_ordenacao(task):
    return normalizar_texto(task.description or task.title or "")


def aplicar_saldo_pos_compra(tasks, classifications, saldos_fundos):
    running_balances = {
        fund: parse_valor_brasileiro(balance)
        for fund, balance in saldos_fundos.items()
    }

    ordered_tasks = sorted(tasks, key=descricao_ordenacao)

    for task in ordered_tasks:
        classification = classifications.get(task.id)
        if not classification:
            continue

        fund = classification.get("fundo_de_benfeitorias")
        if not fund or fund == FUNDO_NAO_ENCONTRADO:
            classification["Saldo_Fundo_Pos_Compra"] = SALDO_NAO_ENCONTRADO
            classification["Saldo_Fundo_Pos_Compra_Status"] = "indisponivel"
            continue

        current_balance = running_balances.get(fund)
        estimated_value = Decimal(task.estimated_value or 0)

        if current_balance is None:
            classification["Saldo_Fundo"] = SALDO_NAO_ENCONTRADO
            classification["Saldo_Fundo_Pos_Compra"] = SALDO_NAO_ENCONTRADO
            classification["Saldo_Fundo_Pos_Compra_Status"] = "indisponivel"
            continue

        classification["Saldo_Fundo"] = formatar_valor_brasileiro(current_balance)
        if task.status == "comprado":
            classification["Saldo_Fundo_Pos_Compra"] = formatar_valor_brasileiro(current_balance)
            classification["Saldo_Fundo_Pos_Compra_Status"] = "compra_aplicada"
            continue

        post_purchase_balance = current_balance - estimated_value
        classification["Saldo_Fundo"] = formatar_valor_brasileiro(current_balance)
        classification["Saldo_Fundo_Pos_Compra"] = formatar_valor_brasileiro(post_purchase_balance)
        classification["Saldo_Fundo_Pos_Compra_Status"] = (
            "sem_saldo" if post_purchase_balance <= 0 else "com_saldo"
        )
        running_balances[fund] = post_purchase_balance

    return classifications


def classificar_compras_por_fundo(tasks):
    funds = carregar_fundos_condominiais_itens()
    balances = latest_saldos_fundos()
    results = {}

    for task in tasks:
        suggested = encontrar_fundo_do_item(task.title, funds, balances)
        results[task.id] = montar_classificacao_com_fundo_selecionado(
            task,
            suggested,
            balances,
        )

    return aplicar_saldo_pos_compra(tasks, results, balances)
