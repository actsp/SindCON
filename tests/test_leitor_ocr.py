from io import BytesIO

from PIL import Image
from reportlab.pdfgen import canvas

from pathlib import Path

from app.leitor_ocr.service import (
    analyze_document,
    extract_configured_variables,
    extract_grupos_saldo,
    extract_saldo_final,
    find_key_terms,
    load_recognition_targets,
)


def make_pdf(text):
    buffer = BytesIO()
    c = canvas.Canvas(buffer)
    y = 780
    for line in text.splitlines():
        c.drawString(72, y, line)
        y -= 18
    c.save()
    return buffer.getvalue()


def test_leitor_ocr_extracts_pdf_text():
    pdf = make_pdf("CONTA SALDO ANT. CREDITOS DEBITOS SALDO FINAL\nSALDO FINAL 576.934,70")
    result = analyze_document(pdf, "boleto.pdf")
    assert result.extraction_method == "pdf_text"
    assert "SALDO FINAL" in result.text
    assert "SALDO FINAL" in result.highlights
    assert result.saldo_final_texto == "SALDO FINAL"
    assert result.saldo_final_valor == "576.934,70"


def test_leitor_ocr_page(auth):
    r = auth.get("/leitor-ocr/")
    assert r.status_code == 200
    assert b"Leitor_OCR" in r.data


def test_leitor_ocr_aliases_are_active(auth):
    for path in ("/leitor-ocr", "/leitor_ocr", "/Leitor_OCR"):
        r = auth.get(path, follow_redirects=True)
        assert r.status_code == 200
        assert b"Leitor_OCR" in r.data


def test_leitor_ocr_upload_pdf(auth):
    pdf = make_pdf("Boleto de condominio\nSALDO FINAL 576.934,70")
    r = auth.post(
        "/leitor-ocr/",
        data={"documento": (BytesIO(pdf), "boleto.pdf")},
        content_type="multipart/form-data",
    )
    assert r.status_code == 200
    assert b"SALDO FINAL" in r.data
    assert b"576.934,70" in r.data
    assert b"saldo_final_texto" in r.data
    assert b"saldo_final_valor" in r.data


def test_leitor_ocr_upload_saves_balance_groups(auth, monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    pdf = make_pdf("ORDINARIO 10,00 15,00 20,00")
    r = auth.post(
        "/leitor-ocr/",
        data={"documento": (BytesIO(pdf), "fundos.pdf")},
        content_type="multipart/form-data",
    )
    assert r.status_code == 200
    assert b"Contas_e_Fundos.db" in r.data
    rows = contas_fundos_db.list_contas_fundos()
    assert rows[0]["texto_reconhecido"] == "ORDINARIO"
    assert rows[0]["valor_reconhecido"] == "20,00"


def test_leitor_ocr_upload_does_not_duplicate_same_balance_group(auth, monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    pdf = make_pdf("ORDINARIO 10,00 15,00 20,00")
    for _ in range(2):
        r = auth.post(
            "/leitor-ocr/",
            data={"documento": (BytesIO(pdf), "fundos.pdf")},
            content_type="multipart/form-data",
        )
        assert r.status_code == 200
    rows = contas_fundos_db.list_contas_fundos()
    assert len(rows) == 1
    assert rows[0]["variavel"] == "ordinario"
    assert rows[0]["valor_reconhecido"] == "20,00"


def test_contas_fundos_balance_movements_update_and_revert(monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
            }
        },
    )

    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.270,15"

    result = contas_fundos_db.apply_purchase_movement(10, "fundo_de_benfeitorias", "100.00")
    assert result["applied"] is True
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    result = contas_fundos_db.apply_purchase_movement(10, "fundo_de_benfeitorias", "100.00")
    assert result["already_applied"] is True
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    result = contas_fundos_db.revert_purchase_movement(10)
    assert result["reverted"] is True
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.270,15"


def test_new_ocr_balance_refresh_ignores_previous_purchase_movements(monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
            }
        },
    )
    contas_fundos_db.apply_purchase_movement(10, "fundo_de_benfeitorias", "100.00")
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    contas_fundos_db.save_grupos_saldo(
        "novo-boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.500,00",
                "linha": "FUNDO DE BENFEITORIAS 1.500,00",
            }
        },
    )

    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.500,00"


def test_reupload_same_ocr_balance_refreshes_without_duplicate(monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    grupo = {
        "fundo_de_benfeitorias": {
            "texto": "FUNDO DE BENFEITORIAS",
            "valor": "1.270,15",
            "linha": "FUNDO DE BENFEITORIAS 1.270,15",
        }
    }
    assert contas_fundos_db.save_grupos_saldo("boleto.pdf", grupo) == 1
    contas_fundos_db.apply_purchase_movement(10, "fundo_de_benfeitorias", "100.00")
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.170,15"

    assert contas_fundos_db.save_grupos_saldo("boleto.pdf", grupo) == 0

    assert len(contas_fundos_db.list_contas_fundos()) == 1
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.270,15"


def test_updated_fund_list_shows_current_balance_after_purchase(monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
            }
        },
    )
    contas_fundos_db.apply_purchase_movement(10, "fundo_de_benfeitorias", "100.00")

    rows = contas_fundos_db.list_saldos_fundos_atualizados()

    assert rows[0]["variavel"] == "fundo_de_benfeitorias"
    assert rows[0]["valor_original"] == "1.270,15"
    assert rows[0]["saldo_atualizado"] == "1.170,15"
    assert rows[0]["saldo_foi_atualizado"] is True


def test_manual_fund_balance_adjustment_becomes_new_base(monkeypatch, tmp_path):
    from app.leitor_ocr import contas_fundos_db

    db_path = tmp_path / "Contas_e_Fundos.db"
    monkeypatch.setattr(contas_fundos_db, "contas_fundos_db_path", lambda: db_path)
    contas_fundos_db.save_grupos_saldo(
        "boleto.pdf",
        {
            "fundo_de_benfeitorias": {
                "texto": "FUNDO DE BENFEITORIAS",
                "valor": "1.270,15",
                "linha": "FUNDO DE BENFEITORIAS 1.270,15",
            }
        },
    )
    contas_fundos_db.apply_purchase_movement(10, "fundo_de_benfeitorias", "100.00")

    result = contas_fundos_db.set_manual_fund_balance(
        "fundo_de_benfeitorias",
        "1.300,00",
        "admin@test.com",
    )

    assert result["updated"] is True
    assert contas_fundos_db.latest_saldos_fundos()["fundo_de_benfeitorias"] == "1.300,00"
    rows = contas_fundos_db.list_saldos_fundos_atualizados()
    assert rows[0]["arquivo_origem"] == "ajuste_manual"
    assert rows[0]["texto_reconhecido"] == "AJUSTE MANUAL DE SALDO"


def test_leitor_ocr_api(auth):
    pdf = make_pdf("TOTAL A PAGAR 688,31\nSALDO FINAL 576.934,70")
    r = auth.post(
        "/leitor-ocr/api/analisar",
        data={"documento": (BytesIO(pdf), "boleto.pdf")},
        content_type="multipart/form-data",
    )
    assert r.status_code == 200
    data = r.get_json()
    assert "SALDO FINAL" in data["text"]
    assert data["highlights"]["SALDO FINAL"]
    assert data["saldo_final_texto"] == "SALDO FINAL"
    assert data["saldo_final_valor"] == "576.934,70"


def test_leitor_ocr_image_uses_tesseract(monkeypatch):
    from app.leitor_ocr import service

    image = Image.new("RGB", (640, 360), "white")
    buffer = BytesIO()
    image.save(buffer, format="JPEG")

    monkeypatch.setattr(service, "ocr_pil_image", lambda img: "Foto smartphone\nSALDO FINAL 10,00")
    result = analyze_document(buffer.getvalue(), "foto.jpg")
    assert result.extraction_method == "ocr_tesseract"
    assert "SALDO FINAL" in result.text
    assert result.saldo_final_valor == "10,00"


def test_openai_improves_text_when_requested(monkeypatch):
    from app.leitor_ocr import service
    from app.leitor_ocr.openai_verifier import OpenAITextReview

    pdf = make_pdf("S4LDO FIN4L 576.934,70")

    def fake_improve(text, image_jpeg=None):
        return OpenAITextReview(
            texto_corrigido="SALDO FINAL 576.934,70",
            observacoes=["Corrigido S4LDO para SALDO."],
            confianca=0.91,
        ), "modelo-teste", ""

    monkeypatch.setattr(service, "improve_ocr_text_with_openai", fake_improve)
    result = analyze_document(pdf, "boleto.pdf", improve_with_ai=True)
    assert result.enhanced_text == "SALDO FINAL 576.934,70"
    assert result.ai_model == "modelo-teste"
    assert result.ai_confidence == 91
    assert result.saldo_final_valor == "576.934,70"


def test_find_key_terms():
    highlights = find_key_terms("linha qualquer\nSALDO FINAL 10,00\nVencimento 15/07/2026")
    assert highlights["SALDO FINAL"] == ["SALDO FINAL 10,00"]
    assert highlights["VENCIMENTO"] == ["Vencimento 15/07/2026"]


def test_extract_saldo_final_uses_last_value_on_line():
    result = extract_saldo_final("SALDO FINAL 563.263,21 726.682,87 (713.011,38) 576.934,70")
    assert result["texto"] == "SALDO FINAL"
    assert result["valor"] == "576.934,70"


def test_extract_grupos_saldo_expected_values():
    text = "\n".join([
        "ORDINÁRIO 39.097,43 249.239,91 249.543,54 38.793,80",
        "FUNDO DE RESERVA LEGAL 417.324,11 18.272,05 7.600,75 427.995,41",
        "FUNDO DE SALÃO DE FESTAS 27.491,59 1.984,00 4.329,15 25.146,44",
        "FUNDO DE BENFEITORIAS 1.214,80 55,35 0,00 1.270,15",
        "FUNDO EXTRA - SEGURANÇA (28.043,44) 306,64 0,00 (27.736,80)",
        "FUNDO MINI MERCADO 28.507,87 0,00 0,00 28.507,87",
        "FUNDO DE EVENTOS 14.500,00 1.000,00 0,00 15.500,00",
        "FUNDO DE MANUTENÇÃO 61.335,07 4.218,41 0,00 65.553,48",
        "FUNDO DE ENXOVAL 102,24 0,00 0,00 102,24",
        "FUNDO IPTU 1.259,94 68,57 0,00 1.328,51",
        "FUNDO DE INADIMPLÊNCIA 30,87 0,00 0,00 30,87",
    ])
    groups = extract_grupos_saldo(text)
    expected = {
        "ordinario": "38.793,80",
        "fundo_de_reserva_legal": "427.995,41",
        "fundo_de_salao_de_festas": "25.146,44",
        "fundo_de_benfeitorias": "1.270,15",
        "fundo_extra_seguranca": "27.736,80",
        "fundo_mini_mercado": "28.507,87",
        "fundo_de_eventos": "15.500,00",
        "fundo_de_manutencao": "65.553,48",
        "fundo_de_enxoval": "102,24",
        "fundo_iptu": "1.328,51",
        "fundo_de_inadimplencia": "30,87",
    }
    assert {key: item["valor"] for key, item in groups.items()} == expected


def test_load_recognition_targets_from_csv(tmp_path):
    csv_path = tmp_path / "variaveis.csv"
    csv_path.write_text(
        "variavel,texto_reconhecido,tipo,min_valores,ativo\n"
        "saldo_final,SALDO FINAL,contains,1,1\n"
        "Fundo Teste,FUNDO TESTE,startswith,2,1\n"
        "ignorado,NAO USAR,startswith,2,0\n",
        encoding="utf-8",
    )
    targets = load_recognition_targets(csv_path)
    assert [target.variable for target in targets] == ["saldo_final", "fundo_teste"]
    assert targets[1].label == "FUNDO TESTE"


def test_extract_configured_variables_from_csv_targets(tmp_path):
    csv_path = tmp_path / "variaveis.csv"
    csv_path.write_text(
        "variavel,texto_reconhecido,tipo,min_valores,ativo\n"
        "saldo_final,SALDO FINAL,contains,1,1\n"
        "fundo_teste,FUNDO TESTE,startswith,2,1\n",
        encoding="utf-8",
    )
    targets = load_recognition_targets(csv_path)
    variables = extract_configured_variables(
        "SALDO FINAL 100,00\nFUNDO TESTE 10,00 20,00",
        targets,
    )
    assert variables["saldo_final"]["valor"] == "100,00"
    assert variables["fundo_teste"]["valor"] == "20,00"


def test_upload_recognition_config_csv(auth):
    config_path = Path("leitor_ocr_variaveis.csv")
    original = config_path.read_bytes() if config_path.exists() else None
    csv_data = (
        b"variavel,texto_reconhecido,tipo,min_valores,ativo\n"
        b"saldo_final,SALDO FINAL,contains,1,1\n"
        b"customizado,FUNDO CUSTOMIZADO,startswith,2,1\n"
    )
    try:
        r = auth.post(
            "/leitor-ocr/configuracao",
            data={"config_csv": (BytesIO(csv_data), "leitor_ocr_variaveis.csv")},
            content_type="multipart/form-data",
        )
        assert r.status_code == 200
        assert b"CSV atualizado" in r.data
        assert b"customizado" in r.data
    finally:
        if original is None:
            config_path.unlink(missing_ok=True)
        else:
            config_path.write_bytes(original)


def test_real_boleto_extracts_saldo_final_value():
    path = Path("tests/07 - boleto_5180279-Jul2026.pdf")
    if not path.exists():
        return
    result = analyze_document(path.read_bytes(), path.name)
    assert result.saldo_final_texto == "SALDO FINAL"
    assert result.saldo_final_valor == "576.934,70"
    expected = {
        "ordinario": "38.793,80",
        "fundo_de_reserva_legal": "427.995,41",
        "fundo_de_salao_de_festas": "25.146,44",
        "fundo_de_benfeitorias": "1.270,15",
        "fundo_extra_seguranca": "27.736,80",
        "fundo_mini_mercado": "28.507,87",
        "fundo_de_eventos": "15.500,00",
        "fundo_de_manutencao": "65.553,48",
        "fundo_de_enxoval": "102,24",
        "fundo_iptu": "1.328,51",
        "fundo_de_inadimplencia": "30,87",
    }
    assert {key: item["valor"] for key, item in result.grupos_saldo.items()} == expected
    assert result.variaveis_reconhecidas["fundo_de_reserva_legal_valor"] == "427.995,41"
