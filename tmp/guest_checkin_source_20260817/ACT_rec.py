"""Funcoes modulares do sistema Guest Check-in.

Este modulo concentra as principais operacoes de usuario do projeto para
reuso em outro sistema Python maior, preservando o mesmo banco local JSON
usado pelo backend Node/Express.
"""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "server" / "data" / "db.json"
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
DEFAULT_AUTH_TOKEN = os.getenv("AUTH_TOKEN", "local-dev-token")


@dataclass(frozen=True)
class AuthSession:
    """Sessao simples retornada para acesso a funcoes restritas."""

    token: str
    authenticated: bool


def cadastrar_convidado(
    nome: str,
    email: str,
    cpf: str,
    foto_base64: str,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Cadastra ou atualiza convidado usando CPF como chave de negocio."""

    nome_limpo = _validar_nome(nome)
    email_limpo = _validar_email(email)
    cpf_normalizado = normalizar_cpf(cpf)
    _validar_foto_base64(foto_base64)

    banco = carregar_banco(db_path)
    convidados = banco.setdefault("guests", [])
    indice_existente = _indice_por_cpf(convidados, cpf_normalizado)
    agora = _agora_iso()

    convidado = {
        "id": convidados[indice_existente]["id"] if indice_existente >= 0 else str(uuid4()),
        "name": nome_limpo,
        "email": email_limpo,
        "cpf": cpf_normalizado,
        "photo": foto_base64,
        "createdAt": convidados[indice_existente]["createdAt"] if indice_existente >= 0 else agora,
        "updatedAt": agora,
    }

    if indice_existente >= 0:
        convidados[indice_existente] = convidado
    else:
        convidados.append(convidado)

    salvar_banco(banco, db_path)
    return {"guest": convidado, "created": indice_existente < 0}


def login_portaria(
    senha: str,
    admin_password: str = DEFAULT_ADMIN_PASSWORD,
    auth_token: str = DEFAULT_AUTH_TOKEN,
) -> AuthSession:
    """Autentica operador da portaria."""

    autenticado = secrets.compare_digest(str(senha), str(admin_password))
    return AuthSession(token=auth_token if autenticado else "", authenticated=autenticado)


def validar_token(token: str, auth_token: str = DEFAULT_AUTH_TOKEN) -> bool:
    """Valida token para funcoes restritas da portaria."""

    return secrets.compare_digest(str(token), str(auth_token))


def carregar_portaria(
    token: str,
    db_path: str | Path = DEFAULT_DB_PATH,
    auth_token: str = DEFAULT_AUTH_TOKEN,
) -> dict[str, Any]:
    """Carrega a base necessaria para a tela de portaria."""

    _exigir_token(token, auth_token)
    banco = carregar_banco(db_path)
    convidados = banco.get("guests", [])
    logs = banco.get("accessLogs", [])
    return {
        "guests": convidados,
        "accessLogs": logs,
        "guestCount": len(convidados),
        "logCount": len(logs),
    }


def listar_convidados(
    token: str,
    db_path: str | Path = DEFAULT_DB_PATH,
    auth_token: str = DEFAULT_AUTH_TOKEN,
) -> list[dict[str, Any]]:
    """Lista convidados cadastrados para uso administrativo."""

    return carregar_portaria(token, db_path, auth_token)["guests"]


def registrar_acesso_portaria(
    token: str,
    status: str,
    guest_id: str | None = None,
    confidence: float = 0.0,
    db_path: str | Path = DEFAULT_DB_PATH,
    auth_token: str = DEFAULT_AUTH_TOKEN,
) -> dict[str, Any]:
    """Registra resultado de tentativa de acesso na portaria."""

    _exigir_token(token, auth_token)
    if status not in {"allowed", "not_found"}:
        raise ValueError("status deve ser 'allowed' ou 'not_found'.")

    banco = carregar_banco(db_path)
    log = {
        "id": str(uuid4()),
        "guestId": guest_id,
        "status": status,
        "confidence": float(confidence),
        "createdAt": _agora_iso(),
    }
    banco.setdefault("accessLogs", []).insert(0, log)
    banco["accessLogs"] = banco["accessLogs"][:200]
    salvar_banco(banco, db_path)
    return {"log": log}


def resetar_todas_bases(
    token: str,
    db_path: str | Path = DEFAULT_DB_PATH,
    auth_token: str = DEFAULT_AUTH_TOKEN,
) -> dict[str, Any]:
    """Apaga convidados, fotos Base64 e logs do banco local."""

    _exigir_token(token, auth_token)
    banco_vazio = {"guests": [], "accessLogs": []}
    salvar_banco(banco_vazio, db_path)
    return {"ok": True, "message": "Todas as bases locais foram resetadas.", "resetAt": _agora_iso()}


def comparar_descritores_faciais(
    descritor_atual: Iterable[float],
    descritores_cadastrados: Iterable[dict[str, Any]],
    threshold: float = 0.48,
) -> dict[str, Any] | None:
    """Compara embeddings faciais ja calculados por face-api.js ou outro motor.

    O modulo nao calcula embeddings; ele apenas compara vetores numericos para
    facilitar integracao com outro projeto que ja possua motor facial.
    """

    atual = [float(valor) for valor in descritor_atual]
    melhor: dict[str, Any] | None = None

    for item in descritores_cadastrados:
        distancia = _distancia_euclidiana(atual, item["descriptor"])
        if melhor is None or distancia < melhor["distance"]:
            melhor = {
                "guest": item.get("guest"),
                "distance": distancia,
                "confidence": max(0.0, 1.0 - distancia),
            }

    if melhor and melhor["distance"] <= threshold:
        return melhor
    return None


def carregar_banco(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Le banco JSON local, criando estrutura vazia se necessario."""

    caminho = Path(db_path)
    if not caminho.exists():
        return {"guests": [], "accessLogs": []}

    with caminho.open("r", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)

    dados.setdefault("guests", [])
    dados.setdefault("accessLogs", [])
    return dados


def salvar_banco(banco: dict[str, Any], db_path: str | Path = DEFAULT_DB_PATH) -> None:
    """Salva banco JSON de forma atomica."""

    caminho = Path(db_path)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=caminho.parent) as temporario:
        json.dump(banco, temporario, ensure_ascii=False, indent=2)
        temporario.write("\n")
        temp_name = temporario.name

    Path(temp_name).replace(caminho)


def normalizar_cpf(cpf: str) -> str:
    """Remove mascara e valida CPF com 11 digitos."""

    cpf_normalizado = re.sub(r"\D", "", str(cpf))
    if len(cpf_normalizado) != 11:
        raise ValueError("CPF deve conter 11 digitos.")
    return cpf_normalizado


def _validar_nome(nome: str) -> str:
    nome_limpo = str(nome).strip()
    if len(nome_limpo) < 3:
        raise ValueError("Nome deve ter pelo menos 3 caracteres.")
    return nome_limpo


def _validar_email(email: str) -> str:
    email_limpo = str(email).strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email_limpo):
        raise ValueError("Email invalido.")
    return email_limpo


def _validar_foto_base64(foto_base64: str) -> None:
    if not isinstance(foto_base64, str) or not foto_base64.startswith("data:image/"):
        raise ValueError("Foto deve ser uma imagem Base64.")
    if ";base64," not in foto_base64:
        raise ValueError("Foto deve estar no formato data:image/*;base64.")

    cabecalho, conteudo = foto_base64.split(";base64,", 1)
    if not cabecalho or not conteudo:
        raise ValueError("Foto Base64 invalida.")
    try:
        base64.b64decode(conteudo, validate=True)
    except Exception as exc:
        raise ValueError("Conteudo Base64 da foto invalido.") from exc


def _indice_por_cpf(convidados: list[dict[str, Any]], cpf: str) -> int:
    for indice, convidado in enumerate(convidados):
        if convidado.get("cpf") == cpf:
            return indice
    return -1


def _exigir_token(token: str, auth_token: str) -> None:
    if not validar_token(token, auth_token):
        raise PermissionError("Acesso nao autorizado.")


def _distancia_euclidiana(primeiro: Iterable[float], segundo: Iterable[float]) -> float:
    primeiro_lista = [float(valor) for valor in primeiro]
    segundo_lista = [float(valor) for valor in segundo]
    if len(primeiro_lista) != len(segundo_lista):
        raise ValueError("Descritores faciais devem ter o mesmo tamanho.")

    soma = sum((a - b) ** 2 for a, b in zip(primeiro_lista, segundo_lista))
    return soma**0.5


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


__all__ = [
    "AuthSession",
    "cadastrar_convidado",
    "carregar_banco",
    "carregar_portaria",
    "comparar_descritores_faciais",
    "listar_convidados",
    "login_portaria",
    "normalizar_cpf",
    "registrar_acesso_portaria",
    "resetar_todas_bases",
    "salvar_banco",
    "validar_token",
]
