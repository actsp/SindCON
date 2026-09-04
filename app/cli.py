import os
import json
import shutil
from datetime import date, timedelta, datetime
from pathlib import Path
from uuid import uuid4
import click
from .extensions import db
from .models import *
from .automation.service import dispatch_webhooks, run_preventive_automation
from .third_parties.facial_repository import upsert_facial_guest

def register_commands(app):
    @app.cli.command("create-admin")
    def create_admin():
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        name = os.getenv("ADMIN_NAME", "Administrador").strip() or "Administrador"
        condo_name = os.getenv("CONDOMINIUM_NAME", "Condominio Principal").strip() or "Condominio Principal"

        if not email:
            raise click.ClickException("Defina ADMIN_EMAIL antes de executar create-admin.")
        if not password:
            raise click.ClickException("Defina ADMIN_PASSWORD antes de executar create-admin.")

        condo = db.session.scalar(db.select(Condominium).where(Condominium.name == condo_name))
        if not condo:
            condo = Condominium(name=condo_name)
            db.session.add(condo)
            db.session.flush()

        user = db.session.scalar(db.select(User).where(User.email == email))
        if user:
            user.name = user.name or name
            user.role = "superadmin"
            user.active = True
            user.condominium_id = user.condominium_id or condo.id
            user.set_password(password)
            click.echo(f"Administrador ja existia e teve acesso redefinido: {email}")
        else:
            user = User(
                condominium_id=condo.id,
                name=name,
                email=email,
                role="superadmin",
                active=True,
            )
            user.set_password(password)
            db.session.add(user)
            click.echo(f"Administrador criado: {email}")

        db.session.commit()

    @app.cli.command("seed")
    def seed():
        db.drop_all(); db.create_all()
        condo=Condominium(name="Residencial Yard Cambuí",cnpj="12.345.678/0001-90",address="Campinas/SP")
        db.session.add(condo);db.session.flush()
        users=[]
        for n,e,r in [("Marina Síndica","sindico@demo.com","sindico"),("Eduardo Zelador","zelador@demo.com","zelador"),("Carlos Técnico","tecnico@demo.com","tecnico"),("Ana Conselho","conselho@demo.com","conselho")]:
            u=User(condominium_id=condo.id,name=n,email=e,role=r,phone="(11) 99999-0000");u.set_password("Demo@123");db.session.add(u);users.append(u)
        db.session.flush()
        locs=[Location(condominium_id=condo.id,name=x) for x in ["Portaria","Salão de festas","Academia","Casa de máquinas","Estacionamento","Torre A"]]
        db.session.add_all(locs);db.session.flush()
        db.session.add_all([
            Unit(condominium_id=condo.id,tower="A",number="101",resident_name="Renata Lima",resident_email="renata@example.com",resident_phone="(19) 99999-1010"),
            Unit(condominium_id=condo.id,tower="A",number="204",resident_name="João Alves",resident_email="joao@example.com",resident_phone="(19) 99999-0204"),
            Unit(condominium_id=condo.id,tower="B",number="302",resident_name="Carla Souza",resident_email="carla@example.com",resident_phone="(19) 99999-0302"),
        ])
        assets=[
            Asset(condominium_id=condo.id,location_id=locs[0].id,name="Portão de serviço",category="Acesso",manufacturer="Garen",qr_token=uuid4().hex),
            Asset(condominium_id=condo.id,location_id=locs[3].id,name="Bomba de recalque",category="Hidráulica",manufacturer="Schneider",qr_token=uuid4().hex),
            Asset(condominium_id=condo.id,location_id=locs[5].id,name="Elevador social",category="Elevador",manufacturer="Atlas",qr_token=uuid4().hex),
            Asset(condominium_id=condo.id,location_id=locs[1].id,name="Ar-condicionado salão",category="Climatização",manufacturer="LG",qr_token=uuid4().hex)
        ];db.session.add_all(assets)
        supps=[Supplier(condominium_id=condo.id,name="TecnoPredial",specialty="Manutenção predial",phone="(11)4000-1234",sla_hours=12,rating=4.7),
               Supplier(condominium_id=condo.id,name="Elevadores Brasil",specialty="Elevadores",phone="(11)4000-5555",sla_hours=4,rating=4.9)]
        db.session.add_all(supps);db.session.flush()
        for pos, (title,cat,status,prio,loc,asset) in enumerate([
            ("Revisão do portão","corretiva","concluida","media",locs[0],assets[0]),("Inspeção elevadores","preventiva","aberta","alta",locs[5],assets[2]),
            ("Iluminação estacionamento","corretiva","concluida","media",locs[4],None),("Pontos de ancoragem","civil","em_andamento","alta",locs[5],None),
            ("Ar-condicionado","preventiva","aguardando_terceiro","media",locs[1],assets[3])], start=1):
            o=WorkOrder(condominium_id=condo.id,location_id=loc.id,asset_id=asset.id if asset else None,author_id=users[0].id,assigned_to_id=users[1].id,
                supplier_id=supps[0].id,title=title,service_type=title,category=cat,description=f"Execução e acompanhamento de {title.lower()}.",priority=prio,status=status,
                kanban_column_id=status,kanban_position=pos,version=1,scheduled_date=date.today()+timedelta(days=3),due_date=date.today()+timedelta(days=7),estimated_cost=350)
            db.session.add(o);db.session.flush();db.session.add(WorkOrderHistory(work_order_id=o.id,user_id=users[0].id,event="OS criada",new_value=status))
        for module,title,prio,status,value in [
            ("pendencia","Trocar luminárias do estacionamento","media","concluida",None),("pendencia","Sem luz de emergência","urgente","aberta",None),
            ("demanda","Atualizar documentação do AVCB","alta","solicitado",None),("compra","Placa de proibido fumar","media","solicitado",80),
            ("compra","Espelho convexo","alta","em_andamento",726.72),("compra","Purificador","media","aprovado",460)]:
            db.session.add(GenericTask(condominium_id=condo.id,module=module,title=title,priority=prio,status=status,estimated_value=value,due_date=date.today()+timedelta(days=10)))
        db.session.add(Incident(condominium_id=condo.id,incident_type="Convivência",status="aberta",priority="alta",occurred_date=date.today(),description="Ruído excessivo após horário permitido.",location="Salão de festas",unit="Apto 101"))
        db.session.add_all([
            PreventivePlan(condominium_id=condo.id,asset_id=assets[0].id,title="Revisão trimestral do portão",frequency_days=90,next_execution=date.today()+timedelta(days=5),checklist="Lubrificação\nFotocélulas\nFim de curso"),
            PreventivePlan(condominium_id=condo.id,asset_id=assets[2].id,title="Inspeção mensal do elevador",frequency_days=30,next_execution=date.today()+timedelta(days=9),checklist="Portas\nNivelamento\nCasa de máquinas")
        ])
        db.session.add_all([KnowledgeBase(condominium_id=condo.id,title="Manual do Portão",category="Manuais",content="Procedimentos de operação e emergência."),
                            KnowledgeBase(condominium_id=condo.id,title="Plano de Emergência",category="Segurança",content="Rotas e responsáveis.")])
        db.session.add(CalendarEvent(condominium_id=condo.id,title="Visita técnica elevadores",event_type="manutenção",start_at=datetime.now()+timedelta(days=2),location="Torre A"))
        db.session.add(WebhookSubscription(condominium_id=condo.id,name="Exemplo n8n",target_url="https://example.com/webhook/sindcon",events=["work_order.created","work_order.status_changed"],active=False))
        db.session.commit();click.echo("ERP populado com dados de demonstração.")

    @app.cli.command("run-automations")
    def run_automations():
        click.echo(f"{run_preventive_automation()} OS preventivas criadas.")

    @app.cli.command("dispatch-webhooks")
    @click.option("--limit", default=50, show_default=True, help="Quantidade maxima de eventos a processar.")
    def dispatch_webhooks_command(limit):
        result = dispatch_webhooks(limit=limit)
        click.echo(f"{result['events']} eventos lidos, {result['delivered']} entregas, {result['failed']} falhas.")

    @app.cli.command("backup-db")
    @click.option("--output-dir", default=None, help="Pasta local para salvar backup quando usar SQLite.")
    def backup_db(output_dir):
        database_url = app.config["SQLALCHEMY_DATABASE_URI"]
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        if database_url.startswith("sqlite:///"):
            db_path = Path(database_url.removeprefix("sqlite:///"))
            target_dir = Path(output_dir or app.instance_path) / "backups"
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / f"sindcon-backup-{timestamp}.db"
            shutil.copy2(db_path, target)
            click.echo(f"Backup SQLite criado em: {target}")
            return
        click.echo(
            "Banco externo detectado. Configure backup automatico no provedor "
            "(Render PostgreSQL) ou use pg_dump em um Cron Job com DATABASE_URL."
        )

    @app.cli.command("import-legacy-facial-json")
    @click.argument("json_path", required=False)
    def import_legacy_facial_json(json_path):
        source = Path(json_path or (Path(app.instance_path) / "guest_checkin" / "db.json"))
        if not source.exists():
            raise click.ClickException(f"Arquivo legado nao encontrado: {source}")
        data = json.loads(source.read_text(encoding="utf-8"))
        imported = 0
        for guest in data.get("guests", []):
            upsert_facial_guest(
                {
                    "nome": guest.get("name"),
                    "email": guest.get("email"),
                    "cpf": guest.get("cpf"),
                    "foto_base64": guest.get("photo"),
                    "consent_accepted": True,
                },
                condominium_id=1,
                ip_address="legacy-import",
                user_agent="flask import-legacy-facial-json",
            )
            imported += 1
        click.echo(f"{imported} cadastro(s) facial(is) importado(s) para o banco persistente.")
