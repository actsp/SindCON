import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import current_app, has_app_context

DB_FILENAME = "Contas_e_Fundos.db"
MOVIMENTO_APLICADO = "aplicado"
MOVIMENTO_REVERTIDO = "revertido"
ARQUIVO_AJUSTE_MANUAL = "ajuste_manual"


def project_root():
    if has_app_context():
        configured = current_app.config.get("LEITOR_OCR_PROJECT_ROOT")
        if configured:
            return Path(configured)
        return Path(current_app.root_path).parent
    return Path.cwd()


def contas_fundos_db_path():
    if has_app_context():
        configured = current_app.config.get("CONTAS_FUNDOS_DB_PATH")
        if configured:
            return Path(configured)
    return project_root() / "instance" / DB_FILENAME


def get_connection():
    db_path = contas_fundos_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def init_contas_fundos_db():
    with closing(get_connection()) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS contas_e_fundos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                arquivo_origem TEXT NOT NULL,
                variavel TEXT NOT NULL,
                texto_reconhecido TEXT NOT NULL,
                valor_reconhecido TEXT NOT NULL,
                linha_origem TEXT,
                criado_em TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            DELETE FROM contas_e_fundos
            WHERE id NOT IN (
                SELECT MIN(id)
                FROM contas_e_fundos
                GROUP BY
                    arquivo_origem,
                    variavel,
                    texto_reconhecido,
                    valor_reconhecido,
                    COALESCE(linha_origem, '')
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_contas_e_fundos_criado_em
            ON contas_e_fundos (criado_em DESC)
            """
        )
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_contas_e_fundos_reconhecimento
            ON contas_e_fundos (
                arquivo_origem,
                variavel,
                texto_reconhecido,
                valor_reconhecido,
                linha_origem
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS compras_fundos_movimentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL UNIQUE,
                variavel TEXT NOT NULL,
                valor_compra TEXT NOT NULL,
                valor_compra_decimal TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'aplicado',
                criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_compras_fundos_movimentos_variavel
            ON compras_fundos_movimentos (variavel, status, atualizado_em DESC)
            """
        )
        connection.commit()


def save_grupos_saldo(filename, grupos_saldo):
    if not grupos_saldo:
        return 0

    init_contas_fundos_db()
    created_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    rows = [
        (
            filename or "documento",
            variable,
            item.get("texto", ""),
            item.get("valor", ""),
            item.get("linha", ""),
            created_at,
        )
        for variable, item in grupos_saldo.items()
        if item.get("texto") and item.get("valor")
    ]
    if not rows:
        return 0

    with closing(get_connection()) as connection:
        inserted_count = 0
        for row in rows:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO contas_e_fundos (
                    arquivo_origem,
                    variavel,
                    texto_reconhecido,
                    valor_reconhecido,
                    linha_origem,
                    criado_em
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            inserted_count += cursor.rowcount
            if cursor.rowcount == 0:
                connection.execute(
                    """
                    UPDATE contas_e_fundos
                    SET criado_em = ?
                    WHERE arquivo_origem = ?
                      AND variavel = ?
                      AND texto_reconhecido = ?
                      AND valor_reconhecido = ?
                      AND linha_origem = ?
                    """,
                    (row[5], row[0], row[1], row[2], row[3], row[4]),
                )
        connection.commit()
        return inserted_count


def list_contas_fundos(limit=100):
    init_contas_fundos_db()
    with closing(get_connection()) as connection:
        cursor = connection.execute(
            """
            SELECT
                id,
                arquivo_origem,
                variavel,
                texto_reconhecido,
                valor_reconhecido,
                linha_origem,
                criado_em
            FROM contas_e_fundos
            ORDER BY criado_em DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]


def list_saldos_fundos_atualizados():
    init_contas_fundos_db()
    saldos_atualizados = latest_saldos_fundos()
    latest_by_variable = {}
    with closing(get_connection()) as connection:
        cursor = connection.execute(
            """
            SELECT
                id,
                arquivo_origem,
                variavel,
                texto_reconhecido,
                valor_reconhecido,
                linha_origem,
                criado_em
            FROM contas_e_fundos
            WHERE variavel IS NOT NULL
              AND valor_reconhecido IS NOT NULL
            ORDER BY criado_em DESC, id DESC
            """
        )
        for row in cursor.fetchall():
            variable = str(row["variavel"] or "").strip()
            if variable and variable not in latest_by_variable:
                latest_by_variable[variable] = dict(row)

    rows = []
    for variable, item in latest_by_variable.items():
        item["valor_original"] = item["valor_reconhecido"]
        item["valor_reconhecido"] = saldos_atualizados.get(variable, item["valor_reconhecido"])
        item["saldo_atualizado"] = item["valor_reconhecido"]
        item["saldo_foi_atualizado"] = item["valor_original"] != item["saldo_atualizado"]
        rows.append(item)
    return rows


def parse_valor_brasileiro(value):
    raw_value = str(value or "").strip()
    if not raw_value:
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


def _latest_saldos_base(connection):
    saldos = {}
    cursor = connection.execute(
        """
        SELECT variavel, valor_reconhecido, criado_em
        FROM contas_e_fundos
        WHERE variavel IS NOT NULL
          AND valor_reconhecido IS NOT NULL
        ORDER BY criado_em DESC, id DESC
        """
    )
    for row in cursor.fetchall():
        variable = str(row["variavel"] or "").strip()
        if variable and variable not in saldos:
            saldos[variable] = {
                "valor": str(row["valor_reconhecido"] or "").strip(),
                "criado_em": str(row["criado_em"] or "").strip(),
            }
    return saldos


def _movimentos_ativos(connection):
    cursor = connection.execute(
        """
        SELECT task_id, variavel, valor_compra_decimal, atualizado_em
        FROM compras_fundos_movimentos
        WHERE status = ?
        ORDER BY atualizado_em ASC, id ASC
        """,
        (MOVIMENTO_APLICADO,),
    )
    return [dict(row) for row in cursor.fetchall()]


def latest_saldos_fundos():
    init_contas_fundos_db()
    saldos = {}
    with closing(get_connection()) as connection:
        saldos_base = _latest_saldos_base(connection)
        saldos_decimais = {}
        for variable, data in saldos_base.items():
            parsed = parse_valor_brasileiro(data["valor"])
            if parsed is None:
                saldos[variable] = data["valor"]
            else:
                saldos_decimais[variable] = parsed

        for movimento in _movimentos_ativos(connection):
            variable = str(movimento["variavel"] or "").strip()
            base = saldos_base.get(variable)
            if not base:
                continue
            if str(movimento["atualizado_em"] or "") <= str(base["criado_em"] or ""):
                continue
            try:
                amount = Decimal(str(movimento["valor_compra_decimal"] or "0"))
            except (InvalidOperation, ValueError):
                continue
            if variable not in saldos_decimais:
                continue
            saldos_decimais[variable] -= amount

        for variable, amount in saldos_decimais.items():
            saldos[variable] = formatar_valor_brasileiro(amount)
    return saldos


def apply_purchase_movement(task_id, variavel, valor_compra):
    init_contas_fundos_db()
    variable = str(variavel or "").strip()
    amount = Decimal(valor_compra or 0).quantize(Decimal("0.01"))
    if not task_id or not variable or amount <= 0:
        return {"applied": False, "reason": "dados_invalidos"}

    before_balance = latest_saldos_fundos().get(variable)
    before_amount = parse_valor_brasileiro(before_balance)
    if before_amount is None:
        return {"applied": False, "reason": "saldo_nao_encontrado", "Saldo_Fundo": before_balance}

    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with closing(get_connection()) as connection:
        cursor = connection.execute(
            """
            SELECT status, variavel, valor_compra_decimal
            FROM compras_fundos_movimentos
            WHERE task_id = ?
            """,
            (task_id,),
        )
        existing = cursor.fetchone()
        if existing and existing["status"] == MOVIMENTO_APLICADO:
            after_balance = latest_saldos_fundos().get(variable)
            return {
                "applied": True,
                "already_applied": True,
                "Saldo_Fundo": before_balance,
                "Saldo_Fundo_Pos_Compra": after_balance,
            }

        connection.execute(
            """
            INSERT INTO compras_fundos_movimentos (
                task_id,
                variavel,
                valor_compra,
                valor_compra_decimal,
                status,
                criado_em,
                atualizado_em
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(task_id) DO UPDATE SET
                variavel = excluded.variavel,
                valor_compra = excluded.valor_compra,
                valor_compra_decimal = excluded.valor_compra_decimal,
                status = excluded.status,
                atualizado_em = excluded.atualizado_em
            """,
            (
                task_id,
                variable,
                formatar_valor_brasileiro(amount),
                str(amount),
                MOVIMENTO_APLICADO,
                now,
                now,
            ),
        )
        connection.commit()

    after_amount = before_amount - amount
    return {
        "applied": True,
        "already_applied": False,
        "Saldo_Fundo": before_balance,
        "Saldo_Fundo_Pos_Compra": formatar_valor_brasileiro(after_amount),
    }


def revert_purchase_movement(task_id):
    init_contas_fundos_db()
    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with closing(get_connection()) as connection:
        cursor = connection.execute(
            """
            UPDATE compras_fundos_movimentos
            SET status = ?, atualizado_em = ?
            WHERE task_id = ? AND status = ?
            """,
            (MOVIMENTO_REVERTIDO, now, task_id, MOVIMENTO_APLICADO),
        )
        connection.commit()
        return {"reverted": cursor.rowcount > 0, "rows": cursor.rowcount}


def set_manual_fund_balance(variavel, valor, usuario="administrador"):
    init_contas_fundos_db()
    variable = str(variavel or "").strip()
    amount = parse_valor_brasileiro(valor)
    if not variable or amount is None:
        return {"updated": False, "reason": "dados_invalidos"}

    created_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with closing(get_connection()) as connection:
        connection.execute(
            """
            INSERT INTO contas_e_fundos (
                arquivo_origem,
                variavel,
                texto_reconhecido,
                valor_reconhecido,
                linha_origem,
                criado_em
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                ARQUIVO_AJUSTE_MANUAL,
                variable,
                "AJUSTE MANUAL DE SALDO",
                formatar_valor_brasileiro(amount),
                f"Ajustado por {usuario or 'administrador'}",
                created_at,
            ),
        )
        connection.commit()

    return {
        "updated": True,
        "variavel": variable,
        "valor_reconhecido": formatar_valor_brasileiro(amount),
    }
