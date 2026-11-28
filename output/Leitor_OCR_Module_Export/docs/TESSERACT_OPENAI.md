# Tesseract e OpenAI

## Windows PowerShell

Instale o Tesseract OCR para Windows. Um instalador comum e mantido pela comunidade fica em:

```text
https://github.com/UB-Mannheim/tesseract/wiki
```

Instale tambem o idioma portugues (`por`).

Depois configure:

```powershell
setx TESSERACT_CMD "C:\Program Files\Tesseract-OCR\tesseract.exe"
setx TESSDATA_PREFIX "C:\Program Files\Tesseract-OCR\tessdata"
```

Feche e abra o PowerShell novamente.

Teste:

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
```

O retorno deve listar `por` e `eng`.

## OpenAI API Key

Para habilitar a melhoria de texto com OpenAI:

```powershell
$env:OPENAI_API_KEY="cole-sua-chave-aqui"
$env:OPENAI_MODEL="gpt-5.4-mini"
```

Para gravar no ambiente do usuario:

```powershell
setx OPENAI_API_KEY "cole-sua-chave-aqui"
setx OPENAI_MODEL "gpt-5.4-mini"
```

Feche e abra o terminal novamente depois do `setx`.

## Docker Debian/Ubuntu

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*

ENV TESSERACT_CMD=/usr/bin/tesseract
```
