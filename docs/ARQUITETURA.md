# Arquitetura

A aplicacao adota Application Factory, Blueprints e separacao por responsabilidade:

- `auth`: autenticacao;
- `main`: dashboard operacional;
- `maintenance`: ordens de servico e Kanban;
- `operations`: pendencias, compras, ocorrencias, agenda, fornecedores, ativos e base de conhecimento;
- `reports`: exportacoes PDF e Excel;
- `api`: endpoints REST/OpenAPI;
- `automation`: geracao de OS preventivas, eventos e despacho de webhooks;
- `ai`: triagem local de imagens com OpenCV;
- `models.py`: dominio e persistencia;
- `forms.py`: validacao server-side.

## Multi-condominio

Entidades operacionais possuem `condominium_id`. As consultas de interface e API sao filtradas pelo condominio do usuario autenticado ou do token de API.

## Seguranca

- senhas com hash Werkzeug;
- CSRF nos formularios HTML;
- API REST isenta de CSRF e protegida por sessao ou Bearer token;
- tokens de API armazenados por hash;
- assinatura HMAC opcional para webhooks;
- upload com extensao permitida e nome aleatorio;
- limite de tamanho de upload;
- isolamento por condominio;
- ORM para reduzir risco de SQL injection.

## Automacao e integracoes

O produto registra acontecimentos importantes em `automation_events`. Esses eventos podem ser consultados pela API ou enviados para webhooks cadastrados em `webhook_subscriptions`.

Fluxo recomendado:

1. criar um token em `/api/v1/api-tokens`;
2. cadastrar um webhook em `/api/v1/webhooks`;
3. executar `flask --app app.py run-automations` para rotinas preventivas;
4. executar `flask --app app.py dispatch-webhooks` em um scheduler externo.

Esse desenho facilita integrar o ERP com filas, mensageria, n8n, Make, Zapier, bots de atendimento, portais de moradores e sistemas financeiros.

## Bancos

A URL e definida por `DATABASE_URL`:

- SQLite local oficial: `sqlite:///instance/sindcon.db`

Nomes antigos de banco local nao devem mais ser usados. A base local do projeto atual deve permanecer como `sindcon.db`.
- PostgreSQL: `postgresql+psycopg://user:pass@host/db`
- MySQL: `mysql+pymysql://user:pass@host/db`
