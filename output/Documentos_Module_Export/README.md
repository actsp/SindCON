# Modulo Documentos exportavel

Pacote modular extraido do SindCON_ERP para reutilizar o modulo `Documentos` em outro projeto Flask.

Inclui:

- upload de PDFs, imagens, textos, planilhas e documentos Office;
- indexacao de pasta local com varredura de subpastas;
- armazenamento local configuravel;
- geracao de miniaturas para imagens e placeholder para outros documentos;
- deduplicacao por SHA-256;
- ID de rastreabilidade editavel;
- metadados de descricao, localizacao e TAGs;
- indice de TAGs com peso SEO;
- API JSON para documentos e TAGs;
- visualizacao, download, reindexacao e exclusao.

## Estrutura

```text
Documentos_Module_Export/
├── documents_module/
│   ├── __init__.py
│   ├── models.py
│   ├── routes.py
│   └── service.py
├── static/
│   └── css/documents.css
├── templates/
│   └── documents/
│       ├── _messages.html
│       ├── detail.html
│       ├── index.html
│       ├── scan.html
│       ├── tags.html
│       └── upload.html
├── examples/
│   └── flask_integration.py
├── migrations/
│   └── README.md
└── requirements-documentos.txt
```

## Dependencias

```powershell
pip install -r requirements-documentos.txt
```

## Integracao rapida

Copie `documents_module`, `templates/documents` e `static` para o projeto destino.

Exemplo:

```python
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from documents_module import create_documents_blueprint

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///documentos.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["DOCUMENTS_STORAGE_FOLDER"] = "instance/documentos"
    app.config["DOCUMENTS_THUMBNAIL_FOLDER"] = "instance/documentos_thumbs"

    db.init_app(app)
    app.register_blueprint(create_documents_blueprint(db=db), url_prefix="/documentos")

    with app.app_context():
        db.create_all()

    return app
```

Depois acesse:

```text
http://localhost:5000/documentos/
```

## Integracao com Flask-Login

```python
from flask_login import login_required, current_user

app.register_blueprint(
    create_documents_blueprint(
        db=db,
        login_required_decorator=login_required,
        condominium_id_getter=lambda: current_user.condominium_id,
        user_id_getter=lambda: current_user.id,
    ),
    url_prefix="/documentos",
)
```

## Configuracoes

```python
app.config["DOCUMENTS_STORAGE_FOLDER"] = "instance/documentos"
app.config["DOCUMENTS_THUMBNAIL_FOLDER"] = "instance/documentos_thumbs"
```

Em producao, evite depender apenas do disco efemero do servidor. Use disco persistente, volume Docker, S3, Supabase Storage, Azure Blob, Google Cloud Storage ou outro storage duravel.

## Rotas principais

```text
GET  /documentos/
GET  /documentos/upload
POST /documentos/upload
GET  /documentos/scan
POST /documentos/scan
GET  /documentos/tags
GET  /documentos/<id>
POST /documentos/<id>
POST /documentos/<id>/reindex
POST /documentos/<id>/delete
GET  /documentos/<id>/view
GET  /documentos/<id>/download
GET  /documentos/api
GET  /documentos/api/tags
```

## Busca e API

Exemplos:

```text
GET /documentos/api
GET /documentos/api?q=contrato
GET /documentos/api?tag=fiscal
GET /documentos/api?tipo=pdf
GET /documentos/api/tags
```

## TAG SEO

As TAGs podem ser separadas por virgula, ponto e virgula ou quebra de linha.

O modulo calcula:

- quantidade de documentos por TAG;
- peso SEO de 1 a 10 com base na frequencia;
- lista de documentos associados a cada TAG.

## Segurança

O pacote deixa autenticação e autorizacao desacopladas.

Para produção, recomenda-se:

- registrar o blueprint com `login_required`;
- usar CSRF com Flask-WTF nos formularios;
- limitar tamanho de upload com `MAX_CONTENT_LENGTH`;
- validar MIME real do arquivo quando o risco for maior;
- armazenar arquivos fora da pasta publica;
- usar HTTPS;
- registrar logs/auditoria de upload, download e exclusao.

Exemplo:

```python
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
```

## Migracao

Com Flask-Migrate:

```powershell
flask --app app.py db migrate -m "documents module"
flask --app app.py db upgrade
```

Em projeto simples, `db.create_all()` tambem funciona para teste local.
