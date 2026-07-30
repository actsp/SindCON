from datetime import datetime, date, time
from decimal import Decimal, InvalidOperation
from flask import Blueprint, jsonify, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from ..extensions import db
from ..models import GenericTask, Incident, Supplier, KnowledgeBase, CalendarEvent, Asset, Location, WorkOrder
from ..purchase_quotes import quote_purchase_task, quote_purchase_tasks
from ..leitor_ocr.contas_fundos_db import latest_saldos_fundos, list_contas_fundos
from .fund_classifier import carregar_fundos_condominiais_itens, classificar_compras_por_fundo

operations_bp = Blueprint("operations", __name__)

MODULE_LABELS = {"pendencia":"Pendências","demanda":"Demandas Administrativas","compra":"Compras"}


def parse_supplier_rating():
    raw_value = (request.form.get("rating") or "").strip().replace(",", ".")
    if not raw_value:
        return None
    return Decimal(raw_value)


def parse_supplier_sla():
    raw_value = (request.form.get("sla_hours") or "").strip()
    return int(raw_value) if raw_value else 24


def apply_supplier_form(supplier):
    supplier.name = request.form["name"]
    supplier.document = request.form.get("document")
    supplier.email = request.form.get("email")
    supplier.phone = request.form.get("phone")
    supplier.specialty = request.form.get("specialty")
    supplier.rating = parse_supplier_rating()
    supplier.sla_hours = parse_supplier_sla()
    supplier.active = bool(request.form.get("active"))


def get_supplier_or_404(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if not supplier or supplier.condominium_id != current_user.condominium_id:
        abort(404)
    return supplier


def parse_task_due_date():
    return date.fromisoformat(request.form["due_date"]) if request.form.get("due_date") else None


def parse_estimated_value():
    raw_value = (request.form.get("estimated_value") or "").strip().replace(",", ".")
    if not raw_value:
        return None
    return Decimal(raw_value)


def get_task_or_404(module, task_id):
    if module not in MODULE_LABELS:
        abort(404)
    task = db.session.get(GenericTask, task_id)
    if not task or task.condominium_id != current_user.condominium_id or task.module != module:
        abort(404)
    return task


def apply_task_form(task):
    task.title = request.form["title"]
    task.description = request.form.get("description")
    task.priority = request.form.get("priority", "media")
    task.status = request.form.get("status", "aberta")
    task.origin = request.form.get("origin")
    task.category = request.form.get("category")
    task.due_date = parse_task_due_date()
    task.next_action = request.form.get("next_action")
    if task.module == "compra":
        task.estimated_value = parse_estimated_value()
        if "selected_fund" in request.form:
            task.selected_fund = (request.form.get("selected_fund") or "").strip() or None


@operations_bp.route("/tarefas/<module>", methods=["GET","POST"])
@login_required
def tasks(module):
    if module not in MODULE_LABELS: abort(404)
    if request.method == "POST":
        item = GenericTask(
            condominium_id=current_user.condominium_id, module=module,
            title=request.form["title"], description=request.form.get("description"),
            priority=request.form.get("priority","media"), status=request.form.get("status","aberta"),
            origin=request.form.get("origin"), category=request.form.get("category"),
            due_date=parse_task_due_date(),
            next_action=request.form.get("next_action"),
            estimated_value=parse_estimated_value() if module == "compra" else None
        )
        db.session.add(item); db.session.commit()
        flash(f"{MODULE_LABELS[module][:-1]} registrada.", "success")
        return redirect(url_for("operations.tasks", module=module))
    q = request.args.get("q","")
    stmt = db.select(GenericTask).where(GenericTask.condominium_id==current_user.condominium_id, GenericTask.module==module)
    if q: stmt = stmt.where(GenericTask.title.ilike(f"%{q}%"))
    rows = db.session.scalars(stmt.order_by(GenericTask.created_at.desc())).all()
    if module == "compra":
        rows = sorted(rows, key=lambda task: ((task.description or task.title or "").casefold(), task.id))
    purchase_quotes = quote_purchase_tasks(rows) if module == "compra" else {}
    purchase_funds = classificar_compras_por_fundo(rows) if module == "compra" else {}
    purchase_fund_options = list(carregar_fundos_condominiais_itens().keys()) if module == "compra" else []
    contas_fundos = list_contas_fundos() if module == "compra" else []
    return render_template(
        "operations/tasks.html",
        module=module,
        label=MODULE_LABELS[module],
        rows=rows,
        purchase_quotes=purchase_quotes,
        purchase_funds=purchase_funds,
        purchase_fund_options=purchase_fund_options,
        contas_fundos=contas_fundos,
    )


@operations_bp.route("/tarefas/<module>/<int:task_id>/editar", methods=["POST"])
@login_required
def edit_task(module, task_id):
    task = get_task_or_404(module, task_id)
    try:
        apply_task_form(task)
    except (InvalidOperation, ValueError):
        flash("Informe um valor estimado válido.", "danger")
        return redirect(url_for("operations.tasks", module=module))
    db.session.commit()
    flash(f"{MODULE_LABELS[module][:-1]} atualizada.", "success")
    return redirect(url_for("operations.tasks", module=module))


@operations_bp.route("/tarefas/<module>/<int:task_id>/excluir", methods=["POST"])
@login_required
def delete_task(module, task_id):
    task = get_task_or_404(module, task_id)
    db.session.delete(task)
    db.session.commit()
    flash(f"{MODULE_LABELS[module][:-1]} excluída.", "success")
    return redirect(url_for("operations.tasks", module=module))


@operations_bp.route("/tarefas/compra/<int:task_id>/valor-estimado", methods=["POST"])
@login_required
def update_purchase_estimated_value(task_id):
    task = db.session.get(GenericTask, task_id)
    if not task or task.condominium_id != current_user.condominium_id or task.module != "compra":
        abort(404)
    raw_value = (request.form.get("estimated_value") or "").strip().replace(",", ".")
    wants_json = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.accept_mimetypes.best == "application/json"
    )
    try:
        task.estimated_value = Decimal(raw_value) if raw_value else None
    except (InvalidOperation, ValueError):
        if wants_json:
            return jsonify({"ok": False, "error": "Informe um valor estimado válido."}), 400
        flash("Informe um valor estimado válido.", "danger")
        return redirect(url_for("operations.tasks", module="compra"))
    db.session.commit()
    quote = quote_purchase_task(task)
    payload = {
        "ok": True,
        "estimated_value": str(task.estimated_value) if task.estimated_value is not None else "",
        "quote": {
            "available": quote["available"],
            "signal": quote["signal"],
            "status": quote["status"],
            "average_price_text": quote["average_price_text"],
            "minimum_price": str(quote["minimum_price"]) if quote["minimum_price"] is not None else "",
            "maximum_price": str(quote["maximum_price"]) if quote["maximum_price"] is not None else "",
            "link": quote["link"],
            "error": quote["error"],
        },
    }
    if wants_json:
        return jsonify(payload)
    flash("Valor estimado atualizado. A cotação foi recalculada.", "success")
    return redirect(url_for("operations.tasks", module="compra"))

@operations_bp.route("/tarefas/compra/<int:task_id>/fundo", methods=["POST"])
@login_required
def update_purchase_fund(task_id):
    task = db.session.get(GenericTask, task_id)
    if not task or task.condominium_id != current_user.condominium_id or task.module != "compra":
        abort(404)

    selected_fund = (request.form.get("selected_fund") or "").strip()
    available_funds = carregar_fundos_condominiais_itens()

    if selected_fund and selected_fund not in available_funds:
        return jsonify({"ok": False, "error": "Fundo informado nao existe."}), 400

    task.selected_fund = selected_fund or None
    db.session.commit()

    balances = latest_saldos_fundos()
    saldo_fundo = (
        balances.get(task.selected_fund, "Saldo nao encontrado")
        if task.selected_fund
        else "Saldo nao encontrado"
    )

    return jsonify(
        {
            "ok": True,
            "selected_fund": task.selected_fund or "",
            "Saldo_Fundo": saldo_fundo,
        }
    )


@operations_bp.route("/ocorrencias", methods=["GET","POST"])
@login_required
def incidents():
    if request.method == "POST":
        obj = Incident(
            condominium_id=current_user.condominium_id,
            incident_type=request.form["incident_type"], status=request.form.get("status","aberta"),
            priority=request.form.get("priority","media"),
            occurred_date=date.fromisoformat(request.form["occurred_date"]),
            occurred_time=time.fromisoformat(request.form["occurred_time"]) if request.form.get("occurred_time") else None,
            description=request.form["description"], location=request.form.get("location"),
            unit=request.form.get("unit"), resident=request.form.get("resident"),
            visitor_provider=request.form.get("visitor_provider"),
            verbal_warning=bool(request.form.get("verbal_warning")),
            written_warning=bool(request.form.get("written_warning")),
            fine=bool(request.form.get("fine")), internal_notes=request.form.get("internal_notes")
        )
        db.session.add(obj); db.session.commit(); flash("Ocorrência registrada.","success")
        return redirect(url_for("operations.incidents"))
    rows = db.session.scalars(db.select(Incident).where(Incident.condominium_id==current_user.condominium_id).order_by(Incident.created_at.desc())).all()
    return render_template("operations/incidents.html", rows=rows)

@operations_bp.route("/fornecedores", methods=["GET", "POST"])
@login_required
def suppliers():
    if request.method == "POST":
        supplier = Supplier(condominium_id=current_user.condominium_id)
        try:
            apply_supplier_form(supplier)
        except (InvalidOperation, ValueError):
            flash("Informe avaliação e SLA válidos.", "danger")
            return redirect(url_for("operations.suppliers"))
        db.session.add(supplier)
        db.session.commit()
        flash("Fornecedor cadastrado.", "success")
        return redirect(url_for("operations.suppliers"))
    rows = db.session.scalars(
        db.select(Supplier)
        .where(Supplier.condominium_id == current_user.condominium_id)
        .order_by(Supplier.name)
    ).all()
    return render_template("operations/suppliers.html", rows=rows)


@operations_bp.route("/fornecedores/<int:supplier_id>/editar", methods=["POST"])
@login_required
def edit_supplier(supplier_id):
    supplier = get_supplier_or_404(supplier_id)
    try:
        apply_supplier_form(supplier)
    except (InvalidOperation, ValueError):
        flash("Informe avaliação e SLA válidos.", "danger")
        return redirect(url_for("operations.suppliers"))
    db.session.commit()
    flash("Fornecedor atualizado.", "success")
    return redirect(url_for("operations.suppliers"))


@operations_bp.route("/fornecedores/<int:supplier_id>/excluir", methods=["POST"])
@login_required
def delete_supplier(supplier_id):
    supplier = get_supplier_or_404(supplier_id)
    db.session.execute(
        db.update(WorkOrder)
        .where(WorkOrder.condominium_id == current_user.condominium_id, WorkOrder.supplier_id == supplier.id)
        .values(supplier_id=None)
    )
    db.session.delete(supplier)
    db.session.commit()
    flash("Fornecedor excluído.", "success")
    return redirect(url_for("operations.suppliers"))

@operations_bp.route("/ativos")
@login_required
def assets():
    rows = db.session.scalars(db.select(Asset).where(Asset.condominium_id==current_user.condominium_id)).all()
    return render_template("operations/simple_table.html", title="Ativos e Equipamentos", columns=["Ativo","Categoria","Local","Fabricante","Próxima manutenção"],
                           rows=[[x.name,x.category or "-",x.location.name if x.location else "-",x.manufacturer or "-",x.next_maintenance_date or "-"] for x in rows])

@operations_bp.route("/base-informacoes")
@login_required
def knowledge():
    rows = db.session.scalars(db.select(KnowledgeBase).where(KnowledgeBase.condominium_id==current_user.condominium_id)).all()
    return render_template("operations/simple_table.html", title="Base de Informações", columns=["Título","Categoria","Versão","Atualizado"],
                           rows=[[x.title,x.category or "-",x.version,x.updated_at.strftime("%d/%m/%Y")] for x in rows])

@operations_bp.route("/agenda", methods=["GET","POST"])
@login_required
def agenda():
    if request.method=="POST":
        ev=CalendarEvent(condominium_id=current_user.condominium_id,title=request.form["title"],
            event_type=request.form.get("event_type","geral"),
            start_at=datetime.fromisoformat(request.form["start_at"]),
            end_at=datetime.fromisoformat(request.form["end_at"]) if request.form.get("end_at") else None,
            location=request.form.get("location"),description=request.form.get("description"))
        db.session.add(ev);db.session.commit();flash("Evento agendado.","success")
        return redirect(url_for("operations.agenda"))
    rows=db.session.scalars(db.select(CalendarEvent).where(CalendarEvent.condominium_id==current_user.condominium_id).order_by(CalendarEvent.start_at)).all()
    return render_template("operations/agenda.html", rows=rows)
