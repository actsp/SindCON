from datetime import date, datetime, time, timedelta
from io import BytesIO
from re import sub
from urllib.parse import urlencode
from xml.sax.saxutils import escape

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..extensions import db
from ..models import Condominium, FacialAccessLog, FacialGuest, Supplier, ThirdPartyCheckIn, ThirdPartyWorker
from ..pdf_utils import NumberedCanvas, pdf_logo_flowable
from ..timezone import local_now
from .facial_repository import delete_facial_guest, find_any_facial_guest_by_public_id
from .guest_checkin.controllers import register_guest_checkin_routes

third_parties_bp = Blueprint("third_parties", __name__)
register_guest_checkin_routes(third_parties_bp)

SERVICE_TYPES = ["Gestão", "Vigilante", "Portaria", "ASG", "Outros"]
WEEKDAY_FIELDS = [
    "works_monday",
    "works_tuesday",
    "works_wednesday",
    "works_thursday",
    "works_friday",
    "works_saturday",
    "works_sunday",
]
WEEKDAY_LABELS = [
    "Monday (segunda-feira)",
    "Tuesday (terca-feira)",
    "Wednesday (quarta-feira)",
    "Thursday (quinta-feira)",
    "Friday (sexta-feira)",
    "Saturday (sabado)",
    "Sunday (domingo)",
]
ABSENCE_REPORT_STATUSES = {"Ausencia/Falta", "Em Ferias"}
TIME_PUNCH_TOLERANCE_MINUTES = 5


def checkin_registration_base_url():
    configured = (current_app.config.get("CHECKIN_PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if configured:
        return f"{configured}/cadastro-facial"
    host = (request.host or "127.0.0.1:5000").split(":", 1)[0]
    return f"{request.scheme}://{host}:5050/cadastro-facial"


def checkin_registration_url(worker):
    query = urlencode(
        {
            "id": worker_public_id(worker),
            "nome": worker.provider_name or "",
            "email": worker.email or "",
            "cpf": worker.cpf or "",
        }
    )
    return f"{checkin_registration_base_url()}?{query}"


def worker_public_id(worker):
    return worker.worker_code or str(worker.id or "")


def next_worker_code():
    workers = db.session.scalars(
        db.select(ThirdPartyWorker).where(ThirdPartyWorker.condominium_id == current_user.condominium_id)
    ).all()
    numeric_codes = []
    used_codes = set()
    for worker in workers:
        code = normalize_worker_code(worker.worker_code)
        if not code:
            continue
        used_codes.add(code)
        if code.isdigit():
            numeric_codes.append(int(code))
    candidate = (max(numeric_codes) + 1) if numeric_codes else (len(workers) + 1)
    while str(candidate) in used_codes:
        candidate += 1
    return str(candidate)


def list_condominiums():
    return db.session.scalars(db.select(Condominium).order_by(Condominium.name)).all()


def selected_condominium_id():
    raw_value = request.args.get("condominium_id") or current_user.condominium_id
    try:
        return int(raw_value)
    except (TypeError, ValueError):
        return current_user.condominium_id


def selected_monitoring_date():
    raw_value = request.args.get("work_date")
    if not raw_value:
        return local_now().date()
    try:
        return date.fromisoformat(raw_value)
    except ValueError:
        return local_now().date()


def parse_date_arg(name, fallback):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except (TypeError, ValueError):
        return fallback


def selected_report_date_range():
    if request.args.get("date_from") or request.args.get("date_to"):
        fallback = selected_monitoring_date()
        start = parse_date_arg("date_from", fallback)
        end = parse_date_arg("date_to", fallback)
        if start > end:
            start, end = end, start
        return start, end
    work_date = selected_monitoring_date()
    return work_date, work_date


def iter_dates(start, end):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def weekday_field_for_date(work_date):
    return WEEKDAY_FIELDS[work_date.weekday()]


def weekday_label_for_date(work_date):
    return WEEKDAY_LABELS[work_date.weekday()]


def monitoring_reference_datetime(work_date):
    now = local_now()
    if work_date == now.date():
        return now
    if work_date < now.date():
        return datetime.combine(work_date, time.max)
    return datetime.combine(work_date, time.min)


def due_datetime(work_date, scheduled_time):
    if not scheduled_time:
        return None
    return datetime.combine(work_date, scheduled_time) + timedelta(minutes=TIME_PUNCH_TOLERANCE_MINUTES)


def is_worker_due_for_checkin(worker, work_date, reference_dt):
    entry_due = due_datetime(work_date, worker.entry_time)
    return True if entry_due is None else reference_dt >= entry_due


def is_worker_checkout_overdue(worker, work_date, reference_dt):
    exit_due = due_datetime(work_date, worker.exit_time)
    return False if exit_due is None else reference_dt > exit_due


def parse_time_field(name):
    raw_value = (request.form.get(name) or "").strip()
    if not raw_value:
        return None
    return time.fromisoformat(raw_value)


def supplier_for_current_condominium(supplier_id):
    if not supplier_id:
        return None
    supplier = db.session.get(Supplier, int(supplier_id))
    if not supplier or supplier.condominium_id != current_user.condominium_id:
        raise ValueError("Empresa contratada invalida.")
    return supplier


def get_worker_or_404(worker_id):
    worker = db.session.get(ThirdPartyWorker, worker_id)
    if not worker or worker.condominium_id != current_user.condominium_id:
        abort(404)
    return worker


def worker_vcard(worker):
    name = worker.provider_name or "Prestador SindCON"
    email = worker.email or ""
    cpf = worker.cpf or ""
    worker_code = worker.worker_code or str(worker.id)
    return "\n".join([
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{name}",
        f"FN:{name}",
        f"EMAIL:{email}",
        f"NOTE:{cpf}",
        f"ORG:{worker_company(worker)}",
        f"TITLE:{worker.service_type or 'Prestador'}",
        f"X-SINDCON-WORKER-ID:{worker.id}",
        f"X-SINDCON-WORKER-CODE:{worker_code}",
        "END:VCARD",
    ])


def qrcode_filename(worker):
    base = sub(r"[^A-Za-z0-9_-]+", "-", worker.provider_name or f"prestador-{worker.id}").strip("-")
    return f"qrcode-terceiro-{worker.id}-{base or 'prestador'}.png"


def worker_qrcode_png(worker):
    image = qrcode.make(worker_vcard(worker))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def normalize_worker_code(value):
    return " ".join(str(value or "").strip().split()) or None


def ensure_unique_worker_code(worker_code, worker_id=None):
    if not worker_code:
        return
    query = db.session.query(ThirdPartyWorker).filter_by(
        condominium_id=current_user.condominium_id,
        worker_code=worker_code,
    )
    if worker_id:
        query = query.filter(ThirdPartyWorker.id != worker_id)
    if query.first():
        raise ValueError("Este ID de terceiro ja esta em uso.")


def apply_worker_form(worker):
    worker_code = normalize_worker_code(request.form.get("worker_code")) or next_worker_code()
    provider_name = (request.form.get("provider_name") or "").strip()
    service_type = (request.form.get("service_type") or "Outros").strip()
    supplier_id = (request.form.get("supplier_id") or "").strip()

    if not provider_name:
        raise ValueError("Informe o nome do prestador.")
    if service_type not in SERVICE_TYPES:
        raise ValueError("Selecione um servico valido.")
    ensure_unique_worker_code(worker_code, worker.id)

    supplier = supplier_for_current_condominium(supplier_id)
    worker.worker_code = worker_code
    worker.provider_name = provider_name
    worker.cpf = (request.form.get("cpf") or "").strip() or None
    worker.email = (request.form.get("email") or "").strip().lower() or None
    worker.entry_time = parse_time_field("entry_time")
    worker.exit_time = parse_time_field("exit_time")
    worker.service_type = service_type
    worker.supplier_id = supplier.id if supplier else None
    worker.observation = (request.form.get("observation") or "").strip() or None
    worker.ferias = bool(request.form.get("ferias"))
    for field in WEEKDAY_FIELDS:
        setattr(worker, field, bool(request.form.get(field)))


def list_suppliers():
    return db.session.scalars(
        db.select(Supplier)
        .where(Supplier.condominium_id == current_user.condominium_id, Supplier.active.is_(True))
        .order_by(Supplier.name)
    ).all()


def worker_company(worker):
    return worker.supplier.name if worker.supplier else "-"


def worker_schedule(worker):
    entry = worker.entry_time.strftime("%H:%M") if worker.entry_time else "-"
    exit_time = worker.exit_time.strftime("%H:%M") if worker.exit_time else "-"
    return entry, exit_time


def checkin_time(value):
    if not value:
        return "-"
    if isinstance(value, str):
        return value[11:16] if len(value) >= 16 else value
    return value.strftime("%H:%M")


def worker_payload(worker, checkin=None, work_date=None, reference_dt=None):
    entry, exit_time = worker_schedule(worker)
    return {
        "worker": worker,
        "worker_id": worker.id,
        "name": worker.provider_name,
        "service": worker.service_type,
        "company": worker_company(worker),
        "scheduled_entry": entry,
        "scheduled_exit": exit_time,
        "check_in": checkin_time(checkin.check_in) if checkin else "-",
        "check_out": checkin_time(checkin.check_out) if checkin else "-",
        "observation": checkin.observation if checkin and checkin.observation else None,
        "ferias": bool(worker.ferias),
        "checkout_overdue": (
            is_worker_checkout_overdue(worker, work_date, reference_dt)
            if checkin and not checkin.check_out and work_date and reference_dt
            else False
        ),
    }


def pdf_cell(value, style):
    return Paragraph(escape(str(value or "-")), style)


def condominium_or_404(condominium_id):
    condominium = db.session.get(Condominium, condominium_id)
    if not condominium:
        abort(404)
    return condominium


def monitoring_data(condominium_id, work_date):
    day_start = datetime.combine(work_date, time.min)
    day_end = day_start + timedelta(days=1)
    weekday_field = weekday_field_for_date(work_date)
    reference_dt = monitoring_reference_datetime(work_date)
    workers = db.session.scalars(
        db.select(ThirdPartyWorker)
        .where(
            ThirdPartyWorker.condominium_id == condominium_id,
            getattr(ThirdPartyWorker, weekday_field).is_(True),
        )
        .order_by(ThirdPartyWorker.provider_name, ThirdPartyWorker.id)
    ).all()
    checkins = db.session.scalars(
        db.select(ThirdPartyCheckIn)
        .where(
            ThirdPartyCheckIn.condominium_id == condominium_id,
            ThirdPartyCheckIn.check_in >= day_start,
            ThirdPartyCheckIn.check_in < day_end,
        )
        .order_by(ThirdPartyCheckIn.check_in.desc(), ThirdPartyCheckIn.id.desc())
    ).all()
    worker_by_id = {worker.id: worker for worker in workers}
    latest_by_worker = {}
    for checkin in checkins:
        latest_by_worker.setdefault(checkin.worker_id, checkin)

    open_items = []
    checked_out_items = []
    for worker_id, checkin in latest_by_worker.items():
        worker = worker_by_id.get(worker_id)
        if not worker:
            continue
        payload = worker_payload(worker, checkin, work_date, reference_dt)
        if checkin.check_out:
            checked_out_items.append(payload)
        else:
            open_items.append(payload)

    not_arrived_items = [
        worker_payload(worker, work_date=work_date, reference_dt=reference_dt)
        for worker in workers
        if worker.id not in latest_by_worker
        and (worker.ferias or is_worker_due_for_checkin(worker, work_date, reference_dt))
    ]

    return {
        "open": open_items,
        "not_arrived": not_arrived_items,
        "checked_out": checked_out_items,
        "total_workers": len(workers),
        "locations": len({item.supplier_id for item in workers if item.supplier_id}),
        "weekday_field": weekday_field,
        "weekday_label": weekday_label_for_date(work_date),
        "reference_time": reference_dt.strftime("%H:%M"),
        "tolerance_minutes": TIME_PUNCH_TOLERANCE_MINUTES,
    }


def absence_status_for_report(worker_id):
    status = request.args.get(f"status_{worker_id}") or "Ausencia/Falta"
    return status if status in ABSENCE_REPORT_STATUSES else "Ausencia/Falta"


def monitoring_report_rows(monitoring, work_date=None):
    rows = []
    for item in monitoring["open"]:
        rows.append({**item, "status": "Check-In aberto", "date": work_date})
    for item in monitoring["checked_out"]:
        rows.append({**item, "status": "Check-Out realizado", "date": work_date})
    for item in monitoring["not_arrived"]:
        status = "Em Ferias" if item["ferias"] else absence_status_for_report(item["worker_id"])
        rows.append({**item, "status": status, "date": work_date})
    return sorted(rows, key=lambda item: (item["date"] or date.min, item["status"], item["name"]))


@third_parties_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        worker = ThirdPartyWorker(condominium_id=current_user.condominium_id)
        try:
            apply_worker_form(worker)
        except (ValueError, TypeError):
            flash("Revise os dados do terceiro antes de salvar.", "danger")
            return redirect(url_for("third_parties.index"))
        db.session.add(worker)
        db.session.commit()
        flash("Terceiro cadastrado.", "success")
        return redirect(url_for("third_parties.index"))

    rows = db.session.scalars(
        db.select(ThirdPartyWorker)
        .where(ThirdPartyWorker.condominium_id == current_user.condominium_id)
        .order_by(ThirdPartyWorker.worker_code, ThirdPartyWorker.provider_name, ThirdPartyWorker.id)
    ).all()
    condominium_id = selected_condominium_id()
    work_date = selected_monitoring_date()
    return render_template(
        "third_parties/index.html",
        rows=rows,
        suppliers=list_suppliers(),
        service_types=SERVICE_TYPES,
        weekday_fields=WEEKDAY_FIELDS,
        condominiums=list_condominiums(),
        selected_condominium_id=condominium_id,
        work_date=work_date.isoformat(),
        monitoring=monitoring_data(condominium_id, work_date),
        guest_checkin_registration_url=checkin_registration_base_url(),
        guest_checkin_gate_url=url_for("third_parties.cadastro_convidado_facial", _external=True),
        checkin_registration_url=checkin_registration_url,
        next_worker_code=next_worker_code(),
    )


@third_parties_bp.get("/faciais")
@login_required
def facial_admin():
    rows = db.session.scalars(
        db.select(FacialGuest)
        .where(FacialGuest.condominium_id == current_user.condominium_id)
        .order_by(FacialGuest.active.desc(), FacialGuest.name, FacialGuest.id)
    ).all()
    logs = db.session.scalars(
        db.select(FacialAccessLog)
        .where(FacialAccessLog.condominium_id == current_user.condominium_id)
        .order_by(FacialAccessLog.created_at.desc())
        .limit(100)
    ).all()
    return render_template("third_parties/facial_admin.html", rows=rows, logs=logs)


@third_parties_bp.post("/faciais/<public_id>/excluir")
@login_required
def delete_facial(public_id):
    guest = find_any_facial_guest_by_public_id(public_id)
    if not guest or guest.condominium_id != current_user.condominium_id:
        abort(404)
    delete_facial_guest(guest, hard=True)
    flash("Cadastro facial e dados associados excluidos definitivamente.", "success")
    return redirect(url_for("third_parties.facial_admin"))


@third_parties_bp.get("/relatorio.pdf")
@login_required
def report_pdf():
    condominium_id = selected_condominium_id()
    start_date, end_date = selected_report_date_range()
    condominium = condominium_or_404(condominium_id)
    rows = []
    for work_date in iter_dates(start_date, end_date):
        monitoring = monitoring_data(condominium_id, work_date)
        rows.extend(monitoring_report_rows(monitoring, work_date))

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=30,
        bottomMargin=24,
    )
    styles = getSampleStyleSheet()
    elements = []
    logo = pdf_logo_flowable()
    if logo:
        elements.append(logo)
    elements.extend([
        Paragraph("Relatorio de Terceiros Trabalhando", styles["Title"]),
        Paragraph(f"Condominio: {condominium.name}", styles["Normal"]),
        Paragraph(f"Periodo: {start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 12),
    ])
    table_data = [[
        "Data",
        "Prestador",
        "Status",
        "Servico",
        "Empresa",
        "Agenda",
        "Check-In",
        "Check-Out",
        "Observacao",
    ]]
    cell_style = styles["BodyText"]
    for row in rows:
        table_data.append([
            row["date"].strftime("%d/%m/%Y") if row.get("date") else "-",
            pdf_cell(row["name"], cell_style),
            pdf_cell(row["status"], cell_style),
            pdf_cell(row["service"], cell_style),
            pdf_cell(row["company"], cell_style),
            f"{row['scheduled_entry']} - {row['scheduled_exit']}",
            row["check_in"],
            row["check_out"],
            pdf_cell(row.get("observation") or "-", cell_style),
        ])
    if len(table_data) == 1:
        table_data.append(["Nenhum prestador encontrado.", "-", "-", "-", "-", "-", "-", "-", "-"])

    table = Table(table_data, colWidths=[62, 120, 90, 72, 108, 70, 52, 52, 125])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2238")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(table)
    document.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=f"terceiros_{condominium_id}_{start_date.isoformat()}_{end_date.isoformat()}.pdf",
    )


@third_parties_bp.post("/<int:worker_id>/editar")
@login_required
def update(worker_id):
    worker = get_worker_or_404(worker_id)
    try:
        apply_worker_form(worker)
    except (ValueError, TypeError):
        flash("Revise os dados do terceiro antes de salvar.", "danger")
        return redirect(url_for("third_parties.index"))
    db.session.commit()
    flash("Terceiro atualizado.", "success")
    return redirect(url_for("third_parties.index"))


@third_parties_bp.post("/<int:worker_id>/excluir")
@login_required
def delete(worker_id):
    worker = get_worker_or_404(worker_id)
    db.session.delete(worker)
    db.session.commit()
    flash("Terceiro excluido.", "success")
    return redirect(url_for("third_parties.index"))


@third_parties_bp.get("/<int:worker_id>/qrcode.png")
@login_required
def download_qrcode(worker_id):
    worker = get_worker_or_404(worker_id)
    return send_file(
        worker_qrcode_png(worker),
        mimetype="image/png",
        as_attachment=True,
        download_name=qrcode_filename(worker),
    )
