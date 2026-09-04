# CheckIn_SindCON

Aplicativo de Check-In e Check-Out para prestadores cadastrados no modulo `Terceiros` do SindCON_ERP.

O app permite:

- consulta manual por `e-mail` e `CPF`;
- leitura de QR Code do prestador;
- reconhecimento facial usando a base do fluxo `guest-checkin-essential-export.zip` incorporada ao projeto via `ACT_rec.py`;
- registro de Check-In e Check-Out na tabela `third_party_checkins`.

## Executar Localmente

No PowerShell, a partir da pasta principal do SindCON:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
```

Se ainda nao fez isso no ERP, instale as dependencias:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Atualize o banco do ERP antes de abrir o Check-In:

```powershell
.\.venv\Scripts\python.exe -m flask --app app.py db upgrade
```

Execute o app:

```powershell
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

Depois acesse:

```text
http://localhost:5050
```

Com o comando geral do projeto:

```powershell
cd "C:\Users\massa\Documents\SindCON_ERP"
npm run dev
```

o `CheckIn_SindCON` tambem sobe automaticamente em:

```text
http://localhost:5050
```

## Banco de Dados

Por padrao, o app usa o banco principal do SindCON_ERP:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db
```

Para apontar para outro banco:

```powershell
$env:CHECKIN_DATABASE_PATH="D:\Bancos\SindCON\sindcon.db"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

Nao copie literalmente `C:\caminho\para\sindcon.db`; esse texto e apenas exemplo de caminho.

Para usar outra porta:

```powershell
$env:CHECKIN_PORT="5051"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

## Corrigir `unable to open database file`

Se aparecer:

```text
sqlite3.OperationalError: unable to open database file
```

confira se `CHECKIN_DATABASE_PATH` aponta para um arquivo real:

```powershell
echo $env:CHECKIN_DATABASE_PATH
```

Para voltar ao banco padrao do SindCON_ERP:

```powershell
Remove-Item Env:\CHECKIN_DATABASE_PATH -ErrorAction SilentlyContinue
cd "C:\Users\massa\Documents\SindCON_ERP"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

Ou force o caminho correto:

```powershell
$env:CHECKIN_DATABASE_PATH="C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db"
.\.venv\Scripts\python.exe .\CheckIn_SindCON\app.py
```

## Fluxo de Uso

1. Cadastre o prestador no ERP em `/terceiros/`.
2. Informe `e-mail` e `CPF` no cadastro do prestador.
3. Abra `http://localhost:5050`.
4. O prestador digita `e-mail` e `CPF`.
5. Se o cadastro existir, o app mostra nome, horario de entrada, horario de saida e servico.
6. Clique em `Check-In` para registrar entrada.
7. Clique em `Check-Out` para registrar saida quando existir Check-In aberto.

## Check-In por QR Code

1. No modulo `Terceiros`, gere ou baixe o QR Code do prestador.
2. Abra o `CheckIn_SindCON` em `http://localhost:5050`.
3. Use `Importar QR Code` ou `Tirar foto do QR Code`.
4. Quando o QR Code for validado, o app preenche `e-mail` e `CPF` automaticamente.
5. Confirme o `Check-In`.

## Check-In por Reconhecimento Facial

O reconhecimento facial usa as funcoes do arquivo:

```text
C:\Users\massa\Documents\SindCON_ERP\app\third_parties\guest_checkin\ACT_rec.py
```

Base facial persistente:

```text
C:\Users\massa\Documents\SindCON_ERP\instance\sindcon.db
Tabelas: facial_guests e facial_access_logs
```

Para usar:

1. Cadastre o prestador no modulo `Terceiros` com `e-mail` e `CPF`.
2. No modulo `Terceiros`, clique no botao `Link de Cadastro` da linha do prestador.
3. O link abre `http://localhost:5050/cadastro-facial` com `Nome`, `email` e `CPF` ja preenchidos.
4. O prestador abre o termo LGPD em PDF, aceita o consentimento, ativa a camera ou envia uma foto e salva o cadastro facial.
5. Abra `http://localhost:5050`.
6. Em `Leitura por reconhecimento facial`, clique em `Atualizar base facial`.
7. Use `Iniciar camera facial` ou `Enviar foto facial`.
8. Se o rosto for reconhecido, o app registra o Check-In automaticamente.

Observacoes:

- o CPF da base facial pode estar com ou sem mascara; o CheckIn normaliza os digitos antes de consultar `Terceiros`;
- o arquivo legado `instance\guest_checkin\db.json` nao e mais a base principal de producao;
- a camera ao vivo funciona em `localhost`; no smartphone conectado por IP da rede, use HTTPS ou a opcao `Enviar foto facial`;
- a biblioteca facial e carregada no navegador via CDN `@vladmandic/face-api`;
- o servidor Flask usa `comparar_descritores_faciais` do `ACT_rec.py` para validar o melhor reconhecimento recebido pelo navegador.

### Usar camera do smartphone na mesma rede Wi-Fi

Navegadores de smartphone bloqueiam `navigator.mediaDevices.getUserMedia` quando a pagina e aberta por HTTP em IP de rede, como:

```text
http://192.168.1.110:5050
```

Para testar a camera ao vivo localmente, suba o CheckIn em HTTPS:

```powershell
$env:CHECKIN_HTTPS="1"
$env:CHECKIN_PUBLIC_BASE_URL="https://192.168.1.110:5050"
npm run dev
```

No smartphone, abra:

```text
https://192.168.1.110:5050
```

Como o certificado local e autoassinado, o navegador pode exibir aviso de seguranca. Aceite apenas em teste local. Em producao, use a URL HTTPS real do Render ou do seu dominio.

Se mesmo usando `https://192.168.1.110:5050` a tela continuar informando que a camera exige HTTPS, o smartphone nao considerou o certificado local como confiavel. Isso e comum em Chrome/Safari mobile com certificado autoassinado.

Opcoes:

1. Use `Tirar/Enviar foto facial` para teste local. No Samsung/Chrome, esse botao abre a camera nativa do celular via seletor de arquivo.
2. Use a URL HTTPS real do Render ou do dominio proprio.
3. Gere certificado confiavel para o IP/host e configure:

```powershell
$env:CHECKIN_SSL_CERT="C:\caminho\para\cert.pem"
$env:CHECKIN_SSL_KEY="C:\caminho\para\key.pem"
$env:CHECKIN_PUBLIC_BASE_URL="https://192.168.1.110:5050"
npm run dev
```
