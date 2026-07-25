# API REST e automacoes

A documentacao interativa e publicada em `/api/docs`.

A API aceita dois modos de autenticacao:

- sessao web autenticada pelo Flask-Login;
- token comercial com `Authorization: Bearer <token>`.

Tokens sao criados em `POST /api/v1/api-tokens`. O valor bruto do token e exibido somente na resposta de criacao; no banco fica apenas o hash.

## Recursos operacionais

```http
GET    /api/v1/users
POST   /api/v1/users
GET    /api/v1/units
POST   /api/v1/units
GET    /api/v1/locations
POST   /api/v1/locations
GET    /api/v1/suppliers
POST   /api/v1/suppliers
GET    /api/v1/assets
POST   /api/v1/assets
GET    /api/v1/assets/{id}
PATCH  /api/v1/assets/{id}
```

## Manutencao

```http
GET    /api/v1/work-orders
POST   /api/v1/work-orders
GET    /api/v1/work-orders/{id}
PATCH  /api/v1/work-orders/{id}
PATCH  /api/v1/work-orders/{id}/status
GET    /api/v1/maintenances/kanban
GET    /api/v1/maintenances/kanban/columns
PATCH  /api/v1/maintenances/{id}/move
GET    /api/v1/maintenances/{id}/movements
GET    /api/v1/preventive-plans
POST   /api/v1/preventive-plans
```

Filtros suportados:

```http
GET /api/v1/work-orders?status=em_andamento
GET /api/v1/work-orders?priority=critica
```

Status padrao de manutencao:

```text
aberta
em_andamento
aguardando_terceiro
concluida
```

Movimentacao Kanban:

```http
PATCH /api/v1/maintenances/12/move
Content-Type: application/json

{
  "status": "em_andamento",
  "kanban_column_id": "em_andamento",
  "kanban_position": 0,
  "version": 1
}
```

A movimentacao atualiza `status`, `kanban_column_id`, `kanban_position`, incrementa `version`, preenche `started_at` ao entrar em `em_andamento`, preenche `completed_at` ao entrar em `concluida` e registra historico em `maintenance_movements`.

## Operacao condominial

```http
GET    /api/v1/tasks
POST   /api/v1/tasks
GET    /api/v1/tasks?module=compra
GET    /api/v1/incidents
POST   /api/v1/incidents
GET    /api/v1/knowledge-base
POST   /api/v1/knowledge-base
GET    /api/v1/calendar-events
POST   /api/v1/calendar-events
```

## Integracoes e automacao

```http
GET    /api/v1/api-tokens
POST   /api/v1/api-tokens
GET    /api/v1/webhooks
POST   /api/v1/webhooks
GET    /api/v1/automation-events
POST   /api/v1/automation-events
```

Eventos internos sao gravados em `automation_events` quando a API cria ou altera entidades relevantes. Isso permite integrar o ERP com n8n, Make, Zapier, ERPs externos, CRMs, bots de WhatsApp ou rotinas proprietarias sem acoplar automacoes diretamente as tabelas de negocio.

Exemplo de token:

```http
POST /api/v1/api-tokens
Content-Type: application/json

{"name":"n8n producao","scopes":["work_orders:write","events:read"]}
```

Exemplo de chamada autenticada:

```http
GET /api/v1/work-orders?status=aberta
Authorization: Bearer amn_xxx
```

Exemplo de webhook:

```http
POST /api/v1/webhooks
Content-Type: application/json

{
  "name": "n8n manutencao",
  "target_url": "https://n8n.example.com/webhook/sindcon",
  "events": ["work_order.created", "work_order.status_changed"],
  "secret": "segredo-compartilhado"
}
```

Para despachar eventos pendentes:

```bash
flask --app app.py dispatch-webhooks --limit 50
```

Quando um webhook possui `secret`, o ERP envia o cabecalho `X-SindCON-Signature` no formato `sha256=<hmac>`.

