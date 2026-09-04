# Guest Check-in

App full-stack para cadastro de convidados com foto e painel de portaria com reconhecimento facial em tempo real.

## Stack

- React + Vite
- Tailwind CSS
- Node.js + Express
- face-api.js via `@vladmandic/face-api`
- Banco local JSON em `server/data/db.json`

## Funcionalidades

- Cadastro publico para convidado informar Nome, Email, CPF e capturar foto pela camera.
- Cadastro com barra de progresso de salvamento.
- API salva dados e foto Base64 no banco local.
- Login restrito da portaria.
- Painel de portaria abre a camera, carrega convidados cadastrados e compara rostos em tempo real.
- Portaria sincroniza automaticamente a base de convidados a cada 5 segundos.
- Resultado visual: `Liberado` ou `Nao Encontrado`.
- Reset administrativo das bases locais pela portaria.
- Modulo Python `ACT_rec.py` com funcoes exportaveis.

## Instalacao

```powershell
cd C:\Users\massa\Documents\ChatGPT\teachablemachine\guest-checkin
npm install
Copy-Item server\.env.example server\.env
```

Requisitos recomendados:

```text
Node.js 20+
npm 10+
Python 3.10 para testar o modulo ACT_rec.py
```

## Execucao

Suba os tres servidores:

```powershell
npm run dev
```

Antes de subir, o comando executa `npm run free-ports` e libera as portas do projeto:

```text
4000, 5000, 5051
```

O comando inicia:

```text
API Node/Express: http://127.0.0.1:4000
Cadastro React:  http://127.0.0.1:5000
Portaria React:  https://127.0.0.1:5051
```

Tambem e possivel iniciar separadamente:

```powershell
npm run free-ports
npm run dev:server
npm run dev:cadastro
npm run dev:portaria
```

Scripts disponiveis:

```text
npm run dev              Sobe API, Cadastro em HTTP e Portaria em HTTPS
npm run dev:http         Sobe API, Cadastro e Portaria em HTTP legado
npm run dev:https        Sobe API, Cadastro e Portaria com frontend em HTTPS local
npm run dev:smartphone   Alias de npm run dev:https para testes em smartphone
npm run free-ports       Libera as portas 4000, 5000 e 5051
npm run dev:server       Sobe somente a API na porta 4000
npm run dev:cadastro     Sobe somente o Cadastro na porta 5000
npm run dev:portaria     Sobe somente a Portaria em HTTPS na porta 5051
npm run dev:portaria:tunnel
                         Sobe API, Portaria e cria uma URL HTTPS publica temporaria para teste no smartphone
npm run check:portaria:https
                         Confirma se a porta 5051 esta respondendo em HTTPS
npm test                 Executa testes do server e client
npm run build            Gera build de producao do client
```

## URLs Locais

No notebook:

```text
Cadastro: http://127.0.0.1:5000
Portaria: https://127.0.0.1:5051
Login:    https://127.0.0.1:5051/login
API:      http://127.0.0.1:4000/api/health
Status:   http://127.0.0.1:4000/api/status
```

Na rede local, use o IP do computador que esta rodando os servidores:

```text
Cadastro: http://192.168.1.110:5000
Portaria: https://192.168.1.110:5051
API:      http://192.168.1.110:4000/api/health
```

Para descobrir o IP do notebook no Windows:

```powershell
ipconfig
```

Use o IPv4 da rede Wi-Fi ou Ethernet. Exemplo:

```text
192.168.1.110
```

O frontend usa chamadas relativas para `/api`. Em desenvolvimento, o Vite faz proxy interno para `http://127.0.0.1:4000`. Assim, ao abrir pelo celular em `http://192.168.1.110:5000` ou `http://192.168.1.110:5051`, o navegador chama a mesma origem (`:5000/api` ou `:5051/api`) e o servidor Vite encaminha para a API.

Em rede local, o link `Portaria` do menu prefere `https://192.168.1.110:5051`, porque webcam ao vivo nao funciona em HTTP por IP.

## Execucao com HTTPS para Smartphone

Para abrir camera ao vivo na Portaria pelo smartphone, suba o ambiente padrao:

```powershell
npm run dev
```

Tambem funciona o alias explicito:

```powershell
npm run dev:smartphone
```

Depois acesse pelo celular:

```text
Cadastro: https://192.168.1.110:5000
Portaria: https://192.168.1.110:5051
```

Antes de abrir no smartphone, confirme no notebook que a porta 5051 esta realmente em HTTPS:

```powershell
npm run check:portaria:https
```

Resposta esperada:

```json
{"ok":true}
```

O navegador pode exibir um aviso de certificado local. Aceite o certificado para teste em rede local. A API continua sendo acessada por `/api` via proxy do Vite, entao a base permanece disponivel tambem quando a tela e aberta pelo smartphone.

Importante:

- O Cadastro pode usar `Camera do celular` mesmo quando o navegador bloquear webcam ao vivo.
- A Portaria precisa de camera ao vivo para reconhecimento em tempo real.
- Em smartphone, camera ao vivo via `getUserMedia` normalmente exige HTTPS.
- Por isso, a Portaria sobe em HTTPS por padrao com `npm run dev`.
- O HTTPS local do Vite usa certificado de desenvolvimento. Alguns celulares abrem a pagina, mas continuam bloqueando a camera porque o certificado nao e confiavel para o sistema.

Se o modo `Foto frontal` / `Foto traseira` funciona, mas webcam ao vivo nao funciona, use um HTTPS confiavel por tunel:

```powershell
npm run dev:portaria:tunnel
```

O terminal exibira uma URL publica temporaria parecida com:

```text
https://nome-temporario.loca.lt
```

Abra essa URL no smartphone para testar webcam ao vivo. A Portaria continua acessando a API local pelo proxy `/api`, mas o navegador do celular passa a ver uma origem HTTPS com certificado publico.

Teste rapido da API pelo notebook:

```powershell
curl.exe http://127.0.0.1:5000/api/health
curl.exe http://127.0.0.1:5051/api/health
curl.exe http://127.0.0.1:5051/api/status
```

Teste rapido via HTTPS local:

```powershell
curl.exe -k https://127.0.0.1:5000/api/health
curl.exe -k https://127.0.0.1:5051/api/health
curl.exe -k https://192.168.1.110:5051/api/health
```

Resposta esperada:

```json
{"ok":true}
```

Para verificar se a base local foi encontrada, use:

```powershell
curl.exe http://127.0.0.1:5051/api/status
```

Exemplo de resposta:

```json
{
  "ok": true,
  "database": {
    "type": "local-json",
    "guestCount": 1,
    "accessLogCount": 0
  }
}
```

Se `guestCount` for maior que `0`, a base local foi encontrada pelo modulo Portaria.

## Como Testar

### Teste no Notebook

1. Suba o ambiente em HTTP:

```powershell
npm run dev
```

2. Abra o Cadastro:

```text
http://127.0.0.1:5000
```

3. Preencha Nome, Email e CPF.

4. Clique em `Iniciar webcam`, permita a camera no navegador e depois clique em `Capturar webcam`.

5. Clique em `Salvar check-in` e acompanhe a barra de progresso.

6. Abra a Portaria no notebook:

```text
http://127.0.0.1:5051
```

7. Se solicitado, faca login.

Senha padrao:

```text
admin123
```

8. A portaria carrega os convidados cadastrados e compara o rosto da camera em tempo real, exibindo `Liberado` ou `Nao Encontrado`.

### Teste no Smartphone

1. Garanta que notebook e smartphone estejam na mesma rede Wi-Fi.

2. Suba o ambiente:

```powershell
npm run dev
```

3. No smartphone, acesse o Cadastro:

```text
https://192.168.1.110:5000
```

4. Aceite o aviso de certificado local, se o navegador exibir.

5. Preencha Nome, Email e CPF.

6. Capture a foto pela camera e clique em `Salvar check-in`.

7. Abra a Portaria no smartphone:

```text
https://192.168.1.110:5051
```

8. Faca login se solicitado.

Senha padrao:

```text
admin123
```

9. A Portaria deve carregar a base pelo proxy `/api`.

10. A Portaria tenta iniciar a `Camera frontal` por padrao.

11. Para mudar para camera traseira ou outra webcam disponivel, clique em `Alterar camera`.

12. Se a camera ao vivo nao abrir no smartphone, clique em `Alterar camera` e use `Foto frontal` ou `Foto traseira`. Esses botoes usam o mesmo mecanismo nativo do Cadastro (`input capture`) e comparam a foto capturada imediatamente com a base local da Portaria.

13. Se a camera nao abrir, veja o bloco de diagnostico `Camera` na Portaria:

```text
Origem segura: deve estar como sim.
getUserMedia: deve estar como disponivel.
Camera atual: frontal ou traseira.
```

Use `Alterar camera` para testar camera frontal, camera traseira e outras webcams disponiveis.

Use `Foto frontal` e `Foto traseira` dentro de `Alterar camera` quando quiser usar a camera nativa do celular, igual ao fluxo do Cadastro. Nesse modo a Portaria nao fica em video continuo, mas reconhece a pessoa pela foto capturada.

Se `Origem segura` aparecer como `nao`, o celular nao confiou no certificado HTTPS local. Nesse caso, a base pode carregar normalmente, mas a camera sera bloqueada pelo navegador.

Se aparecer erro tecnico `INSECURE_CONTEXT`, `SecurityError` ou `MEDIA_DEVICES_UNAVAILABLE`, use `npm run dev:portaria:tunnel` para testar com HTTPS confiavel.

Se o diagnostico mostrar:

```text
Pagina: http://192.168.1.110:5051
Origem segura: nao
getUserMedia: indisponivel
Erro tecnico: INSECURE_CONTEXT
```

a Portaria foi aberta em HTTP. Webcam ao vivo nao funciona nesse endereco. Pare o servidor atual e rode:

```powershell
npm run dev
```

ou:

```powershell
npm run dev:smartphone
```

Depois abra exatamente:

```text
https://192.168.1.110:5051
```

Se voce estiver no Cadastro pelo smartphone e clicar no menu `Portaria`, o app tenta abrir a Portaria em HTTPS automaticamente quando estiver usando IP de rede local.

Se o certificado local ainda for recusado pelo smartphone, rode:

```powershell
npm run dev:portaria:tunnel
```

e abra a URL HTTPS temporaria exibida no terminal.

Se o smartphone exibir:

```text
Nao foi possivel estabelecer uma conexao segura com este site
ERR_SSL_PROTOCOL_ERROR
```

isso normalmente significa que voce abriu `https://192.168.1.110:5051`, mas o servidor ativo naquela porta esta em HTTP. Pare o terminal com `Ctrl+C`, rode `npm run dev`, aguarde aparecer `Network: https://192.168.1.110:5051/` e teste novamente.

Se aparecer `NotAllowedError`, libere a permissao de camera nas configuracoes do navegador para a URL aberta.

Se aparecer `NotReadableError`, feche outros apps que possam estar usando a camera.

Na tela da Portaria, observe o cartao `Base local`:

```text
Recarregar base agora: forca nova leitura do banco local pela API.
Convidados: quantidade de registros retornados pela API.
Rostos validos: quantidade de fotos em que o face-api conseguiu extrair descritor facial.
API: origem usada pelo frontend. Em desenvolvimento deve aparecer /api (mesma origem).
Banco: tipo e quantidade de registros confirmados diretamente pelo backend.
```

Se aparecer `Convidados: 0`, a API foi acessada, mas nao ha convidados salvos no banco local.

Se aparecer `A base local nao foi carregada`, o problema e autenticacao, API fora do ar, proxy ou rede.

Se aparecer `A base local foi consultada. A camera ao vivo precisa de localhost ou HTTPS aceito pelo navegador`, a base esta acessivel, mas a camera foi bloqueada pelo navegador.

Nos logs do terminal, esta linha confirma que a Portaria encontrou a API e recebeu a base:

```text
GET /api/guests 200
```

Se essa linha aparece e a tela ainda nao atualiza, clique em `Recarregar base agora`. O app tambem sincroniza automaticamente a cada 5 segundos.

Se aparecer `Convidados` maior que `0`, mas `Rostos validos` igual a `0`, refaca o cadastro com rosto frontal, iluminado e ocupando boa parte da foto.

Se a pessoa cadastrada aparecer como candidato mais proximo, mas ainda estiver `Nao Encontrado`, aumente a `Sensibilidade do reconhecimento` na Portaria. O padrao e `0.62`; para testes locais, valores entre `0.62` e `0.72` podem ajudar quando a foto cadastrada e a camera ao vivo estao em iluminacoes diferentes.

### Teste Misto

Tambem e possivel cadastrar pelo smartphone e usar a Portaria no notebook:

```text
Cadastro smartphone: https://192.168.1.110:5000
Portaria notebook:   https://127.0.0.1:5051
```

Ou, em HTTP no notebook:

```text
Cadastro notebook: http://127.0.0.1:5000
Portaria notebook: http://127.0.0.1:5051
```

Se um novo convidado for cadastrado enquanto a Portaria ja estiver aberta, aguarde ate 5 segundos. A base e recarregada automaticamente e o novo rosto fica disponivel para comparacao sem atualizar a pagina.

## Configuracao

Altere em `server/.env`:

```env
PORT=4000
CORS_ORIGIN=http://127.0.0.1:5000,http://localhost:5000,http://127.0.0.1:5051,http://localhost:5051,https://127.0.0.1:5000,https://localhost:5000,https://127.0.0.1:5051,https://localhost:5051
ADMIN_PASSWORD=uma-senha-forte
AUTH_TOKEN=troque-este-token
MAX_PHOTO_CHARS=3000000
```

## Observacoes de Camera

No notebook, use `http://127.0.0.1:5000` ou `http://localhost:5000` para permitir webcam ao vivo no cadastro.

Em smartphone acessando por IP de rede, navegadores modernos podem exigir HTTPS para `getUserMedia`. Por isso o cadastro tambem oferece captura nativa por arquivo/camera do dispositivo, e a Portaria sobe em HTTPS por padrao com `npm run dev`.

Para a Portaria, use no notebook:

```text
https://127.0.0.1:5051
```

O endereco de rede `http://192.168.1.110:5051` nao deve ser usado para camera ao vivo. Para camera ao vivo no smartphone, use `npm run dev` e abra `https://192.168.1.110:5051`.

### Quando HTTPS Local Ainda Bloqueia a Camera

Se `https://192.168.1.110:5051` abre a pagina, mas nao abre camera frontal nem traseira, verifique na Portaria:

```text
Origem segura: sim
getUserMedia: disponivel
```

Se `Origem segura` estiver `nao`, o certificado local nao foi aceito como confiavel pelo smartphone. Solucoes possiveis:

1. Testar a Portaria no notebook em `http://127.0.0.1:5051`, onde `localhost` e aceito como origem segura.
2. Instalar/confiar no certificado local no smartphone.
3. Rodar `npm run dev:portaria:tunnel` e abrir a URL HTTPS temporaria no smartphone.
4. Publicar ou tunelar a Portaria em um HTTPS valido, por exemplo Cloudflare Tunnel, ngrok, Vercel ou outro dominio com certificado confiavel.
5. Em Android/Chrome, conferir em `Configuracoes do site` se a permissao de camera para a URL aberta esta como permitida.

Se `Origem segura` estiver `sim`, mas a camera nao abrir:

1. Feche outros apps que possam estar usando a camera.
2. Remova o bloqueio de camera nas permissoes do navegador.
3. Clique em `Alterar camera` e teste as opcoes ao vivo.
4. Clique em `Alterar camera` e teste `Foto frontal` ou `Foto traseira`, que usa o mesmo acesso a camera do Cadastro.
5. Recarregue a pagina com a permissao ja liberada.

## Acesso Pela Rede Local

Se o smartphone nao abrir `http://192.168.1.110:5000`, `https://192.168.1.110:5000`, `http://192.168.1.110:5051` ou `https://192.168.1.110:5051`:

1. Confirme que notebook e smartphone estao na mesma rede.
2. Confirme o IP atual com `ipconfig`.
3. Verifique se o Windows Firewall permitiu conexoes para Node.js.
4. Mantenha o terminal do `npm run dev` aberto.
5. Teste no notebook:

```powershell
curl.exe http://127.0.0.1:5000/api/health
curl.exe http://127.0.0.1:5051/api/health
```

6. Para HTTPS, teste:

```powershell
curl.exe -k https://127.0.0.1:5000/api/health
curl.exe -k https://127.0.0.1:5051/api/health
```

Se a API responder `{"ok":true}` no notebook, mas o celular nao acessar, o problema costuma estar na rede local, firewall ou bloqueio do certificado pelo navegador.

## Erro de Porta Ocupada

Se aparecer erro como:

```text
EADDRINUSE: address already in use
Port 5000 is already in use
Port 5051 is already in use
```

execute:

```powershell
npm run free-ports
npm run dev
```

Isso encerra os processos que estiverem usando as portas `4000`, `5000` e `5051`.

## Modelos Faciais

Os modelos do face-api sao carregados por CDN:

```text
https://cdn.jsdelivr.net/npm/@vladmandic/face-api/model
```

Para operacao offline, baixe esses modelos para `client/public/models` e ajuste `MODEL_URL` em `client/src/services/faceService.js`.

## Testes e Build

```powershell
npm test
npm run build --workspace client
npm audit --workspaces
```

Teste do modulo Python:

```powershell
py -3.10 -m unittest test_ACT_rec.py
```

## Reset de Dados

Na tela da Portaria, use o cartao `Manutencao` e clique em `Resetar todas as bases`.

A acao exige confirmacao digitando:

```text
RESETAR
```

O reset apaga convidados, fotos Base64 e logs do banco local `server/data/db.json`.

## Modulo Python Para Exportacao

As principais funcoes de usuario tambem foram concentradas em:

```text
ACT_rec.py
```

Exemplo de uso em outro projeto Python:

```python
import ACT_rec

cadastro = ACT_rec.cadastrar_convidado(
    nome="Maria Silva",
    email="maria@example.com",
    cpf="123.456.789-00",
    foto_base64="data:image/jpeg;base64,...",
)

sessao = ACT_rec.login_portaria("admin123")
base = ACT_rec.carregar_portaria(sessao.token)
ACT_rec.registrar_acesso_portaria(sessao.token, status="allowed", guest_id=cadastro["guest"]["id"])
```

Funcoes principais:

- `cadastrar_convidado`
- `login_portaria`
- `carregar_portaria`
- `listar_convidados`
- `registrar_acesso_portaria`
- `comparar_descritores_faciais`
- `resetar_todas_bases`

## Proximas Evolucoes

- Trocar banco local por Supabase/Firebase.
- JWT assinado com expiracao.
- Auditoria completa de acessos.
- Tela administrativa para convidados.
- Deploy com HTTPS.
