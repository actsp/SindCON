from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(r"C:\Users\massa\.codex\visualizations\2026\07\17\019f70e7-c843-73f1-b071-f741ce55b2b6\pdf") / "ROTEIRO PARA PUBLICAÇÃO.PDF"
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
NAVY = colors.HexColor("#173B7A")
BLUE = colors.HexColor("#2456A6")
LIGHT = colors.HexColor("#F4F7FB")
TEXT = colors.HexColor("#243041")
MUTED = colors.HexColor("#617083")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=25, leading=31, alignment=TA_CENTER, textColor=NAVY, spaceAfter=12))
styles.add(ParagraphStyle(name="CoverSubtitle", parent=styles["Normal"], fontName="Helvetica", fontSize=12, leading=18, alignment=TA_CENTER, textColor=MUTED, spaceAfter=8))
styles.add(ParagraphStyle(name="H1Custom", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=17, leading=22, textColor=NAVY, spaceBefore=8, spaceAfter=10))
styles.add(ParagraphStyle(name="H2Custom", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=9, spaceAfter=5))
styles.add(ParagraphStyle(name="BodyCustom", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.5, leading=14, textColor=TEXT, spaceAfter=6))
styles.add(ParagraphStyle(name="SmallCustom", parent=styles["BodyText"], fontName="Helvetica", fontSize=8, leading=11, textColor=MUTED, spaceAfter=4))
styles.add(ParagraphStyle(name="TableHeader", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=8, leading=11, textColor=colors.white, spaceAfter=0))
styles.add(ParagraphStyle(name="CodeCustom", parent=styles["Code"], fontName="Courier-Bold", fontSize=8.2, leading=11, textColor=colors.white, leftIndent=4, rightIndent=4))

def p(text, style="BodyCustom"):
    return Paragraph(text, styles[style])

def code(text):
    block = Table([[Preformatted(text.strip("\n"), styles["CodeCustom"])]], colWidths=[174 * mm])
    block.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0B1220")),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#263B5A")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return block

def section(title, number):
    return [Paragraph(f"{number}. {title}", styles["H1Custom"]), Spacer(1, 2)]

def make_table(data, widths):
    rows = []
    for row_index, row in enumerate(data):
        style = "TableHeader" if row_index == 0 else "SmallCustom"
        rows.append([cell if hasattr(cell, "wrap") else p(str(cell), style) for cell in row])
    result = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D9E2EF")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return result

def footer(canvas, document):
    canvas.saveState()
    width, _ = A4
    canvas.setStrokeColor(colors.HexColor("#D9E2EF"))
    canvas.line(18 * mm, 15 * mm, width - 18 * mm, 15 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "SindCON_ERP - Roteiro de publicação do protótipo")
    canvas.drawRightString(width - 18 * mm, 10 * mm, f"Página {document.page}")
    canvas.restoreState()

doc = BaseDocTemplate(str(OUTPUT), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=16 * mm, bottomMargin=22 * mm, title="ROTEIRO PARA PUBLICAÇÃO", author="Massaki de O. Igarashi (ACT - SP)")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
doc.addPageTemplates([PageTemplate(id="default", frames=frame, onPage=footer)])
story = []

story.extend([Spacer(1, 35 * mm), p("SINDCON_ERP", "CoverTitle"), p("ROTEIRO PARA PUBLICAÇÃO", "CoverTitle"), p("GitHub + Supabase PostgreSQL + Render Docker + Registro.br", "CoverSubtitle"), Spacer(1, 12 * mm), make_table([["Objetivo", "Disponibilizar um protótipo funcional e seguro do SindCON_ERP na nuvem."], ["Roteiro validado", "Fluxo baseado nos problemas encontrados e nas correções que funcionaram."], ["Ambiente", "Windows PowerShell / terminal integrado do VS Code."], ["Versão", "Beta: nov/2026"]], [38 * mm, 112 * mm]), Spacer(1, 18 * mm), p("Desenvolvido por: Massaki de O. Igarashi (ACT - SP) (Beta: nov/2026)", "CoverSubtitle"), PageBreak()])

story.extend(section("Verificar usuário atual e autenticar no GitHub", 1))
story.append(p("Abra o terminal do VS Code e entre na pasta correta do projeto."))
story.append(code(r'''cd "C:\Users\massa\Documents\SindCON_ERP"
gh auth status
git config --global user.name
git config --global user.email
git remote -v'''))
story.append(p("O comando <b>git config</b> identifica o autor dos commits. O comando <b>gh auth</b> controla a conta autenticada no GitHub. São configurações diferentes."))
story.append(p("Faça logoff da conta antiga:", "H2Custom"))
story.append(code("gh auth logout --hostname github.com"))
story.append(p("Se houver múltiplas contas cadastradas:"))
story.append(code("gh auth status\ngh auth logout --hostname github.com --user USUARIO_ANTIGO"))
story.append(p("Se o Windows continuar usando credenciais antigas, remova a credencial do GitHub no Gerenciador de Credenciais do Windows. Também é possível usar:", "SmallCustom"))
story.append(code("cmdkey /list | findstr /i github\ncmdkey /delete:git:https://github.com"))
story.append(p("Entre com a nova conta pelo navegador:", "H2Custom"))
story.append(code("gh auth login --hostname github.com --git-protocol https --web\ngh auth status"))
story.append(p("Escolha GitHub.com, HTTPS e login pelo navegador. Não digite senha ou token diretamente em comandos."))
story.append(PageBreak())

story.extend(section("Limpar segredos e configurar o repositório remoto", 2))
story.append(p("O GitHub bloqueia pushes que contenham chaves OpenAI. Se aparecer GH013 ou Push Protection, primeiro revogue a chave exposta no painel da OpenAI. Não use o link de desbloqueio para liberar uma chave comprometida."))
story.append(code(r'''Remove-Item -LiteralPath ".\novo 1.txt" -Force
Add-Content .gitignore "novo 1.txt"
python -m pip install git-filter-repo
git filter-repo --path "novo 1.txt" --invert-paths --force'''))
story.append(p("Configure a identidade apenas neste projeto:"))
story.append(code('git config --local user.name "NOME DA NOVA CONTA"\ngit config --local user.email "EMAIL_DA_NOVA_CONTA"'))
story.append(p("Configure o remoto do repositório correto. Não mantenha um remoto antigo como <b>actsp/SindCON.git</b> se o destino for outro repositório."))
story.append(code("git remote set-url origin https://github.com/NOVO_USUARIO/SindCON_ERP.git\ngit remote -v\ngit branch -M main"))
story.append(p("Verifique que nenhum segredo real foi versionado. O arquivo <b>.env</b> deve permanecer ignorado; use apenas placeholders no <b>.env.example</b>."))
story.append(code('git add .gitignore\ngit commit -m "Remove arquivo com credencial exposta"\ngit status\ngit push -u origin main'))
story.append(p("Confirme no GitHub que <b>render.yaml</b> aparece na raiz da branch <b>main</b>. A estrutura esperada inclui render.yaml, Dockerfile, requirements.txt, app.py e wsgi.py."))
story.append(PageBreak())

story.extend(section("Criar o PostgreSQL no Supabase", 3))
story.append(p("No painel do Supabase, crie um projeto chamado <b>sindcon-erp</b>, escolha a região mais próxima dos usuários e defina uma senha forte para o banco."))
story.append(p("Na configuração inicial de Data access, para o SindCON_ERP atual, use:"))
story.append(make_table([["Opção", "Escolha"], ["Enable Data API", "Desmarcar"], ["Grant API access to new tables automatically", "Desmarcar"], ["Enable RLS on new tables automatically", "Desmarcar"]], [75 * mm, 75 * mm]))
story.append(p("O ERP usa Flask + SQLAlchemy diretamente no PostgreSQL pela variável <b>DATABASE_URL</b>. Não há necessidade de expor as tabelas para o navegador neste protótipo."))
story.append(p("Copie a conexão IPv4 pelo caminho <b>Connect → Pooler → Session mode → port 5432</b>. O formato será semelhante a:"))
story.append(code("postgresql://postgres.PROJECT_REF:SENHA@aws-0-REGIAO.pooler.supabase.com:5432/postgres"))
story.append(p("Se a senha tiver caracteres especiais, faça URL encoding. Não publique a string no GitHub."))
story.append(PageBreak())

story.extend(section("Criar o Web Service Docker no Render", 4))
story.append(p("No Render, selecione <b>New → Blueprint</b>, conecte a conta GitHub correta e selecione o repositório SindCON_ERP na branch <b>main</b>."))
story.append(make_table([["Campo", "Valor correto"], ["Blueprint Name", "sindcon-erp"], ["Branch", "main"], ["Blueprint Path", "render.yaml"], ["Runtime", "Docker"], ["Plan", "Free para protótipo"]], [55 * mm, 95 * mm]))
story.append(p("Se aparecer <b>Blueprint file render.yaml not found</b>, verifique se o arquivo foi enviado para a branch main e está na raiz do GitHub. Não use um caminho do computador."))
story.append(p("O Dockerfile instala Tesseract OCR e inicia Gunicorn."))
story.append(PageBreak())

story.extend(section("Configurar variáveis e migrations", 5))
story.append(p("Na tela <b>Specified configurations</b>, preencha as variáveis secretas:"))
story.append(make_table([["Variável", "Valor"], ["FACIAL_DATA_KEY", "Chave gerada com Fernet; preservar permanentemente."], ["OPENAI_API_KEY", "Chave atual da OpenAI, sem aspas e sem Bearer."], ["ADMIN_EMAIL", "E-mail que será usado no login."], ["ADMIN_PASSWORD", "Senha forte do administrador."], ["DATABASE_URL", "Session Pooler IPv4 do Supabase, porta 5432."]], [48 * mm, 102 * mm]))
story.append(p("Gere a chave facial no ambiente local:"))
story.append(code(r'''cd "C:\Users\massa\Documents\SindCON_ERP"
.\.venv\Scripts\Activate.ps1
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'''))
story.append(p("Não utilize a senha do banco como senha administrativa. Não coloque nenhuma dessas variáveis no GitHub."))
story.append(p("O Dockerfile executa migrations e criação idempotente do administrador. Se precisar executar manualmente no Shell do Render:"))
story.append(code("flask --app wsgi.py db upgrade\nflask --app wsgi.py create-admin"))
story.append(p("Verifique a aplicação:"))
story.append(code("https://SEU_SERVICO.onrender.com/api/health"))
story.append(PageBreak())

story.extend(section("Adicionar domínio personalizado no Render", 6))
story.append(p("No Web Service, acesse <b>Settings → Custom Domains → Add Custom Domain</b>. Para usar um subdomínio, informe o hostname completo:"))
story.append(code("sindcon.actsp.com.br"))
story.append(p("Se o Render mostrar um Target value, copie exatamente o hostname do serviço, por exemplo <b>sindcon.onrender.com</b>. Não adivinhe o nome e não inclua https://."))
story.append(p("A opção recomendada é usar subdomínio, pois o domínio principal <b>actsp.com.br</b> e <b>www.actsp.com.br</b> podem já estar sendo usados por outro site."))
story.append(PageBreak())

story.extend(section("Configurar CNAME ou A no Registro.br", 7))
story.append(p("No Registro.br, abra o domínio e entre em <b>Configurar zona DNS → Modo avançado</b>. Se a tela mostrar apenas Servidor DNS, Endereço IPv4 e IPv6, você está na tela de delegação, não na zona de registros."))
story.append(p("Para o subdomínio SindCON, crie somente este registro:"))
story.append(make_table([["Tipo", "Nome/Hostname", "Destino/Target"], ["CNAME", "sindcon.actsp.com.br", "SEU_SERVICO.onrender.com"]], [28 * mm, 62 * mm, 60 * mm]))
story.append(p("No Registro.br, se o campo Nome aceitar apenas o rótulo, use <b>sindcon</b>. Não altere o A já existente de <b>www.actsp.com.br</b>. Não coloque IP em CNAME."))
story.append(p("Para o domínio raiz, somente se ele realmente for destinado ao SindCON, utilize:"))
story.append(code("Tipo: A\nNome: vazio ou @\nEndereço IPv4: 216.24.57.1"))
story.append(p("Não crie A, AAAA e CNAME simultaneamente para <b>sindcon.actsp.com.br</b>. Remova AAAA conflitante e verifique registros CAA se existirem."))
story.append(p("Depois de salvar, volte ao Render e clique em <b>Verify</b>. Teste a resolução:"))
story.append(code("Resolve-DnsName sindcon.actsp.com.br -Type CNAME\nnslookup -type=CNAME sindcon.actsp.com.br 8.8.8.8"))
story.append(p("O resultado esperado deve apontar para o hostname onrender.com do serviço. A propagação pode levar minutos ou mais, dependendo do cache DNS."))
story.append(PageBreak())

story.extend(section("Checklist final", 8))
for item in [
    "Conta GitHub antiga desconectada e nova conta autenticada com gh auth status.",
    "Chave OpenAI exposta revogada e removida de todo o histórico Git.",
    "Remote origin aponta para o repositório GitHub correto.",
    "render.yaml está na raiz da branch main.",
    "Supabase criado e DATABASE_URL usa Session Pooler IPv4 na porta 5432.",
    "FACIAL_DATA_KEY foi gerada e armazenada com segurança.",
    "OPENAI_API_KEY, ADMIN_EMAIL e ADMIN_PASSWORD cadastradas como secrets no Render.",
    "Build Docker concluído e /api/health respondendo status ok.",
    "Migrations executadas sem erro.",
    "Hostname personalizado adicionado no Render.",
    "CNAME configurado no Registro.br sem conflito A/AAAA.",
    "Domínio validado no Render e HTTPS ativo.",
]:
    story.append(p(f"[  ] {item}"))
story.append(Spacer(1, 10))
story.append(p("Referências oficiais: Render Custom Domains, Render Docker, Supabase Connect to Postgres e Registro.br Características Técnicas.", "SmallCustom"))
story.append(p("Desenvolvido por: Massaki de O. Igarashi (ACT - SP) (Beta: nov/2026)", "SmallCustom"))
doc.build(story)
print(OUTPUT)
