from io import BytesIO
from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation
import json
from urllib.error import URLError
from urllib.request import urlopen
from xml.sax.saxutils import escape

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import inspect, text

from ..extensions import db
from ..models import Condominium, WasteCircularTransfer, WasteRecord
from ..pdf_utils import NumberedCanvas, pdf_logo_flowable
from ..timezone import local_now

waste_management_bp = Blueprint("waste_management", __name__)


def ensure_waste_schema():
    inspector = inspect(db.engine)
    if "waste_records" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("waste_records")}
        if "history" not in columns:
            db.session.execute(text("ALTER TABLE waste_records ADD COLUMN history TEXT"))
            db.session.commit()
    WasteCircularTransfer.__table__.create(bind=db.engine, checkfirst=True)


def available_condominiums():
    return db.session.scalars(db.select(Condominium).order_by(Condominium.name)).all()


def selected_condominium_id():
    raw_value = request.args.get("condominium_id") or current_user.condominium_id
    try:
        return int(raw_value)
    except (TypeError, ValueError):
        return current_user.condominium_id


def month_date_range():
    today = local_now().date()
    start = today.replace(day=1)
    if today.month == 12:
        next_month = today.replace(year=today.year + 1, month=1, day=1)
    else:
        next_month = today.replace(month=today.month + 1, day=1)
    return start, next_month - timedelta(days=1)


def parse_date_arg(name, fallback):
    try:
        return datetime.strptime(request.args.get(name, ""), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return fallback


def selected_date_range():
    default_start, default_end = month_date_range()
    start = parse_date_arg("date_from", default_start)
    end = parse_date_arg("date_to", default_end)
    if start > end:
        start, end = end, start
    return start, end


def filtered_records(condominium_id, start=None, end=None):
    if start is None or end is None:
        start, end = selected_date_range()
    start_dt = datetime.combine(start, time.min)
    end_dt = datetime.combine(end + timedelta(days=1), time.min)
    return db.session.scalars(
        db.select(WasteRecord)
        .where(
            WasteRecord.condominium_id == condominium_id,
            WasteRecord.updated_at >= start_dt,
            WasteRecord.updated_at < end_dt,
        )
        .order_by(WasteRecord.updated_at.desc(), WasteRecord.id.desc())
    ).all()


def filtered_transfers(condominium_id, start=None, end=None):
    if start is None or end is None:
        start, end = selected_date_range()
    return db.session.scalars(
        db.select(WasteCircularTransfer)
        .where(
            WasteCircularTransfer.source_condominium_id == condominium_id,
            WasteCircularTransfer.transfer_date >= start,
            WasteCircularTransfer.transfer_date <= end,
        )
        .order_by(WasteCircularTransfer.transfer_date.desc(), WasteCircularTransfer.transfer_time.desc(), WasteCircularTransfer.id.desc())
    ).all()


def total_quantity(rows):
    total = sum((Decimal(row.quantity or 0) for row in rows), Decimal("0.00"))
    return format_quantity(total)


def format_quantity(value):
    amount = Decimal(value or 0).quantize(Decimal("0.01"))
    return f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pdf_cell(value, style):
    return Paragraph(escape(str(value or "-")), style)


def parse_quantity():
    raw_value = (request.form.get("quantity") or "0").strip()
    return parse_decimal_quantity(raw_value)


def parse_decimal_quantity(raw_value):
    if "," in raw_value:
        raw_value = raw_value.replace(".", "").replace(",", ".")
    try:
        return Decimal(raw_value).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("Informe uma QTD valida.")


def condominium_or_404(condominium_id):
    condominium = db.session.get(Condominium, condominium_id)
    if not condominium:
        abort(404)
    return condominium


def get_record_or_404(record_id):
    record = db.session.get(WasteRecord, record_id)
    if not record:
        abort(404)
    return record


def get_transfer_or_404(transfer_id):
    transfer = db.session.get(WasteCircularTransfer, transfer_id)
    if not transfer:
        abort(404)
    return transfer


def current_network_sao_paulo_time():
    try:
        with urlopen("https://worldtimeapi.org/api/timezone/America/Sao_Paulo", timeout=1.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        raw_datetime = payload.get("datetime")
        if raw_datetime:
            return datetime.fromisoformat(raw_datetime).replace(tzinfo=None)
    except (OSError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
        pass
    return local_now()


def prepend_history(previous_history, entry):
    if previous_history:
        return f"{entry}\n{previous_history}"
    return entry


def build_transfer_history(source, destination, quantity, before, after, purpose, moment, canceled=False, transfer_id=None):
    status = "Repasse Circular cancelado" if canceled else "Repasse Circular confirmado"
    reference = f" #{transfer_id}" if transfer_id else ""
    movement = "QTD devolvida ao saldo de origem" if canceled else "QTD debitada do saldo de origem"
    return (
        f"{status}{reference} em {moment.strftime('%d/%m/%Y')} as {moment.strftime('%H:%M:%S')}: "
        f"{format_quantity(quantity)} de {source.name} para {destination.name}. "
        f"Saldo anterior: {format_quantity(before)}. Saldo atual: {format_quantity(after)}. "
        f"{movement}. Finalidade destino: {purpose or '-'}."
    )


def apply_record_form(record):
    description = (request.form.get("description") or "").strip()
    condominium_id = request.form.get("condominium_id") or current_user.condominium_id

    if not description:
        raise ValueError("Informe a descricao.")

    condominium = condominium_or_404(int(condominium_id))
    record.condominium_id = condominium.id
    record.description = description
    record.quantity = parse_quantity()
    record.purpose_origin = (request.form.get("purpose_origin") or "").strip() or None


@waste_management_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    ensure_waste_schema()
    if request.method == "POST":
        record = WasteRecord(condominium_id=current_user.condominium_id)
        try:
            apply_record_form(record)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("waste_management.index"))
        db.session.add(record)
        db.session.commit()
        flash("Registro de residuo cadastrado.", "success")
        return redirect(url_for("waste_management.index", condominium_id=record.condominium_id))

    condominium_id = selected_condominium_id()
    start, end = selected_date_range()
    rows = filtered_records(condominium_id, start, end)
    transfer_rows = filtered_transfers(condominium_id, start, end)
    current_moment = current_network_sao_paulo_time()
    return render_template(
        "waste_management/index.html",
        filtered_rows=rows,
        transfer_rows=transfer_rows,
        condominiums=available_condominiums(),
        current_condominium_id=current_user.condominium_id,
        selected_condominium_id=condominium_id,
        selected_condominium=condominium_or_404(condominium_id),
        date_from=start.isoformat(),
        date_to=end.isoformat(),
        current_date=current_moment.strftime("%d/%m/%Y"),
        current_time=current_moment.strftime("%H:%M:%S"),
        total_quantity=total_quantity(rows),
        format_quantity=format_quantity,
    )


@waste_management_bp.post("/<int:record_id>/editar")
@login_required
def update(record_id):
    ensure_waste_schema()
    record = get_record_or_404(record_id)
    try:
        apply_record_form(record)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("waste_management.index"))
    db.session.commit()
    flash("Registro de residuo atualizado.", "success")
    return redirect(url_for("waste_management.index", condominium_id=record.condominium_id))


@waste_management_bp.post("/<int:record_id>/excluir")
@login_required
def delete(record_id):
    ensure_waste_schema()
    record = get_record_or_404(record_id)
    condominium_id = record.condominium_id
    db.session.delete(record)
    db.session.commit()
    flash("Registro de residuo excluido.", "success")
    return redirect(url_for("waste_management.index", condominium_id=condominium_id))


@waste_management_bp.post("/repasse-circular")
@login_required
def create_transfer():
    ensure_waste_schema()
    source_record_id = request.form.get("source_record_id")
    destination_condominium_id = request.form.get("destination_condominium_id")
    purpose_destination = (request.form.get("purpose_destination") or "").strip() or None
    try:
        quantity = parse_decimal_quantity((request.form.get("transfer_quantity") or "0").strip())
        if quantity <= 0:
            raise ValueError("Informe uma QTD maior que zero para o repasse.")
        source_record = get_record_or_404(int(source_record_id))
        destination = condominium_or_404(int(destination_condominium_id))
    except (TypeError, ValueError):
        flash("Informe uma origem, destino e QTD valida para o repasse circular.", "danger")
        return redirect(url_for("waste_management.index", condominium_id=selected_condominium_id()))

    before = Decimal(source_record.quantity or 0).quantize(Decimal("0.01"))
    if quantity > before:
        flash("ATENCAO! Nao e possivel confirmar o repasse pois a QTD informada e maior que o saldo disponivel.", "danger")
        return redirect(url_for("waste_management.index", condominium_id=source_record.condominium_id))

    after = (before - quantity).quantize(Decimal("0.01"))
    moment = current_network_sao_paulo_time()
    source = condominium_or_404(source_record.condominium_id)
    transfer = WasteCircularTransfer(
        source_record_id=source_record.id,
        source_condominium_id=source_record.condominium_id,
        destination_condominium_id=destination.id,
        description=source_record.description,
        quantity=quantity,
        purpose_destination=purpose_destination,
        transfer_date=moment.date(),
        transfer_time=moment.time().replace(microsecond=0),
        source_quantity_before=before,
        source_quantity_after=after,
        status="confirmado",
    )
    db.session.add(transfer)
    db.session.flush()
    history = build_transfer_history(source, destination, quantity, before, after, purpose_destination, moment, transfer_id=transfer.id)
    transfer.history = history
    source_record.quantity = after
    source_record.history = prepend_history(source_record.history, history)
    db.session.commit()
    flash("Repasse circular confirmado e QTD debitada da Gestao de Residuos.", "success")
    return redirect(url_for("waste_management.index", condominium_id=source_record.condominium_id))


@waste_management_bp.post("/repasse-circular/<int:transfer_id>/cancelar")
@login_required
def cancel_transfer(transfer_id):
    ensure_waste_schema()
    transfer = get_transfer_or_404(transfer_id)
    if transfer.status == "cancelado":
        flash("Este repasse circular ja esta cancelado.", "warning")
        return redirect(url_for("waste_management.index", condominium_id=transfer.source_condominium_id))

    source_record = transfer.source_record
    if not source_record:
        flash("Nao foi possivel cancelar: registro de origem nao encontrado.", "danger")
        return redirect(url_for("waste_management.index", condominium_id=transfer.source_condominium_id))

    before_cancel = Decimal(source_record.quantity or 0).quantize(Decimal("0.01"))
    after_cancel = (before_cancel + Decimal(transfer.quantity or 0)).quantize(Decimal("0.01"))
    moment = current_network_sao_paulo_time()
    source = condominium_or_404(transfer.source_condominium_id)
    destination = condominium_or_404(transfer.destination_condominium_id)
    source_record.quantity = after_cancel
    transfer.status = "cancelado"
    history = build_transfer_history(
        source,
        destination,
        Decimal(transfer.quantity or 0),
        before_cancel,
        after_cancel,
        transfer.purpose_destination,
        moment,
        canceled=True,
        transfer_id=transfer.id,
    )
    source_record.history = prepend_history(source_record.history, history)
    transfer.history = prepend_history(transfer.history, history)
    db.session.commit()
    flash("Repasse circular cancelado e QTD devolvida ao registro de origem.", "success")
    return redirect(url_for("waste_management.index", condominium_id=transfer.source_condominium_id))


@waste_management_bp.get("/relatorio.pdf")
@login_required
def report_pdf():
    ensure_waste_schema()
    condominium_id = selected_condominium_id()
    start, end = selected_date_range()
    condominium = condominium_or_404(condominium_id)
    rows = filtered_records(condominium_id, start, end)
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=32,
        rightMargin=32,
        topMargin=32,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    elements = []
    logo = pdf_logo_flowable()
    if logo:
        elements.append(logo)
    elements.extend([
        Paragraph("Gestão de Resíduos", styles["Title"]),
        Paragraph(f"Condominio: {condominium.name}", styles["Normal"]),
        Paragraph(f"Periodo: {start.strftime('%d/%m/%Y')} a {end.strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 14),
    ])
    table_data = [["Descricao", "QTD", "Finalidade"]]
    cell_style = styles["BodyText"]
    for row in rows:
        table_data.append([
            pdf_cell(row.description, cell_style),
            format_quantity(row.quantity),
            pdf_cell(row.purpose_origin or "-", cell_style),
        ])
    if len(table_data) == 1:
        table_data.append(["Nenhum registro encontrado.", "-", "-"])

    table = Table(table_data, colWidths=[340, 90, 300])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2238")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    document.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=f"residuos_condominio_{condominium_id}_{start.isoformat()}_{end.isoformat()}.pdf",
    )
