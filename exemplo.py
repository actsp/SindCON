import json
import os
import re
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
JSON_FUNDOS_ITENS = BASE_DIR / "fundos_condominiais_itens.json"
DB_CONTAS_FUNDOS = BASE_DIR / "instance" / "Contas_e_Fundos.db"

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


def limpar_texto(texto_sujo: Any) -> str:
    """
    Remove numeros, pontuacao e palavras indesejadas.

    Exemplo:
        "Smart TV 32" -> "tv"
    """
    texto = str(texto_sujo).lower()
    texto = re.sub(r"\d+", " ", texto)
    texto = re.sub(r"[^\w\s]", " ", texto, flags=re.UNICODE)

    palavras_limpas = []

    for palavra in texto.split():
        if palavra not in PALAVRAS_IGNORADAS:
            palavras_limpas.append(palavra)

    return " ".join(dict.fromkeys(palavras_limpas))


def normalizar_texto(texto: Any) -> str:
    texto_normalizado = str(texto).strip().lower()
    texto_normalizado = unicodedata.normalize("NFD", texto_normalizado)
    texto_normalizado = "".join(
        caractere
        for caractere in texto_normalizado
        if unicodedata.category(caractere) != "Mn"
    )
    return texto_normalizado


def textos_correspondem(item_pesquisado: str, item_cadastrado: str) -> bool:
    """
    Verifica se o item limpo pesquisado consta no item cadastrado.

    A comparacao e feita por palavras inteiras para evitar falso positivo:
        "tv" deve encontrar "smart tv";
        "tv" nao deve encontrar "cftv".
    """
    if not item_pesquisado or not item_cadastrado:
        return False

    palavras_pesquisadas = set(item_pesquisado.split())
    palavras_cadastradas = set(item_cadastrado.split())

    if not palavras_pesquisadas or not palavras_cadastradas:
        return False

    if item_pesquisado == item_cadastrado:
        return True

    if palavras_pesquisadas.issubset(palavras_cadastradas):
        return True

    if palavras_cadastradas.issubset(palavras_pesquisadas):
        return True

    return any(palavra in palavras_cadastradas for palavra in palavras_pesquisadas)


def carregar_fundos_condominiais_itens(caminho_json: Path) -> dict[str, list[str]]:
    with caminho_json.open("r", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)

    fundos_itens = {}

    for registro in dados.get("fundos", []):
        fundo = str(registro.get("fundo", "")).strip()
        itens = registro.get("itens", [])

        if fundo and isinstance(itens, list):
            fundos_itens[fundo] = [str(item).strip() for item in itens if str(item).strip()]

    return fundos_itens


def montar_fundos_condominiais_itens_atuais(
    fundos_itens: dict[str, list[str]],
    item_a_comprar_limpo: str,
) -> dict[str, dict[str, list[str]]]:
    """
    Cria o dicionario intermediario Fundos_condominiais_itens_ATUAIS.

    Ele contem apenas os fundos cujos itens cadastrados correspondem ao item
    limpo pesquisado.
    """
    item_normalizado = normalizar_texto(item_a_comprar_limpo)
    Fundos_condominiais_itens_ATUAIS = {}

    for fundo, itens in fundos_itens.items():
        itens_correspondentes = []

        for item_cadastrado in itens:
            item_cadastrado_limpo = limpar_texto(item_cadastrado)
            item_cadastrado_normalizado = normalizar_texto(item_cadastrado_limpo)

            if textos_correspondem(item_normalizado, item_cadastrado_normalizado):
                itens_correspondentes.append(item_cadastrado)

        if itens_correspondentes:
            Fundos_condominiais_itens_ATUAIS[fundo] = {
                "itens_correspondentes": itens_correspondentes
            }

    return Fundos_condominiais_itens_ATUAIS


def carregar_saldos_fundos(caminho_db: Path) -> dict[str, str]:
    """
    Carrega os saldos atuais da tabela contas_e_fundos.
    """
    with sqlite3.connect(caminho_db) as conexao:
        cursor = conexao.execute(
            """
            SELECT variavel, valor_reconhecido
            FROM contas_e_fundos
            WHERE variavel IS NOT NULL
              AND valor_reconhecido IS NOT NULL
            """
        )

        return {
            str(fundo).strip(): str(saldo).strip()
            for fundo, saldo in cursor.fetchall()
        }


def adicionar_saldos_aos_fundos(
    Fundos_condominiais_itens_ATUAIS: dict[str, dict[str, list[str]]],
    saldos_fundos: dict[str, str],
) -> dict[str, dict[str, Any]]:
    for fundo, dados_fundo in Fundos_condominiais_itens_ATUAIS.items():
        dados_fundo["Saldo_Fundo"] = saldos_fundos.get(fundo, "Saldo nao encontrado")

    return Fundos_condominiais_itens_ATUAIS


def classificar_item_sem_ia(
    Fundos_condominiais_itens_ATUAIS: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Classificacao deterministica usada quando a API nao estiver disponivel.
    """
    fundos_recomendados = []

    for fundo, dados_fundo in Fundos_condominiais_itens_ATUAIS.items():
        itens = dados_fundo.get("itens_correspondentes", [])
        fundos_recomendados.append(
            {
                "FUNDO": fundo,
                "Saldo_Fundo": dados_fundo.get("Saldo_Fundo", "Nao encontrado"),
                "justificativa": (
                    "Item encontrado no cadastro de itens do fundo: "
                    f"{', '.join(itens)}"
                ),
            }
        )

    return {"fundos_recomendados": fundos_recomendados}


def classificar_item_com_ia(
    item_a_comprar_limpo: str,
    Fundos_condominiais_itens_ATUAIS: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Envia para a API da OpenAI os fundos candidatos e pede a classificacao.
    """
    if not Fundos_condominiais_itens_ATUAIS:
        return {"fundos_recomendados": []}

    try:
        from openai import OpenAI
    except ImportError as erro:
        raise RuntimeError(
            "Pacote openai nao instalado. Execute: pip install openai"
        ) from erro

    load_dotenv(BASE_DIR / ".env")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Aviso: OPENAI_API_KEY nao definida. Usando classificacao local.")
        return classificar_item_sem_ia(Fundos_condominiais_itens_ATUAIS)

    modelo = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=api_key)

    prompt = {
        "item_a_comprar_limpo": item_a_comprar_limpo,
        "Fundos_condominiais_itens_ATUAIS": Fundos_condominiais_itens_ATUAIS,
        "instrucao": (
            "Aprenda pelos itens_correspondentes a qual fundo o item pertence. "
            "Retorne apenas JSON com a chave fundos_recomendados. "
            "Cada item deve ter FUNDO, Saldo_Fundo e justificativa curta."
        ),
    }

    try:
        resposta = client.chat.completions.create(
            model=modelo,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Voce e administrador de empresas e sindico profissional. "
                        "Classifique compras condominiais usando somente os fundos "
                        "candidatos enviados pelo usuario."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(prompt, ensure_ascii=False),
                },
            ],
            response_format={"type": "json_object"},
        )

        conteudo = resposta.choices[0].message.content or "{}"
        return json.loads(conteudo)

    except Exception as erro:
        print(f"Aviso: nao foi possivel usar a API OpenAI ({erro}).")
        print("Usando classificacao local baseada no JSON e no saldo do banco.")
        return classificar_item_sem_ia(Fundos_condominiais_itens_ATUAIS)


def exibir_resultado_final(
    item_a_comprar_limpo: str,
    classificacao_ia: dict[str, Any],
) -> None:
    fundos_recomendados = classificacao_ia.get("fundos_recomendados", [])

    if not fundos_recomendados:
        print(f"item_a_comprar_limpo: {item_a_comprar_limpo}")
        print("FUNDO: Nenhum fundo encontrado")
        print("Saldo_Fundo: Nao encontrado")
        return

    for fundo in fundos_recomendados:
        print(f"item_a_comprar_limpo: {item_a_comprar_limpo}")
        print(f"FUNDO: {fundo.get('FUNDO', 'Nao informado')}")
        print(f"Saldo_Fundo: {fundo.get('Saldo_Fundo', 'Nao informado')}")
        print("-" * 60)


def executar_consulta() -> None:
    item_a_comprar = input("Qual item deseja comprar? ").strip()

    if not item_a_comprar:
        print("Nenhum item informado.")
        return

    item_a_comprar_limpo = limpar_texto(item_a_comprar)

    fundos_itens = carregar_fundos_condominiais_itens(JSON_FUNDOS_ITENS)
    Fundos_condominiais_itens_ATUAIS = montar_fundos_condominiais_itens_atuais(
        fundos_itens=fundos_itens,
        item_a_comprar_limpo=item_a_comprar_limpo,
    )

    if not Fundos_condominiais_itens_ATUAIS:
        exibir_resultado_final(
            item_a_comprar_limpo=item_a_comprar_limpo,
            classificacao_ia={"fundos_recomendados": []},
        )
        return

    saldos_fundos = carregar_saldos_fundos(DB_CONTAS_FUNDOS)
    Fundos_condominiais_itens_ATUAIS = adicionar_saldos_aos_fundos(
        Fundos_condominiais_itens_ATUAIS=Fundos_condominiais_itens_ATUAIS,
        saldos_fundos=saldos_fundos,
    )

    classificacao_ia = classificar_item_com_ia(
        item_a_comprar_limpo=item_a_comprar_limpo,
        Fundos_condominiais_itens_ATUAIS=Fundos_condominiais_itens_ATUAIS,
    )

    exibir_resultado_final(
        item_a_comprar_limpo=item_a_comprar_limpo,
        classificacao_ia=classificacao_ia,
    )


if __name__ == "__main__":
    executar_consulta()
