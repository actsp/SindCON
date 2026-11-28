# Modulo Manutencoes Kanban exportavel

Pacote modular extraido do SindCON_ERP com foco no fluxo Kanban de manutencoes.

## Funcionalidades

- CRUD essencial de ordens de manutencao;
- visualizacao alternavel entre tabela e Kanban;
- seis colunas configuradas por status;
- arrastar e soltar cards entre colunas e dentro da mesma coluna;
- ordenacao por `kanban_position`;
- controle otimista de concorrencia pelo atributo `version`;
- erro HTTP `409` para movimento feito com versao desatualizada;
- timestamps automaticos de inicio e conclusao;
- historico de movimentos;
- API JSON do quadro, colunas, movimentacao e historico;
- suporte opcional a Flask-Login e separacao por condominio.

## Estrutura

```text
Manutencoes_Kanban_Module_Export/
├── maintenance_kanban_module/
│   ├── __init__.py
│   ├── models.py
│   ├── routes.py
│   └── service.py
├── templates/maintenance/
│   ├── _fields.html
│   └── index.html
├── static/
│   ├── css/maintenance.css
│   └── js/
│       ├── kanban.js
│       └── maintenance_view.js
├── examples/flask_integration.py
├── tests/test_kanban.py
├── migrations/README.md
└── requirements-manutencoes.txt
```

## Instalacao

```powershell
pip install -r requirements-manutencoes.txt
```

## Integracao Flask

```python
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from maintenance_kanban_module import create_maintenance_blueprint

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///manutencoes.db"
    db.init_app(app)
    app.register_blueprint(
        create_maintenance_blueprint(db=db),
        url_prefix="/manutencoes",
    )
    with app.app_context():
        db.create_all()
    return app
```

Acesse:

```text
http://localhost:5000/manutencoes/
```

## Flask-Login e multi-condominio

```python
from flask_login import current_user, login_required

app.register_blueprint(
    create_maintenance_blueprint(
        db=db,
        login_required_decorator=login_required,
        condominium_id_getter=lambda: current_user.condominium_id,
        user_id_getter=lambda: current_user.id,
    ),
    url_prefix="/manutencoes",
)
```

## Colunas do Kanban

- `aberta`
- `em_andamento`
- `aguardando_terceiro`
- `em_aprovacao`
- `concluida`
- `cancelada`

As colunas ficam em `maintenance_kanban_module/service.py` na constante `MAINTENANCE_COLUMNS`.

## API

```text
GET   /manutencoes/api/columns
GET   /manutencoes/api/board
PATCH /manutencoes/api/<id>/move
GET   /manutencoes/api/<id>/movements
```

Exemplo de movimento:

```json
{
  "status": "em_andamento",
  "kanban_column_id": "em_andamento",
  "kanban_position": 0,
  "version": 1
}
```

O retorno inclui a nova `version`. O JavaScript grava essa versao no card para o proximo movimento.

## Testes

Na raiz do pacote:

```powershell
pytest -q
```

O teste cobre cadastro, movimento, incremento de versao, conflito `409` e historico.

## Migracao

```powershell
flask --app app.py db migrate -m "maintenance kanban module"
flask --app app.py db upgrade
```

## Adaptacao ao projeto destino

O model foi mantido autocontido para facilitar a importacao. Se o projeto destino ja possuir `WorkOrder`, substitua `make_maintenance_models()` por um adapter/repository que exponha os mesmos campos usados pelo service. A regra de movimentacao em `service.py` nao depende de formularios ou templates.
