import base64
import json
import os

from pydantic import BaseModel, Field, ValidationError


class OpenAITextReview(BaseModel):
    texto_corrigido: str = Field(default="")
    observacoes: list[str] = Field(default_factory=list)
    confianca: float = Field(default=0)


def improve_ocr_text_with_openai(text, image_jpeg=None, client=None, model=None):
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if client is None and not api_key:
        return None, "", "OPENAI_API_KEY ausente."

    model = model or os.getenv("OPENAI_MODEL", "gpt-5.4-mini")
    client = client or _build_client(api_key)
    content = [
        {
            "type": "input_text",
            "text": (
                "Revise o texto OCR abaixo, produzido a partir de documento de condominio, "
                "boleto, demonstrativo, nota fiscal ou imagem enviada por smartphone. "
                "Corrija erros obvios de OCR sem inventar dados. Preserve quebras de linha "
                "quando ajudarem a leitura. Dê atencao especial a valores, datas, CNPJ, "
                "vencimento, total a pagar e SALDO FINAL. Responda apenas JSON valido com "
                "texto_corrigido, observacoes e confianca percentual de 0 a 100.\n\n"
                f"TEXTO OCR:\n{text}"
            ),
        }
    ]
    if image_jpeg:
        encoded = base64.b64encode(image_jpeg).decode("ascii")
        content.append({"type": "input_image", "image_url": f"data:image/jpeg;base64,{encoded}"})

    try:
        response = client.responses.create(
            model=model,
            input=[{"role": "user", "content": content}],
        )
        payload = _extract_response_text(response)
        review = _parse_review(payload)
        review.confianca = normalize_confidence(review.confianca)
        return review, model, ""
    except Exception as exc:
        return None, model, f"Falha ao melhorar texto com OpenAI: {exc}"


def normalize_confidence(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    if 0 <= number <= 1:
        number *= 100
    return max(0, min(100, round(number, 2)))


def _build_client(api_key):
    from openai import OpenAI

    return OpenAI(api_key=api_key)


def _extract_response_text(response):
    output_text = getattr(response, "output_text", None)
    if output_text:
        return output_text

    if isinstance(response, dict):
        return response.get("output_text", "")
    return ""


def _parse_review(payload):
    text = (payload or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        data = json.loads(text)
        return OpenAITextReview.model_validate(data)
    except (json.JSONDecodeError, ValidationError):
        return OpenAITextReview(texto_corrigido=text, observacoes=["Resposta OpenAI fora do JSON esperado."], confianca=0)
