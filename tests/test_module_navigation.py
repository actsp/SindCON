def test_dashboard_links_documents_and_ocr(auth):
    response = auth.get("/")

    assert response.status_code == 200
    assert b'href="/documentos/"' in response.data
    assert b'href="/leitor-ocr/"' in response.data
    assert b"Documentos" in response.data
    assert b"Leitor_OCR" in response.data


def test_documents_and_ocr_pages_are_active(auth):
    documents_response = auth.get("/documentos/")
    ocr_response = auth.get("/leitor-ocr/")

    assert documents_response.status_code == 200
    assert b"Documentos" in documents_response.data
    assert ocr_response.status_code == 200
    assert b"Leitor_OCR" in ocr_response.data
