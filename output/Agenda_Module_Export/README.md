# Modulo Agenda exportavel

Este pacote contem uma versao modular do modulo `Agenda` do SindCON_ERP para ser reutilizada em outro projeto Flask.

## Conteudo

```text
Agenda_Module_Export/
├── agenda_module/
│   ├── __init__.py
│   ├── google_calendar_link.py
│   ├── models.py
│   ├── routes.py
│   └── services.py
├── static/
│   └── css/
│       └── agenda.css
├── templates/
│   └── agenda/
│       └── index.html
├── examples/
│   └── flask_integration.py
├── migrations/
│   └── README.md
└── requirements-agenda.txt
```

## Dependencias

O modulo foi pensado para projetos Flask com:

- Flask
- Flask-SQLAlchemy
- Flask-Migrate/Alembic, recomendado
- Flask-Login, opcional, se quiser proteger a agenda por usuario logado

Instale:

```powershell
pip install -r requirements-agenda.txt
```

## Integracao rapida

Copie as pastas `agenda_module`, `templates/agenda` e `static/css/agenda.css` para o seu projeto.

No seu `app.py` ou factory Flask:

```python
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from agenda_module import create_agenda_blueprint
from agenda_module.models import AgendaEvent

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///agenda.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.secret_key = "troque-esta-chave"

    db.init_app(app)

    agenda_bp = create_agenda_blueprint(db=db, login_required_decorator=None)
    app.register_blueprint(agenda_bp, url_prefix="/agenda")

    with app.app_context():
        db.create_all()

    return app
```

Depois acesse:

```text
http://localhost:5000/agenda/
```

## Integracao em projeto com Flask-Login

Se seu projeto usa `Flask-Login`, passe o decorador `login_required`:

```python
from flask_login import login_required

agenda_bp = create_agenda_blueprint(
    db=db,
    login_required_decorator=login_required,
    condominium_id_getter=lambda: current_user.condominium_id,
)
app.register_blueprint(agenda_bp, url_prefix="/agenda")
```

## O que o modulo faz

- Lista eventos por mes;
- exibe calendario mensal visual;
- cadastra eventos com titulo, tipo, inicio, termino, local e descricao;
- agrupa eventos por data;
- gera link publico para Google Agenda pelo botao `Google Link`;
- usa timezone `America/Sao_Paulo` por padrao;
- mantem baixo acoplamento com o projeto principal.

## Modelo de dados

O model principal e `AgendaEvent`.

Campos:

- `id`
- `condominium_id`
- `title`
- `event_type`
- `start_at`
- `end_at`
- `location`
- `description`
- `created_at`
- `updated_at`

Se o projeto destino ja tiver outro model de eventos, voce pode adaptar `agenda_module/routes.py` para usar o model existente.

## Migracoes

Para projeto com Flask-Migrate:

```powershell
flask --app app.py db migrate -m "agenda module"
flask --app app.py db upgrade
```

## Observacao

Este pacote nao depende diretamente do SindCON_ERP. Ele foi extraido em formato modular para facilitar exportacao.
