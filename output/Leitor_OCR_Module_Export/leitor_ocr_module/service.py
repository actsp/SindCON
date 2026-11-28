import csv
import io
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from flask import current_app, has_app_context
from PIL import Image

from .openai_verifier import improve_ocr_text_with_openai, normalize_confidence

MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_CONFIG_BYTES = 1 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
CONFIG_FILENAME = "leitor_ocr_variaveis.csv"
KEY_TERMS = ["SALDO FINAL", "TOTAL A PAGAR", "VENCIMENTO", "VALOR DOCUMENTO", "CNPJ"]
BALANCE_TARGETS = [
    ("ordinario", "ORDINÁRIO"),
    ("fundo_de_reserva_legal", "FUNDO DE RESERVA LEGAL"),
    ("fundo_de_salao_de_festas", "FUNDO DE SALÃO DE FESTAS"),
    ("fundo_de_benfeitorias", "FUNDO DE BENFEITORIAS"),
    ("fundo_extra_seguranca", "FUNDO EXTRA - SEGURANÇA"),
    ("fundo_mini_mercado", "FUNDO MINI MERCADO"),
    ("fundo_de_eventos", "FUNDO DE EVENTOS"),
    ("fundo_de_manutencao", "FUNDO DE MANUTENÇÃO"),
    ("fundo_de_enxoval", "FUNDO DE ENXOVAL"),
    ("fundo_iptu", "FUNDO IPTU"),
    ("fundo_de_inadimplencia", "FUNDO DE INADIMPLÊNCIA"),
]


@dataclass(frozen=True)
class RecognitionTarget:
    variable: str
    label: str
    match_type: str = "startswith"
    min_values: int = 2


@dataclass
class OcrAnalysis:
    filename: str
    document_type: str
    extraction_method: str
    text: str
    pages: int = 1
    highlights: dict[str, list[str]] = field(default_factory=dict)
    saldo_final_texto: str = ""
    saldo_final_valor: str = ""
    saldo_final_linha: str = ""
    grupos_saldo: dict[str, dict[str, str]] = field(default_factory=dict)
    variaveis_reconhecidas: dict[str, str] = field(default_factory=dict)
    configuracoes_variaveis: list[dict[str, str]] = field(default_factory=list)
    enhanced_text: str = ""
    ai_model: str = ""
    ai_confidence: float = 0
    ai_observations: list[str] = field(default_factory=list)
    ai_error: str = ""

    def to_dict(self):
        return {
            "filename": self.filename,
            "document_type": self.document_type,
            "extraction_method": self.extraction_method,
            "text": self.text,
            "pages": self.pages,
            "highlights": self.highlights,
            "saldo_final_texto": self.saldo_final_texto,
            "saldo_final_valor": self.saldo_final_valor,
            "saldo_final_linha": self.saldo_final_linha,
            "grupos_saldo": self.grupos_saldo,
            "variaveis_reconhecidas": self.variaveis_reconhecidas,
            "configuracoes_variaveis": self.configuracoes_variaveis,
            "enhanced_text": self.enhanced_text,
            "ai_model": self.ai_model,
            "ai_confidence": self.ai_confidence,
            "ai_observations": self.ai_observations,
            "ai_error": self.ai_error,
        }


class OcrError(ValueError):
    pass


def analyze_document(file_bytes, filename, improve_with_ai=False):
    name = filename or "documento"
    ext = Path(name).suffix.lower()
    if not file_bytes:
        raise OcrError("Envie um arquivo com conteudo.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise OcrError("Arquivo maior que 12 MB.")
    if ext not in ALLOWED_EXTENSIONS:
        raise OcrError("Formato nao permitido. Envie PDF ou imagem.")

    image_for_ai = None
    if ext == ".pdf":
        text, pages, method = extract_pdf_text(file_bytes)
        if not text.strip():
            text, pages, method, image_for_ai = ocr_pdf_pages(file_bytes)
        document_type = "pdf"
    else:
        text, image_for_ai = ocr_image(file_bytes)
        pages = 1
        method = "ocr_tesseract"
        document_type = "imagem"

    text = normalize_text(text)
    targets = load_recognition_targets()
    configured_variables = extract_configured_variables(text, targets)
    saldo_final = configured_variables.get("saldo_final") or extract_saldo_final(text)
    grupos_saldo = {
        key: value for key, value in configured_variables.items() if key != "saldo_final"
    }
    analysis = OcrAnalysis(
        filename=name,
        document_type=document_type,
        extraction_method=method,
        text=text,
        pages=pages,
        highlights=find_key_terms(text),
        saldo_final_texto=saldo_final["texto"],
        saldo_final_valor=saldo_final["valor"],
        saldo_final_linha=saldo_final["linha"],
        grupos_saldo=grupos_saldo,
        variaveis_reconhecidas=build_recognized_variables(saldo_final, grupos_saldo),
        configuracoes_variaveis=[target_to_dict(target) for target in targets],
    )
    if improve_with_ai:
        review, model, error = improve_ocr_text_with_openai(text, image_for_ai)
        analysis.ai_model = model
        analysis.ai_error = error
        if review:
            analysis.enhanced_text = normalize_text(review.texto_corrigido)
            analysis.ai_confidence = normalize_confidence(review.confianca)
            analysis.ai_observations = review.observacoes
            enhanced_variables = extract_configured_variables(analysis.enhanced_text, targets)
            enhanced_saldo_final = enhanced_variables.get("saldo_final") or extract_saldo_final(
                analysis.enhanced_text
            )
            if enhanced_saldo_final["valor"]:
                analysis.saldo_final_texto = enhanced_saldo_final["texto"]
                analysis.saldo_final_valor = enhanced_saldo_final["valor"]
                analysis.saldo_final_linha = enhanced_saldo_final["linha"]
            enhanced_grupos_saldo = {
                key: value for key, value in enhanced_variables.items() if key != "saldo_final"
            }
            if enhanced_grupos_saldo:
                analysis.grupos_saldo.update(enhanced_grupos_saldo)
            analysis.variaveis_reconhecidas = build_recognized_variables(
                {
                    "texto": analysis.saldo_final_texto,
                    "valor": analysis.saldo_final_valor,
                    "linha": analysis.saldo_final_linha,
                },
                analysis.grupos_saldo,
            )
    return analysis


def extract_pdf_text(file_bytes):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise OcrError("Dependencia pypdf nao instalada.") from exc

    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        extracted = page.extract_text() or ""
        if extracted.strip():
            pages.append(f"--- Pagina {index} ---\n{extracted.strip()}")
    return "\n\n".join(pages), len(reader.pages), "pdf_text"


def ocr_pdf_pages(file_bytes):
    try:
        import fitz
    except ImportError as exc:
        raise OcrError("PDF sem texto embutido. Instale PyMuPDF para OCR de paginas PDF.") from exc

    document = fitz.open(stream=file_bytes, filetype="pdf")
    texts = []
    first_image_jpeg = None
    for index, page in enumerate(document, start=1):
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        image = Image.open(io.BytesIO(pix.tobytes("png")))
        if first_image_jpeg is None:
            first_image_jpeg = prepare_image_for_ai(image)
        text = ocr_pil_image(image)
        if text.strip():
            texts.append(f"--- Pagina {index} ---\n{text.strip()}")
    return "\n\n".join(texts), document.page_count, "pdf_ocr_tesseract", first_image_jpeg


def ocr_image(file_bytes):
    try:
        image = Image.open(io.BytesIO(file_bytes))
    except Exception as exc:
        raise OcrError("Imagem invalida.") from exc
    return ocr_pil_image(image), prepare_image_for_ai(image)


def ocr_pil_image(image):
    configure_tesseract()
    try:
        import pytesseract
    except ImportError as exc:
        raise OcrError("Dependencia pytesseract nao instalada.") from exc

    processed = preprocess_image(image)
    configs = [
        "--oem 3 --psm 6",
        "--oem 3 --psm 4",
        "--oem 3 --psm 11",
        "--oem 3 --psm 12",
    ]
    try:
        candidates = [
            pytesseract.image_to_string(processed, lang="por+eng", config=config)
            for config in configs
        ]
        return choose_best_ocr_text(candidates)
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrError("Tesseract OCR nao encontrado. Configure TESSERACT_CMD.") from exc
    except pytesseract.TesseractError as exc:
        raise OcrError(f"Erro ao executar OCR: {exc}") from exc


def configure_tesseract():
    try:
        import pytesseract
    except ImportError:
        return

    configured = os.getenv("TESSERACT_CMD", "").strip()
    candidates = [
        configured,
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            pytesseract.pytesseract.tesseract_cmd = candidate
            return


def preprocess_image(image):
    rgb = image.convert("RGB")
    arr = np.array(rgb)
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    height, width = gray.shape[:2]
    if max(height, width) < 1200:
        gray = cv2.resize(gray, None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC)
    gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)
    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
    sharp = cv2.filter2D(gray, -1, kernel)
    _, otsu = cv2.threshold(sharp, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(otsu)


def choose_best_ocr_text(candidates):
    def score(text):
        normalized = text or ""
        words = re.findall(r"\w+", normalized)
        key_score = sum(18 for term in KEY_TERMS if term.casefold() in normalized.casefold())
        money_score = min(50, len(re.findall(r"(?:R\$\s*)?\d{1,3}(?:\.\d{3})*,\d{2}", normalized)) * 4)
        return len(words) + key_score + money_score

    return max(candidates or [""], key=score)


def prepare_image_for_ai(image, max_side=2200):
    rgb = image.convert("RGB")
    width, height = rgb.size
    scale = min(1.0, max_side / max(width, height))
    if scale < 1:
        rgb = rgb.resize((int(width * scale), int(height * scale)), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    rgb.save(buffer, format="JPEG", quality=88, optimize=True)
    return buffer.getvalue()


def normalize_text(text):
    lines = [re.sub(r"[ \t]+", " ", line).rstrip() for line in (text or "").splitlines()]
    return "\n".join(lines).strip()


def find_key_terms(text):
    highlights = {}
    lines = text.splitlines()
    for term in KEY_TERMS:
        matches = [line.strip() for line in lines if term.casefold() in line.casefold()]
        if matches:
            highlights[term] = matches
    return highlights


def extract_saldo_final(text):
    result = {"texto": "", "valor": "", "linha": ""}
    if not text:
        return result

    for line in text.splitlines():
        normalized = line.strip()
        if "saldo final" not in normalized.casefold():
            continue
        values = extract_money_values(normalized)
        if not values:
            continue
        result["texto"] = "SALDO FINAL"
        result["valor"] = values[-1]
        result["linha"] = normalized
        return result

    return result


def extract_money_values(text):
    pattern = r"(?:R\$\s*)?(?:\(?-?)\d{1,3}(?:\.\d{3})*,\d{2}\)?"
    values = []
    for match in re.findall(pattern, text or ""):
        cleaned = clean_money_value(match)
        values.append(cleaned)
    return values


def clean_money_value(value):
    cleaned = (value or "").replace("R$", "").strip()
    cleaned = cleaned.strip("()")
    if cleaned.startswith("-"):
        cleaned = cleaned[1:]
    return cleaned


def project_root():
    if has_app_context():
        configured = current_app.config.get("LEITOR_OCR_PROJECT_ROOT")
        if configured:
            return Path(configured)
        return Path(current_app.root_path).parent
    return Path.cwd()


def recognition_config_path():
    if has_app_context():
        configured = current_app.config.get("LEITOR_OCR_CONFIG_PATH")
        if configured:
            return Path(configured)
    return project_root() / CONFIG_FILENAME


def default_recognition_targets():
    return [
        RecognitionTarget("saldo_final", "SALDO FINAL", "contains", 1),
        RecognitionTarget("ordinario", "ORDINARIO", "startswith", 2),
        RecognitionTarget("fundo_de_reserva_legal", "FUNDO DE RESERVA LEGAL", "startswith", 2),
        RecognitionTarget("fundo_de_salao_de_festas", "FUNDO DE SALAO DE FESTAS", "startswith", 2),
        RecognitionTarget("fundo_de_benfeitorias", "FUNDO DE BENFEITORIAS", "startswith", 2),
        RecognitionTarget("fundo_extra_seguranca", "FUNDO EXTRA - SEGURANCA", "startswith", 2),
        RecognitionTarget("fundo_mini_mercado", "FUNDO MINI MERCADO", "startswith", 2),
        RecognitionTarget("fundo_de_eventos", "FUNDO DE EVENTOS", "startswith", 2),
        RecognitionTarget("fundo_de_manutencao", "FUNDO DE MANUTENCAO", "startswith", 2),
        RecognitionTarget("fundo_de_enxoval", "FUNDO DE ENXOVAL", "startswith", 2),
        RecognitionTarget("fundo_iptu", "FUNDO IPTU", "startswith", 2),
        RecognitionTarget("fundo_de_inadimplencia", "FUNDO DE INADIMPLENCIA", "startswith", 2),
    ]


def load_recognition_targets(path=None):
    config_path = Path(path) if path else recognition_config_path()
    if not config_path.exists():
        return default_recognition_targets()

    with config_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        required = {"variavel", "texto_reconhecido"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise OcrError(
                "CSV invalido. Use as colunas variavel,texto_reconhecido,tipo,min_valores,ativo."
            )
        targets = []
        for row in reader:
            if str(row.get("ativo", "1")).strip().lower() in {"0", "false", "nao", "não", "n"}:
                continue
            variable = sanitize_variable(row.get("variavel", ""))
            label = (row.get("texto_reconhecido") or "").strip()
            match_type = (row.get("tipo") or "startswith").strip().casefold()
            if match_type not in {"startswith", "contains"}:
                match_type = "startswith"
            try:
                min_values = int(row.get("min_valores") or 2)
            except (TypeError, ValueError):
                min_values = 2
            if variable and label:
                targets.append(RecognitionTarget(variable, label, match_type, max(1, min_values)))
    return targets or default_recognition_targets()


def save_recognition_config(file_bytes):
    if not file_bytes:
        raise OcrError("Envie um arquivo CSV com as variaveis.")
    if len(file_bytes) > MAX_CONFIG_BYTES:
        raise OcrError("CSV maior que 1 MB.")

    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    required = {"variavel", "texto_reconhecido"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise OcrError("CSV invalido. Inclua pelo menos variavel e texto_reconhecido.")

    output = io.StringIO()
    fieldnames = ["variavel", "texto_reconhecido", "tipo", "min_valores", "ativo"]
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    count = 0
    for row in reader:
        variable = sanitize_variable(row.get("variavel", ""))
        label = (row.get("texto_reconhecido") or "").strip()
        if not variable or not label:
            continue
        match_type = (row.get("tipo") or "startswith").strip().casefold()
        if match_type not in {"startswith", "contains"}:
            match_type = "startswith"
        try:
            min_values = max(1, int(row.get("min_valores") or 2))
        except (TypeError, ValueError):
            min_values = 2
        active = "0" if str(row.get("ativo", "1")).strip().lower() in {"0", "false", "nao", "não", "n"} else "1"
        writer.writerow(
            {
                "variavel": variable,
                "texto_reconhecido": label,
                "tipo": match_type,
                "min_valores": min_values,
                "ativo": active,
            }
        )
        count += 1
    if not count:
        raise OcrError("CSV sem variaveis ativas para reconhecimento.")

    config_path = recognition_config_path()
    config_path.write_text(output.getvalue(), encoding="utf-8", newline="")
    return count, config_path


def sanitize_variable(value):
    sanitized = re.sub(r"[^a-z0-9]+", "_", fold_text(value)).strip("_")
    return sanitized


def target_to_dict(target):
    return {
        "variavel": target.variable,
        "texto_reconhecido": target.label,
        "tipo": target.match_type,
        "min_valores": str(target.min_values),
    }


def target_matches_line(target, line):
    folded_line = fold_text(line)
    folded_label = fold_text(target.label)
    if target.match_type == "contains":
        return folded_label in folded_line
    return folded_line.startswith(folded_label)


def extract_configured_variables(text, targets=None):
    groups = {}
    if not text:
        return groups

    active_targets = targets or load_recognition_targets()
    for line in text.splitlines():
        normalized_line = line.strip()
        for target in active_targets:
            if target.variable in groups:
                continue
            if not target_matches_line(target, normalized_line):
                continue
            values = extract_money_values(normalized_line)
            if len(values) < target.min_values:
                continue
            groups[target.variable] = {
                "texto": target.label,
                "valor": values[-1],
                "linha": normalized_line,
            }
    return groups


def extract_grupos_saldo(text, targets=None):
    configured = extract_configured_variables(text, targets)
    return {key: value for key, value in configured.items() if key != "saldo_final"}


def build_recognized_variables(saldo_final, grupos_saldo):
    variables = {}
    if saldo_final.get("texto"):
        variables["saldo_final_texto"] = saldo_final["texto"]
    if saldo_final.get("valor"):
        variables["saldo_final_valor"] = saldo_final["valor"]

    for key, item in grupos_saldo.items():
        variables[f"{key}_texto"] = item.get("texto", "")
        variables[f"{key}_valor"] = item.get("valor", "")
    return variables


def fold_text(value):
    import unicodedata

    normalized = unicodedata.normalize("NFKD", value or "")
    without_accents = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", without_accents).casefold().strip()
