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

A versao atual do projeto fica em `VERSION` e o historico em `CHANGELOG.md`. O formato adotado e SemVer (`MAJOR.MINOR.PATCH`), portanto varias versoes podem ser publicadas na mesma data incrementando o `PATCH`.

O endpoint `GET /api/health` retorna a versao ativa:

```json
{
  "status": "ok",
  "application": "SindCON",
  "version": "1.0.2"
}
```

Em producao, a variavel `APP_VERSION` pode sobrescrever o valor do arquivo `VERSION`. No Blueprint do Render, ela nao e fixada, permitindo que o arquivo `VERSION` seja usado automaticamente.

Para criar novas versoes pelo PowerShell:

```powershell
.\scripts\release.ps1 -Bump patch -Push
```

O comando cria a proxima versao e sua tag Git. Exemplos de varias releases no mesmo dia: `v1.0.2`, `v1.0.3` e `v1.0.4`. Para evolucoes maiores, use `-Bump minor` ou `-Bump major`.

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

## Preparar o ambiente Python `sindcon`

O ambiente virtual recomendado para este projeto chama-se `sindcon` e deve ficar na raiz do repositorio. Ele isola as dependencias do SindCON_ERP do Python instalado no Windows.

### Windows PowerShell

Abra o PowerShell e execute:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
py -3.12 -m venv sindcon
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\sindcon\Scripts\Activate.ps1
python --version
where.exe python
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

O prompt deve passar a mostrar algo semelhante a `(sindcon) PS C:\Users\massa\Documents\SindCON_ERP>`.

Para sair do ambiente:

```powershell
deactivate
```

Se o ambiente ja existir, basta ativa-lo novamente:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\sindcon\Scripts\Activate.ps1
```

### Linux e macOS

```bash
cd /caminho/para/SindCON_ERP
python3.12 -m venv sindcon
source sindcon/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Configurar o `.env` e o administrador

O arquivo `.env.example` contem os nomes das variaveis. Crie uma copia local que nao sera enviada ao GitHub:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Abra o arquivo `.env` e ajuste pelo menos estas variaveis:

```dotenv
ADMIN_EMAIL=seu-email-administrador@dominio.com
ADMIN_PASSWORD=uma-senha-forte-e-exclusiva
ADMIN_NAME=Administrador
CONDOMINIUM_NAME=Condominio Principal
SECRET_KEY=gere-uma-chave-longa-e-secreta
FACIAL_DATA_KEY=gere-uma-chave-fernet
```

O arquivo `.env.example` usa placeholders de proposito. Nao coloque sua senha real nele e nunca publique `.env` no GitHub. Para gerar as chaves com o ambiente `sindcon` ativo:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Cole o primeiro resultado em `SECRET_KEY` e o segundo em `FACIAL_DATA_KEY`. Preserve a mesma `FACIAL_DATA_KEY` enquanto existirem dados faciais protegidos; trocar essa chave impede a leitura dos registros antigos.

O comando abaixo cria o administrador se ele ainda nao existir e redefine a senha se o e-mail ja estiver cadastrado:

```powershell
python -m flask --app app.py create-admin
```

### Banco, testes e execucao inicial

Com o ambiente `sindcon` ativo e o `.env` configurado:

```powershell
python -m flask --app app.py db upgrade
python -m flask --app app.py create-admin
python -m pytest -q
python app.py
```

Acesse `http://localhost:5000`. O banco SQLite local padrao fica em `instance/sindcon.db`. Para criar dados de demonstracao, use somente em ambiente local:

```powershell
python -m flask --app app.py seed
```

Esse comando apaga e recria as tabelas do banco configurado. Nao execute `seed` em producao.

### Preparacao para Render gratuito e Supabase

O `render.yaml` usa Docker e espera que `DATABASE_URL` seja informada como segredo no Render. Para o prototipo, configure essa variavel com a string de conexao PostgreSQL do Supabase e execute `flask db upgrade` no primeiro deploy. Nao use SQLite em producao.

O cache temporario das consultas de compras fica na tabela `purchase_quote_cache`, com validade padrao de 15 minutos. O projeto aplica limite de uma consulta a cada dois segundos por processo, verifica o `robots.txt` do site configurado, reaproveita resultados recentes e registra a ultima falha. Ajuste estas variaveis somente se necessário:

```dotenv
PURCHASE_SCRAPER_TIMEOUT=8
PURCHASE_SCRAPER_CACHE_TTL_SECONDS=900
PURCHASE_SCRAPER_FAILURE_TTL_SECONDS=120
PURCHASE_SCRAPER_MIN_INTERVAL_SECONDS=2
PURCHASE_SCRAPER_ROBOTS_MODE=warn
```

O modo `warn` mantém a compatibilidade da busca legada quando o site sinaliza uma restrição no `robots.txt`, registrando um aviso no log. Use `PURCHASE_SCRAPER_ROBOTS_MODE=block` quando a política desejada for interromper consultas proibidas. O `robots.txt` atual do Buscapé sinaliza restrição para URLs de busca com `?q=`; valide autorização, termos de uso e uma fonte/API oficial antes de usar o modo de compatibilidade em produção.

No plano gratuito do Render, o filesystem e efemero. Portanto, uploads de fotos e documentos ainda devem ser direcionados para um armazenamento de objetos, como Supabase Storage, antes de uso comercial. A tabela e o cache ja estao preparados para PostgreSQL; o adapter de arquivos deve ser configurado separadamente e nao deve depender de `instance/uploads` em producao.

## Executar o SindCON_ERP localmente

Estas instrucoes rodam o ERP principal, ou seja, o sistema completo acessado em `http://localhost:5000`.

O fluxo recomendado acima usa o ambiente `sindcon`. Os comandos antigos que mencionarem `.venv` podem ser substituidos por `sindcon`; manter `.venv` tambem funciona para instalacoes legadas.

No PowerShell:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
.\sindcon\Scripts\Activate.ps1
Remove-Item Env:\CHECKIN_DATABASE_PATH -ErrorAction SilentlyContinue
npm run dev
```

### Subir todos os servidores com um unico comando

Depois de criar a virtualenv e instalar as dependencias Python, voce pode subir o ERP principal e o app `CheckIn_SindCON` juntos usando:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
.\sindcon\Scripts\Activate.ps1
Remove-Item Env:\CHECKIN_DATABASE_PATH -ErrorAction SilentlyContinue
npm run dev
```

Esse comando executa automaticamente:

- `flask db upgrade`, para atualizar o banco local;
- `SindCON_ERP` em `http://localhost:5000`;
- `CheckIn_SindCON` em `http://localhost:5050`, usando o banco `C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db`.

O cadastro facial fica no proprio ERP, em `http://localhost:5000/terceiros/convidados/cadastro`, e o reconhecimento/check-in facial fica no `CheckIn_SindCON`, em `http://localhost:5050`.

Para usar a camera do smartphone acessando pelo IP da rede Wi-Fi, o CheckIn precisa estar em **contexto seguro**. `http://192.168.1.110:5050` nao libera webcam ao vivo. `https://192.168.1.110:5050` so libera se o certificado for considerado confiavel pelo smartphone.

Para teste rapido em HTTPS local:

```powershell
$env:CHECKIN_HTTPS="1"
$env:CHECKIN_PUBLIC_BASE_URL="https://192.168.1.110:5050"
npm run dev
```

Depois abra no smartphone:

```text
https://192.168.1.110:5050
```

Se o navegador continuar exibindo aviso ou a mensagem de camera bloqueada, significa que o certificado autoassinado nao foi aceito como confiavel. Nesse caso, use uma destas opcoes:

1. Use `Enviar foto facial`, que funciona como alternativa local.
   No Samsung/Chrome, o botao `Tirar/Enviar foto facial` abre a camera nativa pelo seletor de arquivo.
2. Publique no Render e acesse a URL `https://...onrender.com`.
3. Configure seu dominio no Registro.br e use HTTPS real.
4. Para teste tecnico avancado, gere certificado local confiavel para o IP/host e informe:

```powershell
$env:CHECKIN_SSL_CERT="C:\caminho\para\cert.pem"
$env:CHECKIN_SSL_KEY="C:\caminho\para\key.pem"
$env:CHECKIN_PUBLIC_BASE_URL="https://192.168.1.110:5050"
npm run dev
```

Para encerrar os servidores, pressione `Ctrl+C` no mesmo terminal.

### Limpar cache e garantir que a versao nova foi carregada

Quando uma alteracao de codigo nao aparecer no navegador, ou parecer que o sistema ainda esta executando uma versao antiga, faca este procedimento:

1. Pare o servidor atual pressionando `Ctrl+C` no terminal onde o `npm run dev` esta rodando.
2. Inicie novamente o projeto:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
npm run dev
```

3. No navegador, atualize a pagina ignorando o cache:
   - Chrome/Edge no Windows: `Ctrl + F5`;
   - ou abra o sistema em uma janela anonima.

Se ainda houver comportamento antigo, limpe os caches locais do Python e do pytest:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
python -c "from pathlib import Path; import shutil; root=Path('.').resolve(); [shutil.rmtree(p, ignore_errors=True) for p in root.rglob('__pycache__')]; shutil.rmtree(root/'.pytest_cache', ignore_errors=True); [p.unlink() for p in root.rglob('*.pyc') if '.venv' not in p.parts]"
```

Depois rode novamente:

```powershell
npm run dev
```

Se precisar trocar portas temporariamente:

```powershell
$env:SINDCON_ERP_PORT="5001"
$env:CHECKIN_PORT="5051"
npm run dev
```

Para subir apenas um deles:

```powershell
npm run dev:erp
npm run dev:checkin
npm run dev:guest
```

O comando `npm run dev:guest` sobe apenas o app de referencia legado `GuestCheckIn_SindCON` nas portas `4000` e `5051`. Para o fluxo atual do SindCON, use `npm run dev`.

Se quiser iniciar sem aplicar migrations, use:

```powershell
$env:SINDCON_SKIP_MIGRATIONS="1"
npm run dev
```

Crie a virtualenv apenas na primeira vez:

```powershell
python -m venv .venv
```

Ative a virtualenv:

```powershell
.\.venv\Scripts\activate
```

Instale as dependencias:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Crie o arquivo `.env` se ele ainda nao existir:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Atualize o banco local:

```powershell
.\.venv\Scripts\python.exe -m flask --app app.py db upgrade
```

Se quiser criar dados de demonstracao:

```powershell
.\.venv\Scripts\python.exe -m flask --app app.py seed
```

Execute o ERP:

```powershell
.\.venv\Scripts\python.exe app.py
```

Acesse:

```text
http://localhost:5000
```

Banco SQLite local oficial:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db
```

Importante: prefira `.\.venv\Scripts\python.exe -m flask ...` em vez de chamar `flask.exe` diretamente. Assim o comando usa a virtualenv correta do projeto atual `SindCON_ERP`.

### Comandos equivalentes para Linux/macOS

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m flask --app app.py db upgrade
python -m flask --app app.py seed
python app.py
```

Nomes antigos de banco local nao devem mais ser usados. Caso exista algum arquivo antigo na pasta `instance/`, mantenha-o apenas como backup historico e use sempre `sindcon.db` para o desenvolvimento atual.

Usuarios de demonstracao:

| Perfil | E-mail | Senha |
|---|---|---|
| Sindico | sindico@demo.com | Demo@123 |
| Zelador | zelador@demo.com | Demo@123 |
| Tecnico | tecnico@demo.com | Demo@123 |
| Conselho | conselho@demo.com | Demo@123 |

## Executar o CheckIn_SindCON localmente

O `CheckIn_SindCON` e um app separado para prestadores registrarem **Check-In** e **Check-Out** usando `e-mail` e `CPF` cadastrados no modulo `Terceiros` do ERP.

Ele fica em:

```text
C:\Users\massa\Documents\SindCON_ERP\CheckIn_SindCON
```

Em desenvolvimento local, ele usa o mesmo banco SQLite do ERP:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db
```

Em producao, o CheckIn nao procura `instance/sindcon.db`. Ele usa `CHECKIN_DATABASE_URL` quando essa variavel
estiver definida; caso contrario, reutiliza `DATABASE_URL`. Portanto, no Render, informe a mesma conexao
PostgreSQL/Supabase usada pelo ERP. As tabelas `third_party_workers`, `third_party_checkins`, `facial_guests` e
`facial_access_logs` devem existir no Supabase e ser criadas pelas migrations do ERP.

Antes de abrir o Check-In, garanta que o ERP ja teve as migrations aplicadas:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
.\.venv\Scripts\python.exe -m flask --app app.py db upgrade
```

Depois execute o app de Check-In:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

Acesse:

```text
http://localhost:5050
```

Fluxo de uso:

1. Cadastre o prestador no ERP em `/terceiros/`.
2. Preencha `e-mail` e `CPF` no cadastro do prestador.
3. Abra `http://localhost:5050`.
4. O prestador informa `e-mail` e `CPF`.
5. Se existir no banco, o app mostra nome, horario de entrada, horario de saida e servico.
6. O botao `Check-In` registra a entrada.
7. O botao `Check-Out` aparece quando existir Check-In aberto e registra a saida.

O `CheckIn_SindCON` tambem permite:

- leitura de QR Code do prestador;
- leitura facial com a base integrada do `ACT_rec.py`;
- Check-In facial automatico quando o rosto reconhecido tiver `e-mail` e `CPF` correspondentes a um prestador cadastrado em `Terceiros`.

Base facial padrao usada pelo CheckIn:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\guest_checkin\db.json
```

Para usar reconhecimento facial, gere o link da linha do prestador em `Terceiros`, cadastre a foto facial pelo `CheckIn_SindCON` e depois abra `http://localhost:5050`.

No modulo `Terceiros`, cada prestador possui um botao `Link de Cadastro` nas acoes da tabela. Esse botao abre o `CheckIn_SindCON` na porta `5050` com `Nome`, `email` e `CPF` ja preenchidos, por exemplo:

```text
http://localhost:5050/cadastro-facial?nome=Joao+Silva&email=joao%40exemplo.com&cpf=123.456.789-00
```

Ao abrir esse link, o prestador precisa apenas ativar a camera ou enviar a foto e clicar em `Salvar foto facial`.

Para apontar o Check-In para outro banco SQLite:

```powershell
$env:CHECKIN_DATABASE_PATH="D:\Bancos\SindCON\sindcon.db"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

Nao copie literalmente `C:\caminho\para\sindcon.db`; esse texto e apenas exemplo de caminho.

Para testar localmente contra o PostgreSQL/Supabase, use a URL real somente na sessao atual do PowerShell e nunca
a grave no Git:

```powershell
$env:DATABASE_URL="postgresql://USUARIO:SENHA@HOST:6543/postgres?sslmode=require"
Remove-Item Env:\CHECKIN_DATABASE_PATH -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m flask --app app.py db upgrade
.\.venv\Scripts\python.exe run_combined.py
```

Para usar outra porta:

```powershell
$env:CHECKIN_PORT="5051"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

Neste caso, acesse:

```text
http://localhost:5051
```

### Corrigir erro `unable to open database file` no CheckIn_SindCON

Se o CheckIn abrir erro parecido com:

```text
sqlite3.OperationalError: unable to open database file
```

quase sempre o caminho do banco esta errado na variavel `CHECKIN_DATABASE_PATH`.

No PowerShell, confira:

```powershell
echo $env:CHECKIN_DATABASE_PATH
```

Se aparecer um caminho antigo, inexistente ou apenas de exemplo, limpe a variavel nesta janela do PowerShell:

```powershell
Remove-Item Env:\CHECKIN_DATABASE_PATH -ErrorAction SilentlyContinue
```

Depois rode novamente usando o banco padrao do projeto:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

O banco esperado e:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db
```

Se quiser forcar esse caminho manualmente:

```powershell
$env:CHECKIN_DATABASE_PATH="C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

## Guest Check-in facial integrado ao modulo Terceiros

O modulo `Terceiros` tambem expoe uma integracao JSON para um app externo de **cadastro de convidados terceirizados recorrentes** e **portaria com reconhecimento facial**.

Esse fluxo e separado do `CheckIn_SindCON`: ele foi integrado a partir do modulo Python reutilizavel `ACT_rec.py` do pacote `guest-checkin-essential-export.zip`.

Estrutura integrada:

```text
app/third_parties/guest_checkin/
|-- ACT_rec.py       # nucleo preservado: cadastro, login, token, logs, reset e comparacao facial
|-- adapters.py      # adapter de infraestrutura para banco JSON local
|-- services.py      # camada de regra de negocio do SindCON
|-- controllers.py   # rotas/endpoints Flask ligados ao blueprint /terceiros
```

Variaveis de ambiente:

```text
GUEST_CHECKIN_DB_PATH=instance/guest_checkin/db.json
GUEST_CHECKIN_ADMIN_PASSWORD=troque-esta-senha-portaria
GUEST_CHECKIN_AUTH_TOKEN=troque-este-token-portaria
GUEST_CHECKIN_REGISTRATION_URL=http://127.0.0.1:5000/terceiros/convidados/cadastro
GUEST_CHECKIN_GATE_URL=http://127.0.0.1:5000/terceiros/convidados/cadastro
```

Na tela `/terceiros/`, o ERP exibe links locais para:

- `Link de cadastro`: tela publica de auto-cadastro facial no proprio ERP;
- `Portaria facial`: a mesma tela local de cadastro facial, em `http://127.0.0.1:5000/terceiros/convidados/cadastro`.

O visitante/prestador acessa essa tela, informa `Nome`, `email` e `CPF`, captura ou envia uma foto e o ERP salva o cadastro usando:

```text
POST /terceiros/convidados/cadastrar
```

Exemplo equivalente via PowerShell:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:5000/terceiros/convidados/cadastrar" `
  -ContentType "application/json" `
  -Body '{"nome":"Visitante","email":"visitante@example.com","cpf":"12345678900","foto_base64":"data:image/jpeg;base64,ZmFrZS1pbWFnZQ=="}'
```

O reconhecimento e o Check-In facial do prestador sao feitos no `CheckIn_SindCON`, em `http://localhost:5050`.

Endpoints disponiveis no ERP:

```text
POST /terceiros/convidados/cadastrar
POST /terceiros/portaria/login
GET  /terceiros/portaria
GET  /terceiros/convidados
POST /terceiros/portaria/acessos
POST /terceiros/portaria/reset
POST /terceiros/portaria/comparar-facial
```

Cadastrar um convidado:

```powershell
$body = @{
  nome = "Visitante Recorrente"
  email = "visitante@example.com"
  cpf = "123.456.789-00"
  foto_base64 = "data:image/jpeg;base64,ZmFrZS1pbWFnZQ=="
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/terceiros/convidados/cadastrar" -Body $body -ContentType "application/json"
```

Login da portaria:

```powershell
$login = @{ senha = "troque-esta-senha-portaria" } | ConvertTo-Json
$session = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/terceiros/portaria/login" -Body $login -ContentType "application/json"
$token = $session.token
```

Listar convidados ou carregar painel da portaria:

```powershell
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:5000/terceiros/convidados" -Headers $headers
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:5000/terceiros/portaria" -Headers $headers
```

Registrar acesso pela portaria:

```powershell
$access = @{
  guestId = "ID_DO_CONVIDADO"
  status = "allowed"
  confidence = 0.91
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/terceiros/portaria/acessos" -Headers $headers -Body $access -ContentType "application/json"
```

Resetar a base local de convidados/logs:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/terceiros/portaria/reset" -Headers $headers
```

Comparar descritores faciais ja calculados pelo app externo:

```powershell
$face = @{
  descriptor = @(0.1, 0.2, 0.3)
  registeredDescriptors = @(
    @{
      guest = @{ name = "Visitante Recorrente" }
      descriptor = @(0.1, 0.2, 0.31)
    }
  )
  threshold = 0.48
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/terceiros/portaria/comparar-facial" -Body $face -ContentType "application/json"
```

Observacoes:

- o cadastro publico valida `Nome`, `Email`, `CPF` e foto Base64;
- as rotas de portaria exigem token via `Authorization: Bearer TOKEN`;
- o reconhecimento facial em si deve calcular os descritores no app externo/camera; o ERP compara os vetores numericos recebidos;
- o banco JSON e temporario e esta encapsulado por adapter para futura troca por SQLite, PostgreSQL, Supabase ou outro banco.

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

### ERP e CheckIn_SindCON no mesmo endereco

O arquivo `wsgi.py` publica as duas aplicacoes Flask no mesmo servidor:

- ERP: `http://localhost:5000/`
- CheckIn: `http://localhost:5000/CheckIn_SindCON/`
- Cadastro facial: `http://localhost:5000/CheckIn_SindCON/cadastro-facial`

Para executar localmente com o mesmo comportamento do Render:

```powershell
.venv\Scripts\python.exe run_combined.py
```

No Render, o Docker utiliza `wsgi:app`, portanto o mesmo dominio pode atender o ERP e o CheckIn sem abrir uma segunda porta publica.

### CheckIn no Render usando o Supabase

No Web Service `sindcon`, em `Environment`, configure:

| Variavel | Valor |
|---|---|
| `DATABASE_URL` | URL **Session pooler IPv4** do Supabase, com `sslmode=require` |
| `CHECKIN_DATABASE_URL` | Opcional; use a mesma URL somente se quiser explicitar a conexao do CheckIn |
| `FACIAL_DATA_KEY` | Chave longa e secreta para proteger fotos faciais |
| `SECRET_KEY` | Chave longa e secreta da sessao Flask |
| `ADMIN_EMAIL` | E-mail do administrador |
| `ADMIN_PASSWORD` | Senha forte do administrador |
| `APP_TIMEZONE` | `America/Sao_Paulo` |

O `CHECKIN_DATABASE_URL` nao precisa ser criado no Render: por padrao, o codigo faz fallback para `DATABASE_URL`.
Nao informe `/app/instance/sindcon.db` em nenhuma variavel de producao. No plano gratuito, nao e necessario abrir
Shell: o `Dockerfile` executa automaticamente as migrations e cria o administrador a cada novo deploy antes de
iniciar o servico.

No painel do Render, abra `Logs` e confirme as mensagens:

```text
[SindCON] Aplicando migrations no PostgreSQL configurado...
[SindCON] Garantindo usuario administrador...
[SindCON] Iniciando ERP e CheckIn em wsgi:app...
```

Em seguida, faca um novo deploy e teste:

```text
https://sindcon.actsp.com.br/CheckIn_SindCON/
https://sindcon.actsp.com.br/CheckIn_SindCON/cadastro-facial
https://sindcon.actsp.com.br/api/health
```

Se aparecer novamente `Banco nao encontrado: /app/instance/sindcon.db`, a nova imagem ainda nao foi publicada ou a
variavel `FLASK_ENV`/`DATABASE_URL` nao chegou ao Web Service. Confira o commit do deploy e a tela `Environment`.

### Teste do semaforo operacional de manutencao

Use a rota `/manutencao/ordens` e crie registros com os dados abaixo. Os exemplos consideram a data de teste `30/11/2026`.

| Titulo | Data programada | Prazo limite | Proxima preventiva | Antecedencia | Criticidade | Status da Acao | Resultado esperado |
|---|---|---|---|---:|---|---|---|
| Bomba de incendio vencida | 25/11/2026 | 27/11/2026 | 27/11/2026 | 15 dias | Critica | Vermelho | Agir e mitigar |
| Elevador principal | 28/11/2026 | 30/11/2026 | 30/11/2026 | 15 dias | Alta | Laranja | Planejar e comprar |
| Gerador do condominio | 03/12/2026 | 05/12/2026 | 05/12/2026 | 15 dias | Critica | Laranja | Planejar e comprar |
| Limpeza de ralos | 03/12/2026 | 05/12/2026 | 05/12/2026 | 7 dias | Baixa | Laranja | Planejar e comprar |
| Inspecao de CFTV | 20/12/2026 | 22/12/2026 | 22/12/2026 | 15 dias | Media | Verde | Monitorar |
| Pintura da garagem | 15/01/2027 | 17/01/2027 | 15/01/2027 | 15 dias | Baixa | Verde | Monitorar |
| Manutencao sem programacao | em branco | em branco | em branco | 15 dias | Alta | Cinza | Definir prazo |
| Recarga de extintores concluida | 27/11/2026 | 27/11/2026 | 27/11/2026 | 30 dias | Critica | Cinza | Encerrada |
| Lubrificacao de portao cancelada | 30/11/2026 | 30/11/2026 | 30/11/2026 | 7 dias | Baixa | Cinza | Encerrada |
| Subestacao eletrica | 20/12/2026 | 22/12/2026 | 22/12/2026 | 45 dias | Critica | Laranja | Planejar e comprar |

Para validar os filtros, selecione primeiro cada nivel do campo `Semaforo operacional`: `Vermelho`, `Laranja`, `Verde`, `Sem prazo` e `Encerradas`. Depois teste o campo `Criticidade` com `Critica`, `Alta`, `Media` e `Baixa`.

Teste tambem combinacoes:

- `Vermelho` + `Critica`: deve mostrar a bomba de incendio vencida.
- `Laranja` + `Critica`: deve mostrar o gerador e a subestacao eletrica.
- `Verde` + `Baixa`: deve mostrar a pintura da garagem.
- `Sem prazo` + `Alta`: deve mostrar a manutencao sem programacao.
- `Encerradas`: deve mostrar os registros concluidos ou cancelados.

As cores esperadas sao:

- `Vermelho`: data vencida.
- `Laranja`: data dentro da janela de antecedencia.
- `Verde`: data fora da janela de alerta.
- `Cinza`: sem prazo definido ou manutencao encerrada.

Interpretacao operacional:

- `Vermelho`: agir e mitigar imediatamente.
- `Laranja`: planejar, cotar, comprar e agendar.
- `Verde`: monitorar normalmente.
- `Sem prazo`: corrigir o cadastro e definir a proxima data.
- `Encerradas`: manter como historico, sem acao operacional ativa.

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
- Documentos para digitalizacao, armazenamento, indexacao, rastreabilidade e TAG SEO;
- automacoes preventivas;
- painel desktop comercial com menu lateral.

## Documentos

O modulo `Documentos` fica disponivel em:

```text
/documentos/
```

Ele foi incorporado a partir das caracteristicas do projeto `FileOrganizer.zip` e adaptado ao SindCON para uso pelo sindico como organizador de documentos do condominio.

Recursos principais:

- upload de PDFs, imagens digitalizadas, textos, planilhas e documentos Office;
- captura por smartphone quando o navegador permitir camera no campo de arquivo;
- armazenamento local gerenciado em `instance/documentos`;
- miniaturas em `instance/documentos_thumbs`;
- deduplicacao por `sha256`, evitando cadastrar o mesmo arquivo mais de uma vez;
- ID de rastreabilidade no formato `DOC-AAAAMMDD-CONDOMINIO-SEQUENCIAL`;
- titulo, descricao, localizacao fisica/digital e TAGs;
- busca por ID, titulo, descricao, localizacao, TAG e hash;
- indexacao de pasta local com varredura de subpastas;
- detalhe editavel por documento;
- abertura, download, reindexacao e exclusao;
- quantificacao de TAG SEO por frequencia e peso de 1 a 10;
- API autenticada para listar documentos e TAGs.

Variaveis locais:

```text
DOCUMENTS_STORAGE_FOLDER=instance/documentos
DOCUMENTS_THUMBNAIL_FOLDER=instance/documentos_thumbs
```

Fluxo recomendado:

1. Acesse `/documentos/`.
2. Clique em `Digitalizar/Enviar`.
3. Envie um PDF, imagem ou documento ja digitalizado.
4. Preencha `Titulo`, `Localizacao`, `TAGs` e `Descricao`.
5. Use o ID de rastreabilidade para localizar o documento depois.
6. Acesse `TAGs` para ver a quantificacao SEO e os documentos associados.

API autenticada:

```text
GET /documentos/api
GET /documentos/api?q=contrato
GET /documentos/api?tag=fiscal
GET /documentos/api/tags
```

Observacao de producao: em Render, arquivos salvos em `instance/documentos` dependem do filesystem do servico. Para persistencia real entre redeploys/restarts, use disco persistente pago ou migre o armazenamento para nuvem, mantendo no banco apenas metadados e URL do arquivo.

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

## Producao comercial: facial, LGPD, Render e dominio proprio

### Base facial persistente

O fluxo atual nao usa mais o arquivo local abaixo como base principal de producao:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\guest_checkin\db.json
```

Esse arquivo fica apenas como legado do prototipo `ACT_rec.py`. Os novos cadastros faciais sao salvos no banco persistente principal do SindCON, nas tabelas:

```text
facial_guests
facial_access_logs
```

No desenvolvimento local, essas tabelas ficam em:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db
```

No Render, elas ficam no PostgreSQL apontado por:

```text
DATABASE_URL
```

Para importar cadastros antigos do `db.json` local para o banco persistente:

```powershell
.\.venv\Scripts\python.exe -m flask --app app.py import-legacy-facial-json "C:\Users\massa\Documents\SindCON_ERP\instance\guest_checkin\db.json"
```

Antes de publicar, rode migrations localmente:

```powershell
.\.venv\Scripts\python.exe -m flask --app app.py db upgrade
```

No Render, o `Dockerfile` ja executa:

```bash
flask --app wsgi.py db upgrade
```

### Chave para proteger dados faciais

Em producao, configure uma chave exclusiva em `FACIAL_DATA_KEY`. Para gerar uma chave Fernet pelo PowerShell:

```powershell
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

No Render:

1. Abra o Web Service `sindcon`.
2. Entre em `Environment`.
3. Adicione:

```text
FACIAL_DATA_KEY=cole-a-chave-gerada-aqui
FORCE_HTTPS=1
```

Tambem mantenha:

```text
SECRET_KEY=gerada pelo Render ou chave forte
DATABASE_URL=gerada pelo banco PostgreSQL do Blueprint
OPENAI_API_KEY=sua chave OpenAI
```

Sem `FACIAL_DATA_KEY`, o sistema continua funcionando em desenvolvimento, mas producao deve usar essa variavel para proteger fotos faciais.

### Painel administrativo de cadastros faciais

No ERP:

```text
/terceiros/faciais
```

Esse painel permite:

- listar cadastros faciais persistentes;
- verificar versao do consentimento LGPD;
- consultar logs recentes de reconhecimento facial;
- excluir/revogar dados faciais de um prestador.

O fluxo de exclusao marca o cadastro como inativo e remove a foto protegida, mantendo rastreabilidade operacional minima.

### Termo LGPD em PDF

O cadastro facial agora exige aceite LGPD antes da foto. O PDF padrao pode ser aberto em:

```text
/terceiros/convidados/termo-lgpd-facial.pdf
```

No app `CheckIn_SindCON` local:

```text
http://localhost:5050/termo-lgpd-facial.pdf
```

A tela de cadastro facial exibe o checkbox:

```text
Li e aceito o termo LGPD para cadastro facial.
```

Sem o aceite, o cadastro e recusado pelo servidor.

### Politica de privacidade

A politica publica inicial fica em:

```text
/privacidade
```

Ela explica a finalidade do tratamento, o uso de dados sensiveis faciais, a possibilidade de revogacao/exclusao e o caminho administrativo no sistema.

### HTTPS obrigatorio

Em producao, use:

```text
FORCE_HTTPS=1
```

O app respeita o proxy do Render e redireciona requisicoes HTTP para HTTPS. Em desenvolvimento local, deixe:

```text
FORCE_HTTPS=0
```

### Backup automatico

Para SQLite local, gere backup manual com:

```powershell
.\.venv\Scripts\python.exe -m flask --app app.py backup-db
```

Para Render/PostgreSQL:

1. Use plano pago de PostgreSQL para backups gerenciados e recuperacao.
2. No plano free, crie rotina externa com `pg_dump`, pois backups logicos automaticos nao sao garantidos para instancias free.
3. Para backup periodico, configure um Render Cron Job ou automacao externa executando `pg_dump` contra `DATABASE_URL` e salvando em armazenamento externo, como S3, Google Drive empresarial ou outro cofre de backup.

### Separar teste e producao

Ambiente local/teste:

```text
FLASK_ENV=development
FORCE_HTTPS=0
DATABASE_URL=sqlite:///C:/Users/massa/Documents/SindCON_ERP/instance/sindcon.db
```

Ambiente Render/producao:

```text
FLASK_ENV=production
FORCE_HTTPS=1
DATABASE_URL=PostgreSQL do Render
FACIAL_DATA_KEY=chave Fernet exclusiva
SECRET_KEY=chave forte
OPENAI_API_KEY=sua chave OpenAI
```

Nao use a mesma base de teste para clientes reais.

### Dominio proprio pelo Registro.br

Fluxo recomendado:

1. Registre o dominio no Registro.br, por exemplo:

```text
sindcon.com.br
```

2. No Render, abra o Web Service `sindcon`.
3. Va em `Settings` > `Custom Domains`.
4. Adicione:

```text
sindcon.com.br
www.sindcon.com.br
app.sindcon.com.br
```

5. O Render exibira os registros DNS necessarios.
6. No Registro.br, entre no dominio e acesse `CONFIGURAR ZONA DNS` ou `CONFIGURAR ENDERECAMENTO`.
7. Cadastre os registros indicados pelo Render.
8. Remova registros `AAAA` se o Render orientar, para evitar conflito de IPv6.
9. Volte ao Render e aguarde a verificacao do dominio.
10. Quando o dominio estiver verificado, confirme HTTPS ativo.

Para uso comercial, prefira:

```text
https://app.seudominio.com.br
```

e deixe o site institucional/marketing em:

```text
https://seudominio.com.br
```
