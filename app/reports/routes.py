from datetime import datetime, time, timedelta
from io import BytesIO

from flask import Blueprint, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from openpyxl import Workbook
from reportlab.graphics import renderPDF
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from sqlalchemy import or_

from ..analytics import dashboard_chart_data
from ..extensions import db
from ..models import GenericTask, Incident, WorkOrder
from ..maintenance.metrics import maintenance_metrics
from ..maintenance.prioritization import calculate_maintenance_priority
from ..pdf_utils import NumberedCanvas, draw_brand_logo
from ..timezone import local_now

reports_bp = Blueprint("reports", __name__)
MAINTENANCE_REPORT_TITLE = "Relatório de Manutenções, Pendências e Ocorrências"


def month_date_range():
    today = local_now().date()
    start = today.replace(day=1)
    if today.month == 12:
        next_month = today.replace(year=today.year + 1, month=1, day=1)
    else:
        next_month = today.replace(month=today.month + 1, day=1)
    return start, next_month - timedelta(days=1)


def parse_report_date(name, fallback):
    try:
        return datetime.strptime(request.args.get(name, ""), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return fallback


def selected_date_range():
    default_start, default_end = month_date_range()
    start = parse_report_date("date_from", default_start)
    end = parse_report_date("date_to", default_end)
    if start > end:
        start, end = end, start
    return start, end


def range_query_args():
    start, end = selected_date_range()
    return {"date_from": start.isoformat(), "date_to": end.isoformat()}


def datetime_bounds(start, end):
    return datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)


def fetch_orders(start=None, end=None):
    if start is None or end is None:
        start, end = selected_date_range()
    start_dt, end_dt = datetime_bounds(start, end)
    return db.session.scalars(
        db.select(WorkOrder)
        .where(
            WorkOrder.condominium_id == current_user.condominium_id,
            or_(
                db.and_(WorkOrder.created_at >= start_dt, WorkOrder.created_at < end_dt),
                db.and_(WorkOrder.completed_at >= start_dt, WorkOrder.completed_at < end_dt),
                db.and_(WorkOrder.scheduled_date >= start, WorkOrder.scheduled_date <= end),
                db.and_(WorkOrder.due_date >= start, WorkOrder.due_date <= end),
            ),
        )
        .order_by(WorkOrder.created_at.desc())
    ).all()


def fetch_pending_tasks(start=None, end=None):
    if start is None or end is None:
        start, end = selected_date_range()
    start_dt, end_dt = datetime_bounds(start, end)
    return db.session.scalars(
        db.select(GenericTask)
        .where(
            GenericTask.condominium_id == current_user.condominium_id,
            GenericTask.module == "pendencia",
            or_(
                db.and_(GenericTask.created_at >= start_dt, GenericTask.created_at < end_dt),
                db.and_(GenericTask.updated_at >= start_dt, GenericTask.updated_at < end_dt),
                db.and_(GenericTask.due_date >= start, GenericTask.due_date <= end),
            ),
        )
        .order_by(GenericTask.created_at.desc())
    ).all()


def fetch_incidents(start=None, end=None):
    if start is None or end is None:
        start, end = selected_date_range()
    start_dt, end_dt = datetime_bounds(start, end)
    return db.session.scalars(
        db.select(Incident)
        .where(
            Incident.condominium_id == current_user.condominium_id,
            or_(
                db.and_(Incident.created_at >= start_dt, Incident.created_at < end_dt),
                db.and_(Incident.updated_at >= start_dt, Incident.updated_at < end_dt),
                db.and_(Incident.occurred_date >= start, Incident.occurred_date <= end),
            ),
        )
        .order_by(Incident.occurred_date.desc(), Incident.created_at.desc())
    ).all()


def order_location_label(order):
    return order.location_name or (order.location.name if order.location else "Nao definido")


def order_supplier_label(order):
    return order.supplier_name or (order.supplier.name if order.supplier else "-")


def money_label(value):
    amount = float(value or 0)
    return f"R$ {amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def date_label(value):
    return value.strftime("%d/%m/%Y") if value else "-"


def datetime_label(value):
    return value.strftime("%d/%m/%Y %H:%M") if value else "-"


def time_label(value):
    return value.strftime("%H:%M") if value else "-"


def yes_no_label(value):
    return "Sim" if value else "Não"


def paragraph(value, style):
    return Paragraph(str(value or "-"), style)


def draw_pie_chart(pdf, chart, x, y, width=360, height=210):
    drawing = Drawing(width, height)
    values = chart["values"] if any(chart["values"]) else [1, 0, 0, 0]
    pie_size = min(width * 0.48, height * 0.72)
    pie = Pie()
    pie.x = (width - pie_size) / 2
    pie.y = 20
    pie.width = pie_size
    pie.height = pie_size
    pie.data = values
    pie.labels = [f"{label} {percent}%" for label, percent in zip(chart["labels"], chart["percentages"])]
    for index, color in enumerate(chart["colors"]):
        pie.slices[index].fillColor = colors.HexColor(color)
    drawing.add(String(width / 2, height - 18, chart["title"], fontName="Helvetica-Bold", fontSize=12, textAnchor="middle"))
    drawing.add(pie)
    renderPDF.draw(drawing, pdf, x, y)


def section_styles(section_key):
    header_style = ParagraphStyle(
        f"{section_key}Header",
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=8,
        textColor=colors.white,
        alignment=TA_JUSTIFY,
    )
    cell_style = ParagraphStyle(
        f"{section_key}Cell",
        fontName="Helvetica",
        fontSize=7,
        leading=8,
        alignment=TA_JUSTIFY,
    )
    return header_style, cell_style


def styled_table(table_data, col_widths):
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2238")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def draw_table_section(pdf, title, period_label, table_data, col_widths):
    pdf.showPage()
    pdf.setPageSize(landscape(A4))
    page_width, page_height = landscape(A4)
    margin = 40
    header_y = page_height - 42
    available_width = page_width - (margin * 2)
    available_height = header_y - 76

    remaining_table = styled_table(table_data, col_widths)
    page_number = 0
    while remaining_table:
        y = header_y
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawCentredString(page_width / 2, y, title if page_number == 0 else f"{title} (continuação)")
        y -= 16
        pdf.setFont("Helvetica", 9)
        pdf.drawCentredString(page_width / 2, y, period_label)
        y -= 24

        parts = remaining_table.split(available_width, available_height)
        if not parts:
            parts = [remaining_table]
        table = parts[0]
        remaining_table = parts[1] if len(parts) > 1 else None
        table_width, table_height = table.wrapOn(pdf, available_width, available_height)
        table.drawOn(pdf, margin, y - table_height)
        page_number += 1
        if remaining_table:
            pdf.showPage()
            pdf.setPageSize(landscape(A4))


@reports_bp.route("/")
@login_required
def index():
    start, end = selected_date_range()
    return render_template(
        "reports/index.html",
        date_from=start.isoformat(),
        date_to=end.isoformat(),
    )


@reports_bp.route("/terceiros.pdf")
@login_required
def third_parties_pdf():
    return redirect(url_for(
        "third_parties.report_pdf",
        condominium_id=current_user.condominium_id,
        **range_query_args(),
    ))


@reports_bp.route("/residuos.pdf")
@login_required
def waste_management_pdf():
    return redirect(url_for(
        "waste_management.report_pdf",
        condominium_id=current_user.condominium_id,
        **range_query_args(),
    ))


@reports_bp.route("/ordens.pdf")
@login_required
def work_orders_pdf():
    start, end = selected_date_range()
    orders = fetch_orders(start, end)
    pending_tasks = fetch_pending_tasks(start, end)
    incidents = fetch_incidents(start, end)
    charts = dashboard_chart_data(current_user.condominium_id)
    buffer = BytesIO()
    pdf = NumberedCanvas(buffer, pagesize=A4)
    width, height = A4
    period_label = f"Período: {start.strftime('%d/%m/%Y')} a {end.strftime('%d/%m/%Y')}"
    pdf.setTitle(MAINTENANCE_REPORT_TITLE)
    logo_size = 34
    logo_y = height - 78
    draw_brand_logo(pdf, (width - logo_size) / 2, logo_y, logo_size)
    title_y = logo_y - 18
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawCentredString(width / 2, title_y, MAINTENANCE_REPORT_TITLE)
    subtitle_y = title_y - 18
    pdf.setFont("Helvetica", 9)
    pdf.drawCentredString(width / 2, subtitle_y, period_label)

    y = subtitle_y - 225
    large_chart_width = 360
    large_chart_height = 210
    large_chart_x = (width - large_chart_width) / 2
    if charts:
        draw_pie_chart(pdf, charts[0], large_chart_x, y, large_chart_width, large_chart_height)

    y -= large_chart_height + 28
    small_chart_width = 250
    small_chart_height = 190
    gap = 22
    pair_width = (small_chart_width * 2) + gap
    left_x = (width - pair_width) / 2
    right_x = left_x + small_chart_width + gap
    if len(charts) > 1:
        draw_pie_chart(pdf, charts[1], left_x, y, small_chart_width, small_chart_height)
    if len(charts) > 2:
        draw_pie_chart(pdf, charts[2], right_x, y, small_chart_width, small_chart_height)

    header_style, cell_style = section_styles("maintenance")
    table_data = [[
        paragraph("ID / Título", header_style),
        paragraph("Fornecedor", header_style),
        paragraph("Custo estimado", header_style),
        paragraph("Data programada", header_style),
        paragraph("Data Limite", header_style),
        paragraph("Status", header_style),
        paragraph("Descrição Técnica", header_style),
    ]]
    for order in orders:
        table_data.append([
            paragraph(f"#{order.id} - {order.title or '-'}", cell_style),
            paragraph(order_supplier_label(order), cell_style),
            paragraph(money_label(order.estimated_cost), cell_style),
            paragraph(date_label(order.scheduled_date), cell_style),
            paragraph(date_label(order.due_date), cell_style),
            paragraph(order.status or "-", cell_style),
            paragraph(order.description or "-", cell_style),
        ])
    if not orders:
        table_data.append([paragraph("Nenhuma manutencao encontrada no periodo.", cell_style), "", "", "", "", "", ""])
    draw_table_section(pdf, "Lista de Manutenções", period_label, table_data, [135, 112, 70, 70, 62, 68, 220])

    header_style, cell_style = section_styles("pending")
    table_data = [[
        paragraph("ID / Título", header_style),
        paragraph("Descrição", header_style),
        paragraph("Prioridade", header_style),
        paragraph("Status", header_style),
        paragraph("Origem", header_style),
        paragraph("Categoria", header_style),
        paragraph("Prazo", header_style),
        paragraph("Próxima ação", header_style),
        paragraph("Valor estimado", header_style),
        paragraph("Fundo", header_style),
        paragraph("Fornecedor", header_style),
        paragraph("Responsável", header_style),
        paragraph("Criado em", header_style),
        paragraph("Atualizado em", header_style),
    ]]
    for task in pending_tasks:
        table_data.append([
            paragraph(f"#{task.id} - {task.title or '-'}", cell_style),
            paragraph(task.description or "-", cell_style),
            paragraph(task.priority or "-", cell_style),
            paragraph(task.status or "-", cell_style),
            paragraph(task.origin or "-", cell_style),
            paragraph(task.category or "-", cell_style),
            paragraph(date_label(task.due_date), cell_style),
            paragraph(task.next_action or "-", cell_style),
            paragraph(money_label(task.estimated_value), cell_style),
            paragraph(task.selected_fund or "-", cell_style),
            paragraph(task.supplier.name if task.supplier else "-", cell_style),
            paragraph(task.assigned_to.name if task.assigned_to else "-", cell_style),
            paragraph(datetime_label(task.created_at), cell_style),
            paragraph(datetime_label(task.updated_at), cell_style),
        ])
    if not pending_tasks:
        table_data.append([paragraph("Nenhuma pendencia encontrada no periodo.", cell_style)] + [""] * 13)
    draw_table_section(
        pdf,
        "Lista de Pendências",
        period_label,
        table_data,
        [55, 92, 42, 42, 45, 50, 43, 70, 52, 45, 55, 55, 57, 57],
    )

    header_style, cell_style = section_styles("incidents")
    table_data = [[
        paragraph("ID / Tipo", header_style),
        paragraph("Status", header_style),
        paragraph("Prioridade", header_style),
        paragraph("Data", header_style),
        paragraph("Hora", header_style),
        paragraph("Descrição", header_style),
        paragraph("Local", header_style),
        paragraph("Unidade", header_style),
        paragraph("Morador", header_style),
        paragraph("Visitante/Prestador", header_style),
        paragraph("Advertência verbal", header_style),
        paragraph("Advertência escrita", header_style),
        paragraph("Multa", header_style),
        paragraph("Notas internas", header_style),
        paragraph("Criado em", header_style),
        paragraph("Atualizado em", header_style),
    ]]
    for incident in incidents:
        table_data.append([
            paragraph(f"#{incident.id} - {incident.incident_type or '-'}", cell_style),
            paragraph(incident.status or "-", cell_style),
            paragraph(incident.priority or "-", cell_style),
            paragraph(date_label(incident.occurred_date), cell_style),
            paragraph(time_label(incident.occurred_time), cell_style),
            paragraph(incident.description or "-", cell_style),
            paragraph(incident.location or "-", cell_style),
            paragraph(incident.unit or "-", cell_style),
            paragraph(incident.resident or "-", cell_style),
            paragraph(incident.visitor_provider or "-", cell_style),
            paragraph(yes_no_label(incident.verbal_warning), cell_style),
            paragraph(yes_no_label(incident.written_warning), cell_style),
            paragraph(yes_no_label(incident.fine), cell_style),
            paragraph(incident.internal_notes or "-", cell_style),
            paragraph(datetime_label(incident.created_at), cell_style),
            paragraph(datetime_label(incident.updated_at), cell_style),
        ])
    if not incidents:
        table_data.append([paragraph("Nenhuma ocorrencia encontrada no periodo.", cell_style)] + [""] * 15)
    draw_table_section(
        pdf,
        "Lista de Ocorrências",
        period_label,
        table_data,
        [50, 38, 40, 43, 33, 83, 45, 34, 45, 55, 45, 45, 30, 65, 47, 47],
    )

    pdf.save()
    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=False, download_name="manutencoes-pendencias-ocorrencias.pdf")


@reports_bp.route("/manutencao-operacional.pdf")
@login_required
def maintenance_operational_pdf():
    start, end = selected_date_range()
    orders = fetch_orders(start, end)
    metrics = maintenance_metrics(orders)
    buffer = BytesIO()
    pdf = NumberedCanvas(buffer, pagesize=A4)
    width, height = A4
    logo_size = 34
    logo_y = height - 78
    draw_brand_logo(pdf, (width - logo_size) / 2, logo_y, logo_size)
    pdf.setTitle("Relatório Operacional de Manutenção")
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawCentredString(width / 2, logo_y - 18, "Relatório Operacional de Manutenção")
    pdf.setFont("Helvetica", 9)
    pdf.drawCentredString(width / 2, logo_y - 36, f"Período: {start.strftime('%d/%m/%Y')} a {end.strftime('%d/%m/%Y')}")

    y = logo_y - 72
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(40, y, "Resumo executivo")
    y -= 18
    pdf.setFont("Helvetica", 9)
    summary = [
        f"Total de manutenções: {metrics['total']}",
        f"Ativas: {metrics['active']}    Concluídas: {metrics['completed']}    Taxa de conclusão: {metrics['completion_rate']}%",
        f"Atrasadas: {metrics['overdue']}    Em breve: {metrics['orange']}    Evidências pendentes: {metrics['evidence_pending']}",
        f"Custo planejado: {money_label(metrics['planned_cost'])}    Custo realizado: {money_label(metrics['actual_cost'])}    Variação: {money_label(metrics['cost_variance'])}",
    ]
    for line in summary:
        pdf.drawString(48, y, line)
        y -= 15

    y -= 10
    header_style, cell_style = section_styles("operational")
    table_data = [[
        paragraph("ID / Manutenção", header_style),
        paragraph("Status", header_style),
        paragraph("Semáforo / ação", header_style),
        paragraph("Próxima data", header_style),
        paragraph("Planejado", header_style),
        paragraph("Realizado", header_style),
        paragraph("Evidências", header_style),
    ]]
    for order in orders:
        signal = calculate_maintenance_priority(order)
        table_data.append([
            paragraph(f"#{order.id} - {order.title or '-'}", cell_style),
            paragraph(order.status or "-", cell_style),
            paragraph(f"{signal['label']} - {signal['action']}", cell_style),
            paragraph(date_label(order.next_maintenance_date or order.scheduled_date or order.due_date), cell_style),
            paragraph(money_label(order.estimated_cost), cell_style),
            paragraph(money_label(order.actual_cost), cell_style),
            paragraph(str(len(order.evidences)), cell_style),
        ])
    if not orders:
        table_data.append([paragraph("Nenhuma manutenção encontrada no período.", cell_style)] + [""] * 6)
    table = styled_table(table_data, [105, 58, 118, 70, 62, 62, 50])
    table_width, table_height = table.wrapOn(pdf, width - 80, y - 40)
    table.drawOn(pdf, 40, max(40, y - table_height))
    pdf.save()
    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=False, download_name="relatorio-operacional-manutencao.pdf")


@reports_bp.route("/ordens.xlsx")
@login_required
def work_orders_excel():
    start, end = selected_date_range()
    orders = fetch_orders(start, end)
    wb = Workbook()
    ws = wb.active
    ws.title = "Manutencoes"
    ws.append([f"Periodo: {start.strftime('%d/%m/%Y')} a {end.strftime('%d/%m/%Y')}"])
    ws.append([])
    ws.append(["ID", "Titulo", "Tipo", "Local", "Prioridade", "Status", "Autor", "Responsavel", "Abertura", "Conclusao", "Custo estimado", "Custo real"])
    for order in orders:
        ws.append([
            order.id,
            order.title,
            order.service_type,
            order_location_label(order),
            order.priority,
            order.status,
            order.author.name,
            order.assigned_to.name if order.assigned_to else "",
            order.created_at.strftime("%d/%m/%Y %H:%M"),
            order.completed_at.strftime("%d/%m/%Y %H:%M") if order.completed_at else "",
            float(order.estimated_cost or 0),
            float(order.actual_cost or 0),
        ])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 2, 35)
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return send_file(
        buffer,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="manutencoes.xlsx",
    )
