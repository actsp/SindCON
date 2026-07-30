import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DB_FILENAME = "Contas_e_Fundos.db"


def project_root():
    return Path(__file__).resolve().parents[2]


def contas_fundos_db_path():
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
        connection.commit()


def save_grupos_saldo(filename, grupos_saldo):
    if not grupos_saldo:
        return 0

    init_contas_fundos_db()
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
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
        before_count = connection.total_changes
        connection.executemany(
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
            rows,
        )
        connection.commit()
        return connection.total_changes - before_count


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
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]


def latest_saldos_fundos():
    init_contas_fundos_db()
    saldos = {}
    with closing(get_connection()) as connection:
        cursor = connection.execute(
            """
            SELECT variavel, valor_reconhecido
            FROM contas_e_fundos
            WHERE variavel IS NOT NULL
              AND valor_reconhecido IS NOT NULL
            ORDER BY id DESC
            """
        )
        for row in cursor.fetchall():
            variable = str(row["variavel"] or "").strip()
            if variable and variable not in saldos:
                saldos[variable] = str(row["valor_reconhecido"] or "").strip()
    return saldos
