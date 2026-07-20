# SindCON_ERP

Plataforma comercial, modular e responsiva para gestão operacional e manutenção de condomínios.

## Principais recursos

- Multiusuário e multi-condomínio;
- autenticação por perfil;
- cadastro de locais, equipamentos e fornecedores;
- ordens de serviço com prioridade, status, responsável, fotos e histórico;
- comentários e trilha de auditoria;
- agenda de manutenções preventivas;
- Kanban com Drag and Drop;
- Animated Bottom Tab Bar global inspirado em CSS Transitions;
- barra inferior responsiva com perspectiva CSS, `rotateX` e `rotateY`;
- botao GPS com latitude, longitude e precisao via Geolocation API;
- modo standalone do Kanban com LocalStorage;
- API REST documentada em `/api/docs`;
- rota publica de verificacao `GET /api/health`;
- tokens de API para integracoes server-to-server;
- eventos de automacao e webhooks assinados;
- relatórios PDF e Excel;
- banco SQLite, PostgreSQL ou MySQL;
- migrations com Flask-Migrate/Alembic;
- dados de demonstração;
- Docker e Docker Compose;
- testes automatizados;
- interface responsiva inspirada no fluxo mobile apresentado nas referências visuais.

## Perfis

- `superadmin`: visão total da plataforma;
- `sindico`: gestão do condomínio;
- `zelador`: execução operacional;
- `tecnico`: atendimento de ordens de serviço;
- `conselho`: consulta e relatórios;
- `morador`: abertura e acompanhamento de solicitações.

## Execução rápida

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # Linux/macOS

flask --app app.py db upgrade
flask --app app.py seed
python app.py
```

Acesse: `http://localhost:5000`

Usuários de demonstração:

| Perfil | E-mail | Senha |
|---|---|---|
| Síndico | sindico@demo.com | Demo@123 |
| Zelador | zelador@demo.com | Demo@123 |
| Técnico | tecnico@demo.com | Demo@123 |
| Conselho | conselho@demo.com | Demo@123 |

## Docker

```bash
docker compose up --build
```

O serviço web ficará disponível em `http://localhost:5000`.

## API REST

- Health check publico: `GET /api/health`
- Swagger/OpenAPI: `/api/docs`
- Lista de OS: `GET /api/v1/work-orders`
- Criar OS: `POST /api/v1/work-orders`
- Alterar status: `PATCH /api/v1/work-orders/{id}/status`
- Kanban de manutenções: `GET /api/v1/maintenances/kanban`
- Colunas do Kanban: `GET /api/v1/maintenances/kanban/columns`
- Mover manutenção: `PATCH /api/v1/maintenances/{id}/move`
- Histórico de movimentos: `GET /api/v1/maintenances/{id}/movements`
- Locais: `GET /api/v1/locations`
- Equipamentos: `GET /api/v1/assets`
- Usuários: `GET|POST /api/v1/users`
- Unidades: `GET|POST /api/v1/units`
- Fornecedores: `GET|POST /api/v1/suppliers`
- Planos preventivos: `GET|POST /api/v1/preventive-plans`
- Ocorrências: `GET|POST /api/v1/incidents`
- Agenda: `GET|POST /api/v1/calendar-events`
- Tokens de API: `GET|POST /api/v1/api-tokens`
- Webhooks: `GET|POST /api/v1/webhooks`
- Eventos de automação: `GET|POST /api/v1/automation-events`

Exemplo de autenticacao por token:

```http
Authorization: Bearer amn_xxx
```

## Animated Bottom Tab Bar

O layout base do ERP usa uma barra inferior global inspirada no componente **Animated Bottom Tab Bar with CSS Transitions**:

- indicador fluido com CSS transitions e sibling combinators;
- estado ativo calculado no servidor e refletido por radios ocultos;
- SVGs internos nos itens principais da barra, sem depender de biblioteca externa para essa navegacao;
- CSS Custom Properties para tema e medidas;
- botao **GPS** no topo para solicitar latitude, longitude e precisao pelo navegador.

A geolocalizacao funciona em `localhost` e em ambientes HTTPS. O navegador sempre pedira permissao ao usuario.

## Cotação automática em Compras

O módulo `/operacoes/tarefas/compra` incorpora a biblioteca `scraperlib` para pesquisar cada título de compra antes de renderizar a tabela.

Arquivos principais:

- `scraperlib/core.py`
- `scraperlib/utils.py`
- `scraperlib/__init__.py`
- `app/scraper_profiles/site_profile.json`

A tela compara `Valor estimado` com a faixa encontrada pela busca:

- `✅ Dentro`: `minimum_price <= Valor estimado <= maximum_price`
- `⚠️ Fora`: fora da faixa encontrada

Também exibe o valor médio encontrado e um botão para abrir o link de referência. O timeout pode ser ajustado por `PURCHASE_SCRAPER_TIMEOUT`.

## Kanban standalone

Abra diretamente:

```text
standalone-kanban/index.html
```

Os dados ficam armazenados no navegador por LocalStorage.

## Testes

```bash
pytest -q
```

## Estrutura

Consulte `docs/ARQUITETURA.md`, `docs/REQUISITOS.md` e `docs/API.md`.


## Novos módulos do ERP

- Pendências;
- Ocorrências;
- Demandas administrativas;
- Compras;
- ativos e QR tokens;
- base de informações;
- fornecedores com SLA;
- agenda integrada;
- IA/visão computacional;
- automações preventivas;
- painel desktop comercial com menu lateral.

### Executar automações

```bash
flask --app app.py run-automations
```

### Despachar webhooks

```bash
flask --app app.py dispatch-webhooks --limit 50
```

### Analisar imagem com IA local

Autenticado no sistema, envie `multipart/form-data` para:

```text
POST /ia/analisar-imagem
campo: image
```

## Administracao, seguranca e LGPD

A area `/admin/` fica disponivel para usuarios com perfil `superadmin` ou `sindico`.

Recursos principais:

- cadastro e edicao de usuarios;
- definicao de perfil de acesso;
- ativacao e bloqueio de usuarios;
- historico de login com sucesso e falha;
- auditoria de alteracoes de modulos;
- auditoria de cliques em botoes e links;
- exportacao CSV de auditoria com usuario, data, hora, acao, modulo, IP e registro afetado.

## Deploy no Render

O projeto esta preparado para deploy no Render com runtime Python nativo e PostgreSQL gerenciado.

Arquivos de apoio:

- `render.yaml`: Blueprint com Web Service, banco PostgreSQL, health check, migrations e criacao do admin.
- `.python-version`: fixa Python 3.12.7.
- `app.py`: entrada local principal.
- `config.py`: normaliza `DATABASE_URL` do Render para o driver `psycopg`.

### Comandos do Render

Build Command:

```bash
pip install -r requirements.txt
```

Pre-Deploy Command:

```bash
flask --app app.py db upgrade && flask --app app.py create-admin
```

Start Command:

```bash
gunicorn "app:create_app()" --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```

Health Check Path:

```text
/api/health
```

### Variaveis obrigatorias em producao

```text
SECRET_KEY=gerada pelo Render ou uma chave longa e secreta
DATABASE_URL=fornecida pelo Render Postgres
ADMIN_EMAIL=seu-email-de-admin
ADMIN_PASSWORD=sua-senha-forte
ADMIN_NAME=Administrador
CONDOMINIUM_NAME=Condominio Principal
APP_TIMEZONE=America/Sao_Paulo
FLASK_ENV=production
PYTHON_VERSION=3.12.7
```

Nao execute `flask --app app.py seed` em producao, pois esse comando recria o banco e insere dados de demonstracao.

### Observacao sobre fotos e uploads

O banco de dados fica persistente no Render Postgres. Ja os arquivos enviados para o filesystem local, como fotos de manutencao, exigem disco persistente pago ou armazenamento externo. Sem isso, arquivos em `instance/uploads` podem ser perdidos em redeploy, restart ou hibernacao do servico gratuito.
