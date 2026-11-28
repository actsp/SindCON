from __future__ import annotations

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .pdf_utils import NumberedCanvas, pdf_logo_flowable


FACIAL_CONSENT_VERSION = "LGPD-FACIAL-1.0"


def facial_lgpd_pdf():
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=48, rightMargin=48, topMargin=48, bottomMargin=42)
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    body.alignment = 4
    elements = []
    logo = pdf_logo_flowable()
    if logo:
        elements.append(logo)
    elements.extend([
        Paragraph("Termo de Consentimento para Cadastro Facial", styles["Title"]),
        Paragraph(f"Versao: {FACIAL_CONSENT_VERSION}", styles["Normal"]),
        Spacer(1, 14),
    ])
    paragraphs = [
        "Autorizo o SindCON a coletar e tratar minha imagem facial, nome, e-mail e CPF para fins de identificacao, controle de acesso, check-in, check-out, auditoria de seguranca e rastreabilidade operacional relacionada ao condominio ou empresa contratante.",
        "Declaro estar ciente de que a imagem facial e dado pessoal sensivel nos termos da Lei Geral de Protecao de Dados Pessoais (LGPD), Lei nº 13.709/2018, e que seu uso deve ocorrer apenas para as finalidades informadas neste termo.",
        "O SindCON devera armazenar os dados em banco persistente protegido, com controle de acesso, registro de auditoria, retencao proporcional a finalidade e possibilidade de exclusao quando solicitado pelo titular ou pelo administrador autorizado.",
        "O titular podera solicitar consulta, correcao, revogacao do consentimento ou exclusao dos dados faciais, observadas obrigacoes legais, contratuais ou de seguranca aplicaveis.",
        "Este termo nao substitui a politica de privacidade completa do controlador dos dados, devendo ser usado como documento padrao inicial para o fluxo de cadastro facial do sistema.",
    ]
    for paragraph in paragraphs:
        elements.append(Paragraph(paragraph, body))
        elements.append(Spacer(1, 10))
    document.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer
