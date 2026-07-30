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
|-- leitor_ocr_variaveis.csv # textos/variaveis reconhecidos pelo Leitor_OCR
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
- Leitor_OCR para boletos, demonstrativos, notas e imagens;
- automacoes preventivas;
- painel desktop comercial com menu lateral.

## Leitor_OCR

O modulo `Leitor_OCR` fica disponivel em:

```text
/leitor-ocr/
```

Ele aceita PDF e imagens (`png`, `jpg`, `jpeg`, `bmp`, `tif`, `tiff`, `webp`) com limite de 12 MB. A tela tambem permite capturar foto pelo smartphone quando o navegador oferecer acesso a camera. A primeira versao exibe o texto identificado e reconhecido em uma caixa de texto, permitindo validar documentos como boletos de condominio antes de escolher quais campos serao usados pelo sistema.

Fluxo atual:

1. Envie o arquivo pela tela `Leitor_OCR`.
2. O sistema tenta extrair texto embutido quando o arquivo e PDF.
3. Se o PDF nao tiver texto embutido, ou se o arquivo for imagem/foto, usa OCR com Tesseract quando disponivel.
4. Opcionalmente marque `Melhorar texto com OpenAI` para enviar o texto OCR e a imagem preparada para a API OpenAI.
5. O texto reconhecido aparece em `Texto OCR identificado e reconhecido`.
6. Quando a melhoria com OpenAI estiver ativa, o texto revisado aparece em `Texto melhorado com OpenAI`.
7. Termos iniciais como `SALDO FINAL`, `TOTAL A PAGAR`, `VENCIMENTO`, `VALOR DOCUMENTO` e `CNPJ` aparecem destacados quando encontrados.
8. As variaveis reconhecidas sao configuradas pelo arquivo `leitor_ocr_variaveis.csv`, localizado na raiz do projeto.
9. Quando `SALDO FINAL` for reconhecido, o sistema cria duas variaveis prontas para cadastro futuro:
   - `saldo_final_texto`: texto do campo reconhecido, por exemplo `SALDO FINAL`.
   - `saldo_final_valor`: valor reconhecido, por exemplo `576.934,70`.
10. Quando os grupos de saldo forem reconhecidos, o sistema cria variaveis de texto e valor para cada grupo configurado no CSV.
11. Os grupos de saldo reconhecidos tambem sao salvos em `instance/Contas_e_Fundos.db` para consulta posterior.

### Configurar variaveis do Leitor_OCR por CSV

O arquivo de configuracao fica em:

```text
C:\Users\massa\Documents\SindCON_ERP\leitor_ocr_variaveis.csv
```

Ele usa as colunas:

| Coluna | Uso |
|---|---|
| `variavel` | nome interno usado pelo sistema, sem espacos; exemplo: `saldo_final` |
| `texto_reconhecido` | texto que o OCR deve procurar no documento; exemplo: `SALDO FINAL` |
| `tipo` | `contains` para procurar em qualquer parte da linha ou `startswith` para procurar no inicio da linha |
| `min_valores` | quantidade minima de valores monetarios que a linha deve ter |
| `ativo` | `1` para usar a linha ou `0` para ignorar |

Exemplo:

```csv
variavel,texto_reconhecido,tipo,min_valores,ativo
saldo_final,SALDO FINAL,contains,1,1
ordinario,ORDINARIO,startswith,2,1
fundo_de_reserva_legal,FUNDO DE RESERVA LEGAL,startswith,2,1
```

Para atualizar pela tela:

1. Acesse `/leitor-ocr/`.
2. Na area `CSV de variaveis reconhecidas`, clique em escolher arquivo.
3. Selecione o novo `leitor_ocr_variaveis.csv`.
4. Clique em `Atualizar CSV de variaveis`.
5. Confira a tabela `Variaveis configuradas no CSV` exibida na propria tela.

Depois do upload, os proximos PDFs ou imagens ja usam a nova configuracao sem reiniciar o Flask.

### Base Contas_e_Fundos.db

Quando o `Leitor_OCR` reconhece grupos de saldo, como `ORDINARIO` ou `FUNDO DE RESERVA LEGAL`, ele grava os dados em:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\Contas_e_Fundos.db
```

A tabela criada automaticamente se chama `contas_e_fundos` e possui estes atributos:

| Atributo | Conteudo |
|---|---|
| `id` | identificador automatico |
| `arquivo_origem` | nome do PDF ou imagem lida pelo OCR |
| `variavel` | nome interno configurado no CSV |
| `texto_reconhecido` | texto encontrado no documento |
| `valor_reconhecido` | valor monetario reconhecido |
| `linha_origem` | linha completa de onde o valor foi extraido |
| `criado_em` | data/hora de gravacao |

Os mesmos registros aparecem tambem no modulo:

```text
/operacoes/tarefas/compra
```

Na tela `Compras`, procure a tabela `Contas e fundos reconhecidos`, exibida abaixo da tabela principal de compras.

Se o mesmo documento for processado mais de uma vez com os mesmos grupos, valores e linhas de origem, o sistema ignora a repeticao e nao cria registros duplicados.

### Fundo sugerido em Compras

Na tabela principal de `/operacoes/tarefas/compra`, cada item a comprar tambem exibe:

| Coluna | Origem |
|---|---|
| `fundo_de_benfeitorias` | fundo encontrado ao comparar o titulo da compra com `fundos_condominiais_itens.json` |
| `Saldo_Fundo` | saldo mais recente desse fundo em `instance/Contas_e_Fundos.db` |

Exemplo: uma compra com titulo `Smart TV LED 32` e comparada com os itens do JSON. Como `Smart TV` esta cadastrado em `fundo_de_benfeitorias`, a linha de compras mostra `fundo_de_benfeitorias` e o saldo salvo pelo OCR para esse fundo.

Exemplo local de boleto usado para teste:

```text
tests/07 - boleto_5180279-Jul2026.pdf
```

API autenticada:

```text
POST /leitor-ocr/api/analisar
campo multipart: documento
opcional: melhorar_openai=1
```

Resposta da API com `SALDO FINAL` reconhecido:

```json
{
  "saldo_final_texto": "SALDO FINAL",
  "saldo_final_valor": "576.934,70",
  "saldo_final_linha": "SALDO FINAL 563.263,21 726.682,87 (713.011,38) 576.934,70"
}
```

Configuracao inicial de grupos de saldo reconhecidos no boleto de condominio:

| Texto reconhecido | Variavel de valor | Exemplo |
|---|---|---|
| ORDINARIO | `ordinario_valor` | `38.793,80` |
| FUNDO DE RESERVA LEGAL | `fundo_de_reserva_legal_valor` | `427.995,41` |
| FUNDO DE SALAO DE FESTAS | `fundo_de_salao_de_festas_valor` | `25.146,44` |
| FUNDO DE BENFEITORIAS | `fundo_de_benfeitorias_valor` | `1.270,15` |
| FUNDO EXTRA - SEGURANCA | `fundo_extra_seguranca_valor` | `27.736,80` |
| FUNDO MINI MERCADO | `fundo_mini_mercado_valor` | `28.507,87` |
| FUNDO DE EVENTOS | `fundo_de_eventos_valor` | `15.500,00` |
| FUNDO DE MANUTENCAO | `fundo_de_manutencao_valor` | `65.553,48` |
| FUNDO DE ENXOVAL | `fundo_de_enxoval_valor` | `102,24` |
| FUNDO IPTU | `fundo_iptu_valor` | `1.328,51` |
| FUNDO DE INADIMPLENCIA | `fundo_de_inadimplencia_valor` | `30,87` |

Cada item configurado tambem gera a variavel equivalente de texto, por exemplo:

```text
ordinario_texto=ORDINARIO
fundo_de_reserva_legal_texto=FUNDO DE RESERVA LEGAL
```

### Configurar OpenAI API Key no ambiente

Para usar `Melhorar texto com OpenAI`, configure a chave da OpenAI no arquivo `.env`.

1. Abra o PowerShell.

2. Entre na pasta atual do projeto:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
```

3. Copie o arquivo de exemplo se ainda nao existir `.env`:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

4. Grave a chave da OpenAI diretamente no `.env` pelo terminal.

Troque `cole-sua-chave-aqui` pela sua chave real:

```powershell
$openaiKey = "cole-sua-chave-aqui"
$envPath = ".env"
$content = Get-Content $envPath -Raw
if ($content -match "(?m)^OPENAI_API_KEY=") {
  $content = $content -replace "(?m)^OPENAI_API_KEY=.*", "OPENAI_API_KEY=$openaiKey"
} else {
  $content = $content.TrimEnd() + "`r`nOPENAI_API_KEY=$openaiKey`r`n"
}
if ($content -match "(?m)^OPENAI_MODEL=") {
  $content = $content -replace "(?m)^OPENAI_MODEL=.*", "OPENAI_MODEL=gpt-5.4-mini"
} else {
  $content = $content.TrimEnd() + "`r`nOPENAI_MODEL=gpt-5.4-mini`r`n"
}
Set-Content -Path $envPath -Value $content -Encoding UTF8
```

5. Confira se as variaveis foram gravadas, sem exibir a chave completa:

```powershell
Select-String -Path .env -Pattern "OPENAI_MODEL"
Select-String -Path .env -Pattern "OPENAI_API_KEY" | ForEach-Object { "OPENAI_API_KEY=***configurada***" }
```

6. Pare e inicie novamente o Flask para o sistema carregar a nova variavel.

Exemplo para desenvolvimento local:

```powershell
.venv\Scripts\activate
python app.py
```

Se quiser testar a chave apenas na sessao atual do PowerShell, sem editar o `.env`, use:

```powershell
$env:OPENAI_API_KEY="cole-sua-chave-aqui"
$env:OPENAI_MODEL="gpt-5.4-mini"
python app.py
```

No Render, configure a chave em:

1. Acesse `https://dashboard.render.com`.
2. Abra o Web Service `sindcon`.
3. Entre em `Environment`.
4. Clique em `Add Environment Variable`.
5. Adicione:

```text
OPENAI_API_KEY=sua-chave-da-openai
OPENAI_MODEL=gpt-5.4-mini
```

6. Salve e faca um novo deploy.

Nunca publique sua `OPENAI_API_KEY` em commits, README, prints ou mensagens. O arquivo `.env` ja fica fora do Git pelo `.gitignore`.

### Configurar Tesseract OCR em portugues

Para o `Leitor_OCR` reconhecer texto em fotos de smartphone, imagens e PDFs digitalizados, instale o Tesseract OCR no Windows com suporte ao idioma portugues.

1. Instale o Tesseract para Windows.

O projeto oficial informa que os instaladores modernos de Windows sao distribuicoes de terceiros. A opcao mais comum e o instalador da UB Mannheim, indicado pela propria documentacao do Tesseract:

```text
https://github.com/UB-Mannheim/tesseract/wiki
```

2. Durante a instalacao, marque os idiomas adicionais se o instalador oferecer essa opcao.

O idioma portugues precisa do arquivo:

```text
por.traineddata
```

3. Confira se o executavel existe em um destes caminhos:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
C:\Program Files (x86)\Tesseract-OCR\tesseract.exe
```

4. Configure o caminho no arquivo `.env`:

```text
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

5. Se o idioma portugues nao aparecer, configure tambem a pasta `tessdata`.

Normalmente ela fica em:

```text
C:\Program Files\Tesseract-OCR\tessdata
```

No `.env`, adicione:

```text
TESSDATA_PREFIX=C:\Program Files\Tesseract-OCR\tessdata
```

6. Verifique no PowerShell se o idioma `por` esta instalado:

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
```

A lista deve conter pelo menos:

```text
eng
por
```

7. Teste o OCR em portugues:

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" "C:\caminho\para\foto.jpg" stdout -l por+eng
```

8. Reinicie o Flask depois de alterar o `.env`:

```powershell
.venv\Scripts\activate
python app.py
```

Se o `por` nao aparecer em `--list-langs`, baixe o arquivo `por.traineddata` do repositorio oficial `tessdata` e coloque na pasta `tessdata` do Tesseract. Depois rode `--list-langs` novamente.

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

## Deploy no Render com GitHub e Blueprint

O projeto esta preparado para deploy no Render usando **Blueprint**, **Docker**, **Gunicorn**, **PostgreSQL gerenciado**, **Tesseract OCR em portugues** e **OpenAI API Key por variavel de ambiente**.

Arquivos de apoio:

- `render.yaml`: Blueprint do Web Service `sindcon` e banco `sindcon-db`.
- `Dockerfile`: instala Python, dependencias do projeto, `tesseract-ocr` e `tesseract-ocr-por`.
- `.dockerignore`: impede envio de `.env`, `.venv`, bancos locais e uploads para a imagem Docker.
- `wsgi.py`: entrada WSGI de producao.
- `config.py`: normaliza `DATABASE_URL` do Render para o driver `psycopg`.

O `render.yaml` atual usa:

```yaml
runtime: docker
dockerfilePath: ./Dockerfile
dockerContext: .
healthCheckPath: /api/health
```

Importante: se o Web Service `sindcon` existente foi criado no Render como runtime `python`, o Render pode nao permitir trocar esse runtime para `docker` no mesmo servico. Nesse caso, mantenha o banco `sindcon-db`, crie um novo Web Service pelo Blueprint atualizado ou recrie o Web Service `sindcon` usando `runtime: docker`.

### 1. Conferir o projeto local

Abra o PowerShell e entre na pasta correta:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
```

Confira o repositorio remoto do GitHub:

```powershell
git remote -v
```

Neste projeto, o remoto esperado e:

```text
https://github.com/massaki-actsp/SindCON_ERP.git
```

Confira a branch atual:

```powershell
git branch --show-current
```

Confira os arquivos alterados:

```powershell
git status
```

### 2. Testar antes de enviar ao GitHub

Rode os testes:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Teste o build Docker local, se o Docker Desktop estiver instalado:

```powershell
docker build -t sindcon:local .
docker run --rm -p 5000:5000 --env-file .env sindcon:local
```

Depois acesse:

```text
http://localhost:5000/api/health
```

Para conferir se o Tesseract esta instalado dentro da imagem Docker:

```powershell
docker run --rm sindcon:local tesseract --list-langs
```

A resposta deve conter:

```text
eng
por
```

### 3. Atualizar arquivos no GitHub por comandos Git

Na pasta do projeto:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
```

Veja tudo que sera enviado:

```powershell
git status
```

Adicione os arquivos alterados:

```powershell
git add .
```

Crie o commit:

```powershell
git commit -m "Atualiza deploy Render Docker OCR OpenAI"
```

Envie a branch atual para o GitHub:

```powershell
git push -u origin codex/sindcon-pwa-wsgi-docker
```

Se voce estiver na branch `main`, use:

```powershell
git push origin main
```

Se o Git informar que nao ha nada para commit, rode apenas:

```powershell
git push
```

### 4. Publicar no Render pela branch atual

Use esta opcao para testar a branch `codex/sindcon-pwa-wsgi-docker` no Render antes de fazer merge na `main`.

1. Acesse `https://dashboard.render.com`.
2. Abra o Blueprint ou o Web Service `sindcon`.
3. Entre em `Settings`.
4. Procure a area de Git ou Build & Deploy.
5. No campo `Branch`, informe:

```text
codex/sindcon-pwa-wsgi-docker
```

6. Salve.
7. Abra `Deploys`.
8. Clique em `Manual Deploy`.
9. Escolha `Deploy latest commit`.

Se o Render reclamar que nao consegue trocar o runtime de `python` para `docker`, crie um novo Web Service pelo Blueprint atualizado ou recrie o servico `sindcon` usando o mesmo repositorio e o arquivo `render.yaml`.

### 5. Publicar oficialmente pela main

Use esta opcao quando a branch atual ja estiver testada.

1. Abra o repositorio no GitHub:

```text
https://github.com/massaki-actsp/SindCON_ERP
```

2. Clique em `Pull requests`.
3. Clique em `New pull request`.
4. Em `base`, selecione `main`.
5. Em `compare`, selecione `codex/sindcon-pwa-wsgi-docker`.
6. Clique em `Create pull request`.
7. Revise a aba `Files changed`.
8. Clique em `Merge pull request`.
9. Confirme em `Confirm merge`.

Depois do merge, o Render deve iniciar deploy automatico se o Web Service estiver monitorando a branch `main`.

### 6. Variaveis de ambiente no Render

No Render, abra:

```text
Dashboard > Web Service sindcon > Environment
```

Configure ou confira estas variaveis:

| Chave | Valor |
|---|---|
| `FLASK_ENV` | `production` |
| `APP_VERSION` | `1.0.0` |
| `APP_TIMEZONE` | `America/Sao_Paulo` |
| `PYTHON_VERSION` | `3.12.7` |
| `UPLOAD_FOLDER` | `/opt/render/project/src/instance/uploads` |
| `TESSERACT_CMD` | `/usr/bin/tesseract` |
| `OPENAI_MODEL` | `gpt-5.4-mini` |
| `DATABASE_URL` | gerada pelo banco `sindcon-db` no Blueprint |
| `SECRET_KEY` | gerada pelo Render ou uma chave longa e secreta |
| `ADMIN_EMAIL` | seu e-mail de administrador |
| `ADMIN_PASSWORD` | sua senha forte de administrador |
| `ADMIN_NAME` | `Administrador` |
| `CONDOMINIUM_NAME` | `Condominio Principal` |

### 7. Inserir sua OpenAI API Key no Render

Nunca coloque sua chave real no GitHub, no `README.md`, no `render.yaml` ou em prints.

1. Acesse `https://dashboard.render.com`.
2. Clique no Web Service `sindcon`.
3. No menu lateral, clique em `Environment`.
4. Clique em `Add Environment Variable`.
5. Em `Key`, digite:

```text
OPENAI_API_KEY
```

6. Em `Value`, cole sua chave real da OpenAI.
7. Clique em `Save Changes`.
8. O Render deve iniciar um novo deploy automaticamente. Se nao iniciar, va em `Deploys`, clique em `Manual Deploy` e escolha `Deploy latest commit`.

Para trocar a chave depois, volte em `Environment`, edite `OPENAI_API_KEY`, salve e rode novo deploy.

### 8. Conferir Tesseract no Render

O Tesseract e o idioma portugues sao instalados pelo `Dockerfile`:

```dockerfile
apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por
```

No Render, depois do deploy:

1. Abra o Web Service `sindcon`.
2. Entre em `Shell`, se disponivel no seu plano.
3. Rode:

```bash
tesseract --list-langs
```

Confirme que aparece:

```text
eng
por
```

Se o Shell nao estiver disponivel, teste diretamente no sistema fazendo upload de uma imagem ou PDF digitalizado no modulo `/leitor-ocr/`.

### 9. Acompanhar e validar o deploy

Depois do push, PR ou merge:

1. Acesse `https://dashboard.render.com`.
2. Abra o Web Service `sindcon`.
3. Clique em `Deploys`.
4. Abra o deploy mais recente.
5. Aguarde o status `Live`.
6. Acesse a URL publica do Render.
7. Teste:

```text
https://seu-servico.onrender.com/api/health
https://seu-servico.onrender.com/manifest.json
https://seu-servico.onrender.com/service-worker.js
```

A resposta esperada de `/api/health`:

```json
{
  "application": "SindCON",
  "status": "ok",
  "version": "1.0.0"
}
```

Depois entre no sistema e teste:

```text
/leitor-ocr/
/operacoes/tarefas/compra
```

### 10. Observacoes importantes de producao

O banco principal do ERP usa PostgreSQL no Render. A base local `instance/Contas_e_Fundos.db` e arquivos em `instance/uploads` ficam no filesystem do servico; para persistencia real entre redeploys, restart ou hibernacao, use disco persistente pago no Render ou migre esses dados para PostgreSQL.

Nao execute em producao:

```bash
flask --app app.py seed
```

Esse comando e apenas para dados locais de demonstracao.
