from io import BytesIO
from flask import Blueprint, send_file
from flask_login import current_user, login_required
from openpyxl import Workbook
from reportlab.graphics import renderPDF
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from ..analytics import dashboard_chart_data
from ..extensions import db
from ..models import WorkOrder

reports_bp = Blueprint("reports", __name__)


def fetch_orders():
    return db.session.scalars(
        db.select(WorkOrder)
        .where(WorkOrder.condominium_id == current_user.condominium_id)
        .order_by(WorkOrder.created_at.desc())
    ).all()


def order_location_label(order):
    return order.location_name or (order.location.name if order.location else "Não definido")


def draw_pie_chart(pdf, chart, x, y, width=160, height=140):
    drawing = Drawing(width, height)
    values = chart["values"] if any(chart["values"]) else [1, 0, 0, 0]
    pie = Pie()
    pie.x = 18
    pie.y = 22
    pie.width = 90
    pie.height = 90
    pie.data = values
    pie.labels = [f"{label} {percent}%" for label, percent in zip(chart["labels"], chart["percentages"])]
    for index, color in enumerate(chart["colors"]):
        pie.slices[index].fillColor = colors.HexColor(color)
    drawing.add(String(0, 124, chart["title"], fontName="Helvetica-Bold", fontSize=8))
    drawing.add(pie)
    renderPDF.draw(drawing, pdf, x, y)


@reports_bp.route("/ordens.pdf")
@login_required
def work_orders_pdf():
    orders = fetch_orders()
    charts = dashboard_chart_data(current_user.condominium_id)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 50
    pdf.setTitle("Relatório de Manutenções")
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(40, y, "Relatório de Manutenções")

    y -= 165
    chart_x = [35, 220, 405]
    for index, chart in enumerate(charts):
        draw_pie_chart(pdf, chart, chart_x[index], y)

    y -= 25
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(40, y, "Lista de manutenções")
    y -= 22
    pdf.setFont("Helvetica", 9)
    for order in orders:
        line = f"#{order.id} | {order.title[:38]} | {order.status} | {order.priority} | {order_location_label(order)}"
        pdf.drawString(40, y, line)
        y -= 16
        if y < 50:
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 9)
    pdf.save()
    buffer.seek(0)
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="manutencoes.pdf")


@reports_bp.route("/ordens.xlsx")
@login_required
def work_orders_excel():
    orders = fetch_orders()
    wb = Workbook()
    ws = wb.active
    ws.title = "Manutenções"
    ws.append(["ID", "Título", "Tipo", "Local", "Prioridade", "Status", "Autor", "Responsável", "Abertura", "Conclusão", "Custo estimado", "Custo real"])
    for o in orders:
        ws.append([
            o.id, o.title, o.service_type, order_location_label(o), o.priority, o.status,
            o.author.name, o.assigned_to.name if o.assigned_to else "",
            o.created_at.strftime("%d/%m/%Y %H:%M"),
            o.completed_at.strftime("%d/%m/%Y %H:%M") if o.completed_at else "",
            float(o.estimated_cost or 0), float(o.actual_cost or 0)
        ])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 2, 35)
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return send_file(buffer, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     as_attachment=True, download_name="manutencoes.xlsx")
