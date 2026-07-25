# SindCON

Plataforma comercial, modular e responsiva para gestao operacional e manutencao de condominios.

## Principais recursos

- Multiusuario e multicondominio;
- autenticacao por perfil;
- cadastro de locais, equipamentos e fornecedores;
- ordens de servico com prioridade, status, responsavel, fotos e historico;
- comentarios e trilha de auditoria;
- agenda de manutencoes preventivas;
- Kanban com Drag and Drop;
- Animated Bottom Tab Bar global inspirado em CSS Transitions;
- barra inferior responsiva com perspectiva CSS, `rotateX` e `rotateY`;
- botao GPS com latitude, longitude e precisao via Geolocation API;
- modo standalone do Kanban com LocalStorage;
- API REST documentada em `/api/docs`;
- rota publica de verificacao `GET /api/health`;
- tokens de API para integracoes server-to-server;
- eventos de automacao e webhooks assinados;
- relatorios PDF e Excel;
- banco SQLite, PostgreSQL ou MySQL;
- migrations com Flask-Migrate/Alembic;
- dados de demonstracao;
- Docker e Docker Compose;
- producao via WSGI com Gunicorn;
- base PWA com `manifest.json` e `service-worker.js`;
- testes automatizados;
- interface responsiva inspirada no fluxo mobile apresentado nas referencias visuais.

## Perfis

- `superadmin`: visao total da plataforma;
- `sindico`: gestao do condominio;
- `zelador`: execucao operacional;
- `tecnico`: atendimento de ordens de servico;
- `conselho`: consulta e relatorios;
- `morador`: abertura e acompanhamento de solicitacoes.

## Versionamento

A versao atual do projeto fica em `VERSION` e o historico em `CHANGELOG.md`.

O endpoint `GET /api/health` retorna a versao ativa:

```json
{
  "status": "ok",
  "application": "SindCON",
  "version": "1.0.0"
}
```

Em producao, a variavel `APP_VERSION` pode sobrescrever o valor do arquivo `VERSION`.

## Estrutura do projeto

```text
SindCON/
|-- app/
|   |-- admin/                 # administracao, auditoria e usuarios
|   |-- ai/                    # IA e analise de imagem
|   |-- api/                   # API REST versionada
|   |-- auth/                  # autenticacao
|   |-- automation/            # automacoes preventivas e webhooks
|   |-- main/                  # dashboard
|   |-- maintenance/           # ordens de manutencao
|   |-- operations/            # modulos operacionais
|   |-- reports/               # relatorios
|   |-- static/
|   |   |-- css/
|   |   |-- icons/             # icones PWA 192 e 512
|   |   |-- img/
|   |   |-- js/
|   |   |-- manifest.json
|   |   `-- service-worker.js
|   |-- templates/
|   |-- __init__.py            # factory Flask
|   |-- cli.py                 # comandos Flask CLI
|   |-- models.py
|   `-- version.py
|-- docs/
|-- migrations/
|-- scraperlib/
|-- standalone-kanban/
|-- tests/
|-- app.py                     # entrada local
|-- wsgi.py                    # entrada WSGI de producao
|-- Dockerfile
|-- docker-compose.yml
|-- render.yaml
|-- requirements.txt
|-- VERSION
`-- CHANGELOG.md
```

## Execucao local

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

Banco SQLite local oficial:

```text
instance/sindcon.db
```

Nomes antigos de banco local nao devem mais ser usados. Caso exista algum arquivo antigo na pasta `instance/`, mantenha-o apenas como backup historico e use sempre `sindcon.db` para o desenvolvimento atual.

Usuarios de demonstracao:

| Perfil | E-mail | Senha |
|---|---|---|
| Sindico | sindico@demo.com | Demo@123 |
| Zelador | zelador@demo.com | Demo@123 |
| Tecnico | tecnico@demo.com | Demo@123 |
| Conselho | conselho@demo.com | Demo@123 |

## Producao WSGI com Gunicorn

A entrada WSGI de producao e `wsgi.py`.

Comando base:

```bash
flask --app wsgi.py db upgrade
flask --app wsgi.py create-admin
gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 2 --timeout 120
```

## Docker

```bash
docker compose up --build
```

O servico web ficara disponivel em `http://localhost:5000`.

O `Dockerfile` executa migrations, cria/atualiza o admin de forma idempotente e inicia o Gunicorn com `wsgi:app`.

Variaveis uteis:

```text
APP_VERSION=1.0.0
GUNICORN_WORKERS=2
GUNICORN_TIMEOUT=120
SECRET_KEY=troque-esta-chave
DATABASE_URL=postgresql+psycopg://sindcon:sindcon@db:5432/sindcon
ADMIN_EMAIL=admin@sindcon.local
ADMIN_PASSWORD=troque-esta-senha
ADMIN_NAME=Administrador
CONDOMINIUM_NAME=Condominio Principal
APP_TIMEZONE=America/Sao_Paulo
```

## API REST

- Health check publico: `GET /api/health`
- Swagger/OpenAPI: `/api/docs`
- Lista de OS: `GET /api/v1/work-orders`
- Criar OS: `POST /api/v1/work-orders`
- Alterar status: `PATCH /api/v1/work-orders/{id}/status`
- Kanban de manutencoes: `GET /api/v1/maintenances/kanban`
- Colunas do Kanban: `GET /api/v1/maintenances/kanban/columns`
- Mover manutencao: `PATCH /api/v1/maintenances/{id}/move`
- Historico de movimentos: `GET /api/v1/maintenances/{id}/movements`
- Locais: `GET /api/v1/locations`
- Equipamentos: `GET /api/v1/assets`
- Usuarios: `GET|POST /api/v1/users`
- Unidades: `GET|POST /api/v1/units`
- Fornecedores: `GET|POST /api/v1/suppliers`
- Planos preventivos: `GET|POST /api/v1/preventive-plans`
- Ocorrencias: `GET|POST /api/v1/incidents`
- Agenda: `GET|POST /api/v1/calendar-events`
- Tokens de API: `GET|POST /api/v1/api-tokens`
- Webhooks: `GET|POST /api/v1/webhooks`
- Eventos de automacao: `GET|POST /api/v1/automation-events`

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

## Cotacao automatica em Compras

O modulo `/operacoes/tarefas/compra` incorpora a biblioteca `scraperlib` para pesquisar cada titulo de compra antes de renderizar a tabela.

Arquivos principais:

- `scraperlib/core.py`
- `scraperlib/utils.py`
- `scraperlib/__init__.py`
- `app/scraper_profiles/site_profile.json`

A tela compara `Valor estimado` com a faixa encontrada pela busca:

- `Dentro`: `minimum_price <= Valor estimado <= maximum_price`
- `Fora`: fora da faixa encontrada.

Tambem exibe o valor medio encontrado e um botao para abrir o link de referencia. O timeout pode ser ajustado por `PURCHASE_SCRAPER_TIMEOUT`.

## PWA

A base PWA esta disponivel em:

- `GET /manifest.json`
- `GET /service-worker.js`

Arquivos principais:

- `app/static/manifest.json`
- `app/static/service-worker.js`
- `app/static/icons/icon-192.png`
- `app/static/icons/icon-512.png`

O service worker usa cache conservador para assets estaticos e evita cache indiscriminado de paginas autenticadas.

## Caminho futuro para APK

### Capacitor

1. Criar um frontend empacotavel ou apontar o build web existente para uma pasta publica.
2. Instalar Capacitor.
3. Configurar `capacitor.config.*` com `appId`, `appName` e `webDir`.
4. Adicionar Android com `npx cap add android`.
5. Gerar o APK/AAB pelo Android Studio ou Gradle.

### TWA

1. Publicar o SindCON em HTTPS.
2. Garantir manifesto PWA valido com icones 192 e 512.
3. Configurar Digital Asset Links no dominio.
4. Usar Bubblewrap ou Android Studio para gerar a Trusted Web Activity.

## Kanban standalone

Abra diretamente:

```text
standalone-kanban/index.html
```

Os dados ficam armazenados no navegador por LocalStorage.

## Testes

Antes de enviar para producao, rode a verificacao local:

```bash
python -m pytest -q
```

No Windows, usando a virtualenv do projeto:

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Tambem e recomendavel validar a configuracao Docker:

```bash
docker compose config --quiet
```

E conferir manualmente os endpoints principais:

```bash
flask --app app.py db upgrade
python app.py
```

Depois acesse:

```text
http://localhost:5000/api/health
http://localhost:5000/manifest.json
http://localhost:5000/service-worker.js
```

## Estrutura detalhada

Consulte `docs/ARQUITETURA.md`, `docs/REQUISITOS.md` e `docs/API.md`.

## Modulos do ERP

- Pendencias;
- Ocorrencias;
- Demandas administrativas;
- Compras;
- ativos e QR tokens;
- base de informacoes;
- fornecedores com SLA;
- agenda integrada;
- IA/visao computacional;
- automacoes preventivas;
- painel desktop comercial com menu lateral.

### Executar automacoes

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
- `wsgi.py`: entrada WSGI de producao.
- `config.py`: normaliza `DATABASE_URL` do Render para o driver `psycopg`.

### Comandos do Render

Build Command:

```bash
pip install -r requirements.txt
```

Start Command:

```bash
flask --app wsgi.py db upgrade && flask --app wsgi.py create-admin && gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```

No plano gratuito do Render, `preDeployCommand` nao e aceito para Web Services. Por isso o Blueprint executa migrations e criacao idempotente do admin no proprio `startCommand`.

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
APP_VERSION=1.0.0
FLASK_ENV=production
PYTHON_VERSION=3.12.7
```

### Configuracao inicial no Render

1. Suba o projeto para um repositorio Git, preferencialmente GitHub.
2. No Render, crie um Blueprint usando o arquivo `render.yaml` do repositorio.
3. Configure as variaveis marcadas como `sync: false`: `ADMIN_EMAIL` e `ADMIN_PASSWORD`.
4. Confirme que o Render criou o Web Service `sindcon` e o banco `sindcon-db`.

### Upload e deploy via Git

O Render publica automaticamente quando recebe um `git push` ou merge na branch configurada no Web Service. Nesta atualizacao, a branch local e:

```text
codex/sindcon-pwa-wsgi-docker
```

Antes de mexer no Render, envie essa branch para o GitHub. No terminal, dentro da pasta do projeto:

```text
C:\Users\massa\Documents\SindusCON_ERP
```

rode:

```bash
git remote -v
git status
git add .
git commit -m "Atualiza SindCON para WSGI Docker PWA"
git push -u origin codex/sindcon-pwa-wsgi-docker
```

O comando `git remote -v` mostra para qual repositorio o push sera enviado. Use a URL exibida ali para abrir o repositorio no GitHub.

Se o Git responder que nao ha nada para commit, pule o `git commit` e rode apenas o `git push`.

Depois escolha apenas uma das opcoes abaixo.

#### Opcao A: testar no Render usando esta branch

Use esta opcao se quiser testar esta versao no Render antes de juntar com a branch `main`.

1. Acesse `https://dashboard.render.com`.
2. No menu do Render, entre no seu workspace.
3. Clique no Web Service `sindcon`.
4. No menu lateral do servico, abra `Settings`.
5. Procure a area de Git, normalmente chamada `Build & Deploy`, `Git` ou `Repository`.
6. No campo `Branch`, troque `main` por `codex/sindcon-pwa-wsgi-docker`.
7. Salve a alteracao.
8. Volte para a pagina `Deploys`.
9. Clique em `Manual Deploy` e escolha `Deploy latest commit` se o deploy nao iniciar sozinho.

Quando terminar o teste, volte em `Settings` e troque a branch de volta para `main`, se essa for a branch oficial de producao.

#### Opcao B: publicar pela branch main

Use esta opcao se a branch `main` for a producao oficial.

1. Abra no GitHub o repositorio exibido por `git remote -v`.
2. Confirme que a branch `codex/sindcon-pwa-wsgi-docker` ja foi enviada com `git push -u origin codex/sindcon-pwa-wsgi-docker`.
3. Se aparecer uma faixa amarela com o botao `Compare & pull request`, clique nele.
4. Na tela do Pull Request, confira os campos no topo da pagina:
   - `base`: deve ser `main`.
   - `compare`: deve ser `codex/sindcon-pwa-wsgi-docker`.
5. Se `base` nao estiver como `main`, clique no seletor de `base` e escolha `main`.
6. Se `compare` nao estiver como `codex/sindcon-pwa-wsgi-docker`, clique no seletor de `compare` e escolha essa branch.
7. Escreva um titulo simples, por exemplo: `Atualiza SindCON para WSGI Docker PWA`.
8. Clique em `Create pull request`.
9. Revise a aba `Files changed` para conferir os arquivos alterados.
10. Se estiver tudo certo, clique em `Merge pull request`.
11. Confirme em `Confirm merge`.
12. O Render deve iniciar o deploy automatico da branch `main`.

Se o botao `Compare & pull request` nao aparecer:

1. No repositorio do GitHub, clique na aba `Pull requests`.
2. Clique em `New pull request`.
3. Em `base`, selecione `main`.
4. Em `compare`, selecione `codex/sindcon-pwa-wsgi-docker`.
5. Confira a lista de arquivos alterados.
6. Clique em `Create pull request`.
7. Depois siga os passos de revisao e merge acima.

### Acompanhar o deploy no Render

Depois do push ou merge:

1. Acesse `https://dashboard.render.com`.
2. Clique no Web Service `sindcon`.
3. Abra `Deploys` no menu lateral.
4. Clique no deploy mais recente para acompanhar o log de build.
5. Aguarde o status mudar para `Live`.
6. Abra a URL publica do servico, exibida no topo da pagina do Web Service.
7. Teste o health check adicionando `/api/health` ao final da URL.

Exemplo:

```text
https://seu-servico.onrender.com/api/health
```

A resposta esperada deve conter:

```json
{
  "application": "SindCON",
  "status": "ok",
  "version": "1.0.0"
}
```

### Atualizar versao antes do deploy

Quando publicar uma nova versao:

```bash
# edite VERSION e CHANGELOG.md
git add VERSION CHANGELOG.md
git commit -m "Bump version"
git push origin main
```

Se a variavel `APP_VERSION` estiver definida no Render, atualize tambem o valor dela no painel para manter o health check alinhado com o arquivo `VERSION`.

### Observacao sobre fotos e uploads

O banco de dados fica persistente no Render Postgres. Ja os arquivos enviados para o filesystem local, como fotos de manutencao, exigem disco persistente pago ou armazenamento externo. Sem isso, arquivos em `instance/uploads` podem ser perdidos em redeploy, restart ou hibernacao do servico gratuito.

Nao execute `flask --app app.py seed` em producao, pois esse comando recria o banco e insere dados de demonstracao.
