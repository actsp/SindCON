# Modulo Leitor_OCR exportavel

Pacote modular extraido do SindCON_ERP para reutilizar o modulo `Leitor_OCR` em outro projeto Flask.

Inclui:

- leitura de PDF com texto embutido;
- OCR de PDFs digitalizados via PyMuPDF + Tesseract;
- OCR de imagens/fotos de smartphone via Tesseract;
- pre-processamento de imagem com OpenCV;
- melhoria opcional do texto com OpenAI;
- reconhecimento de `SALDO FINAL`;
- reconhecimento de grupos de saldo configurados por CSV;
- salvamento em `Contas_e_Fundos.db`;
- deduplicacao de grupos ja salvos;
- API JSON para analise OCR;
- tela standalone em Bootstrap.

## Estrutura

```text
Leitor_OCR_Module_Export/
├── leitor_ocr_module/
│   ├── __init__.py
│   ├── contas_fundos_db.py
│   ├── openai_verifier.py
│   ├── routes.py
│   └── service.py
├── templates/
│   └── leitor_ocr/index.html
├── static/
│   └── css/leitor_ocr.css
├── examples/
│   └── flask_integration.py
├── docs/
│   └── TESSERACT_OPENAI.md
├── leitor_ocr_variaveis.example.csv
└── requirements-leitor-ocr.txt
```

## Dependencias Python

```powershell
pip install -r requirements-leitor-ocr.txt
```

## Integracao rapida

Copie `leitor_ocr_module`, `templates/leitor_ocr`, `static` e `leitor_ocr_variaveis.example.csv` para o projeto destino.

Renomeie o CSV de exemplo:

```powershell
Copy-Item leitor_ocr_variaveis.example.csv leitor_ocr_variaveis.csv
```

Exemplo Flask:

```python
from pathlib import Path
from flask import Flask
from leitor_ocr_module import create_leitor_ocr_blueprint

def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"

    project_root = Path(__file__).resolve().parent
    app.config["LEITOR_OCR_PROJECT_ROOT"] = str(project_root)
    app.config["LEITOR_OCR_CONFIG_PATH"] = str(project_root / "leitor_ocr_variaveis.csv")
    app.config["CONTAS_FUNDOS_DB_PATH"] = str(project_root / "instance" / "Contas_e_Fundos.db")
    app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

    app.register_blueprint(create_leitor_ocr_blueprint(), url_prefix="/leitor-ocr")
    return app
```

Depois acesse:

```text
http://localhost:5000/leitor-ocr/
```

## Integracao com Flask-Login

```python
from flask_login import login_required

app.register_blueprint(
    create_leitor_ocr_blueprint(login_required_decorator=login_required),
    url_prefix="/leitor-ocr",
)
```

## Configuracoes

```python
app.config["LEITOR_OCR_PROJECT_ROOT"] = "C:/caminho/do/projeto"
app.config["LEITOR_OCR_CONFIG_PATH"] = "C:/caminho/do/projeto/leitor_ocr_variaveis.csv"
app.config["CONTAS_FUNDOS_DB_PATH"] = "C:/caminho/do/projeto/instance/Contas_e_Fundos.db"
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024
```

## CSV de variaveis

Arquivo:

```text
leitor_ocr_variaveis.csv
```

Colunas:

| Coluna | Uso |
|---|---|
| `variavel` | nome tecnico gerado para o projeto |
| `texto_reconhecido` | texto que o OCR deve procurar |
| `tipo` | `startswith` ou `contains` |
| `min_valores` | quantidade minima de valores monetarios na linha |
| `ativo` | `1` ativo, `0` inativo |

Exemplo:

```csv
variavel,texto_reconhecido,tipo,min_valores,ativo
saldo_final,SALDO FINAL,contains,1,1
fundo_de_benfeitorias,FUNDO DE BENFEITORIAS,startswith,2,1
```

## Base Contas_e_Fundos.db

O modulo salva os grupos reconhecidos em SQLite:

```text
instance/Contas_e_Fundos.db
```

Tabela principal:

```text
contas_e_fundos
```

Campos:

- `arquivo_origem`
- `variavel`
- `texto_reconhecido`
- `valor_reconhecido`
- `linha_origem`
- `criado_em`

O modulo tambem cria `compras_fundos_movimentos`, usada quando o projeto destino quiser descontar compras do saldo de fundos.

## Rotas

```text
GET  /leitor-ocr/
POST /leitor-ocr/
POST /leitor-ocr/configuracao
POST /leitor-ocr/api/analisar
```

## API

Campo multipart:

```text
documento
```

Opcional:

```text
melhorar_openai=1
```

Exemplo PowerShell:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:5000/leitor-ocr/api/analisar" `
  -Form @{ documento = Get-Item ".\boleto.pdf" }
```

## Tesseract e OpenAI

Veja:

```text
docs/TESSERACT_OPENAI.md
```

Resumo:

```powershell
setx TESSERACT_CMD "C:\Program Files\Tesseract-OCR\tesseract.exe"
setx TESSDATA_PREFIX "C:\Program Files\Tesseract-OCR\tessdata"
setx OPENAI_API_KEY "cole-sua-chave-aqui"
```

## Producao

Para Docker/Render/Linux, instale:

```dockerfile
apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por
```

Use storage persistente para `Contas_e_Fundos.db` se o deploy tiver filesystem efemero.
