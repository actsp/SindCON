# Modulo Compras exportavel

Pacote modular extraido do SindCON_ERP para reutilizar o modulo `Compras` em outro projeto Flask.

Inclui:

- CRUD essencial de compras;
- tabela de compras com status, prioridade, valor estimado e link de cotacao;
- Kanban de compras por status;
- API para mover cards do Kanban;
- checkbox para marcar/desmarcar item como comprado;
- reversao de saldo ao desfazer compra ou excluir item comprado;
- classificacao opcional por fundo;
- scraping/cotacao no Buscape via perfil JSON.

## Estrutura

```text
Compras_Module_Export/
├── purchase_module/
│   ├── __init__.py
│   ├── balances.py
│   ├── buscape_profile.json
│   ├── fund_classifier.py
│   ├── models.py
│   ├── quotes.py
│   ├── routes.py
│   ├── scraper.py
│   └── services.py
├── static/
│   ├── css/purchases.css
│   └── js/purchases.js
├── templates/
│   └── purchases/index.html
├── examples/
│   └── flask_integration.py
├── migrations/
│   └── README.md
└── requirements-compras.txt
```

## Dependencias

```powershell
pip install -r requirements-compras.txt
```

## Integracao rapida

Copie `purchase_module`, `templates/purchases` e `static` para o projeto destino.

Exemplo:

```python
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from purchase_module import create_purchase_blueprint

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    app.secret_key = "troque-esta-chave"
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///compras.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["PURCHASE_SCRAPER_TIMEOUT"] = 8

    db.init_app(app)
    app.register_blueprint(create_purchase_blueprint(db=db), url_prefix="/compras")

    with app.app_context():
        db.create_all()

    return app
```

Depois acesse:

```text
http://localhost:5000/compras/
```

## Integracao com Flask-Login

```python
from flask_login import login_required, current_user

app.register_blueprint(
    create_purchase_blueprint(
        db=db,
        login_required_decorator=login_required,
        condominium_id_getter=lambda: current_user.condominium_id,
        user_label_getter=lambda: current_user.email,
    ),
    url_prefix="/compras",
)
```

## Buscape

O scraping usa:

- `purchase_module/scraper.py`
- `purchase_module/buscape_profile.json`
- `purchase_module/quotes.py`

O arquivo `buscape_profile.json` concentra URL, headers, seletores HTML, campos JSON e filtros contra acessorios.

## Kanban

Status iniciais:

- `aberta`
- `solicitado`
- `em_cotacao`
- `aprovado`
- `em_andamento`
- `comprado`
- `concluida`

O Kanban usa a API:

```text
POST /compras/api/<id>/kanban
```

Corpo JSON:

```json
{
  "status": "em_andamento",
  "kanban_position": 0
}
```

## Saldos e fundos

Por padrao, o modulo inclui uma base SQLite simples `Contas_e_Fundos.db` para saldos de fundos e movimentos de compras.

Funcoes principais:

- `latest_saldos_fundos`
- `apply_purchase_movement`
- `revert_purchase_movement`
- `set_manual_fund_balance`

Voce pode substituir `purchase_module/balances.py` por um repository proprio se o projeto destino ja tiver banco financeiro.

## Migracao

Com Flask-Migrate:

```powershell
flask --app app.py db migrate -m "purchase module"
flask --app app.py db upgrade
```
