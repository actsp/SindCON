import csv
from io import StringIO
from flask import Blueprint, Response, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import delete
from sqlalchemy import func
from ..audit import is_admin, log_audit
from ..extensions import db
from ..forms import AdminUserForm
from ..models import (
    ApiToken,
    Asset,
    Attachment,
    AuditLog,
    AutomationEvent,
    AutomationRule,
    CalendarEvent,
    Condominium,
    FacialAccessLog,
    FacialGuest,
    GenericTask,
    Incident,
    KnowledgeBase,
    Location,
    LoginHistory,
    MaintenanceMovement,
    PreventivePlan,
    Supplier,
    ThirdPartyCheckIn,
    ThirdPartyWorker,
    Unit,
    User,
    WebhookSubscription,
    WasteRecord,
    WorkOrder,
    WorkOrderComment,
    WorkOrderHistory,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.before_request
@login_required
def require_admin():
    if not is_admin():
        abort(403)


def tenant_filter(model):
    if current_user.role == "superadmin":
        return db.select(model)
    return db.select(model).where(model.condominium_id == current_user.condominium_id)


def apply_condominium_form(condominium):
    name = (request.form.get("name") or "").strip()
    if not name:
        raise ValueError("Informe o nome do condominio.")
    condominium.name = name
    condominium.cnpj = (request.form.get("cnpj") or "").strip() or None
    condominium.address = (request.form.get("address") or "").strip() or None
    condominium.active = bool(request.form.get("active"))


def reset_current_condominium_data():
    condominium_id = current_user.condominium_id
    current_user_id = current_user.id
    work_order_ids = db.select(WorkOrder.id).where(WorkOrder.condominium_id == condominium_id)

    db.session.info["_audit_in_progress"] = True
    try:
        db.session.execute(delete(WorkOrderComment).where(WorkOrderComment.work_order_id.in_(work_order_ids)))
        db.session.execute(delete(WorkOrderHistory).where(WorkOrderHistory.work_order_id.in_(work_order_ids)))
        db.session.execute(delete(MaintenanceMovement).where(MaintenanceMovement.condominium_id == condominium_id))
        db.session.execute(delete(WorkOrder).where(WorkOrder.condominium_id == condominium_id))

        for model in (
            AutomationEvent,
            AutomationRule,
            CalendarEvent,
            GenericTask,
            Incident,
            KnowledgeBase,
            PreventivePlan,
            Attachment,
            ApiToken,
            WebhookSubscription,
            WasteRecord,
            FacialAccessLog,
            FacialGuest,
            ThirdPartyCheckIn,
            ThirdPartyWorker,
        ):
            db.session.execute(delete(model).where(model.condominium_id == condominium_id))

        db.session.execute(delete(Asset).where(Asset.condominium_id == condominium_id))
        db.session.execute(delete(Supplier).where(Supplier.condominium_id == condominium_id))
        db.session.execute(delete(Unit).where(Unit.condominium_id == condominium_id))
        db.session.execute(delete(Location).where(Location.condominium_id == condominium_id))
        db.session.execute(delete(AuditLog).where(AuditLog.condominium_id == condominium_id))
        db.session.execute(delete(LoginHistory).where(LoginHistory.condominium_id == condominium_id))
        db.session.execute(delete(User).where(User.condominium_id == condominium_id, User.id != current_user_id))
        db.session.commit()
    finally:
        db.session.info["_audit_in_progress"] = False


@admin_bp.route("/")
def dashboard():
    users_count = db.session.scalar(
        db.select(func.count(User.id)).where(User.condominium_id == current_user.condominium_id)
    )
    logins_count = db.session.scalar(
        db.select(func.count(LoginHistory.id)).where(LoginHistory.condominium_id == current_user.condominium_id)
    )
    audit_count = db.session.scalar(
        db.select(func.count(AuditLog.id)).where(AuditLog.condominium_id == current_user.condominium_id)
    )
    recent_audit = db.session.scalars(
        tenant_filter(AuditLog).order_by(AuditLog.created_at.desc()).limit(8)
    ).all()
    return render_template(
        "admin/dashboard.html",
        users_count=users_count,
        logins_count=logins_count,
        audit_count=audit_count,
        recent_audit=recent_audit,
    )


@admin_bp.route("/reset", methods=["GET", "POST"])
def reset_data():
    if request.method == "POST":
        confirmation = (request.form.get("confirmation") or "").strip().upper()
        if confirmation != "RESETAR":
            flash("Digite RESETAR para confirmar a limpeza completa.", "danger")
            return render_template("admin/reset.html")
        reset_current_condominium_data()
        flash("Base limpa. Apenas seu condomínio e seu usuário administrador foram preservados.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/reset.html")


@admin_bp.route("/usuarios")
def users():
    rows = db.session.scalars(tenant_filter(User).order_by(User.name)).all()
    return render_template("admin/users.html", rows=rows)


@admin_bp.route("/condominios", methods=["GET", "POST"])
def condominiums():
    if request.method == "POST":
        condominium = Condominium()
        try:
            apply_condominium_form(condominium)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("admin.condominiums"))
        db.session.add(condominium)
        db.session.commit()
        flash("Condominio cadastrado.", "success")
        return redirect(url_for("admin.condominiums"))

    rows = db.session.scalars(db.select(Condominium).order_by(Condominium.name)).all()
    return render_template("admin/condominiums.html", rows=rows)


@admin_bp.post("/condominios/<int:condominium_id>/editar")
def edit_condominium(condominium_id):
    condominium = db.session.get(Condominium, condominium_id)
    if not condominium:
        abort(404)
    try:
        apply_condominium_form(condominium)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("admin.condominiums"))
    db.session.commit()
    flash("Condominio atualizado.", "success")
    return redirect(url_for("admin.condominiums"))


@admin_bp.route("/usuarios/novo", methods=["GET", "POST"])
def create_user():
    form = AdminUserForm()
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        if db.session.scalar(db.select(User).where(User.email == email)):
            flash("Já existe usuário com este e-mail.", "danger")
            return render_template("admin/user_form.html", form=form, title="Novo usuário")
        user = User(
            condominium_id=current_user.condominium_id,
            name=form.name.data.strip(),
            email=email,
            phone=form.phone.data,
            role=form.role.data,
            active=form.active.data,
        )
        user.set_password(form.password.data or "SindCON@123")
        db.session.add(user)
        db.session.flush()
        log_audit("user.created", module="admin", entity_type="user", entity_id=user.id, record_label=user.email, details={"role": user.role})
        db.session.commit()
        flash("Usuário cadastrado.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", form=form, title="Novo usuário")


@admin_bp.route("/usuarios/<int:user_id>/editar", methods=["GET", "POST"])
def edit_user(user_id):
    user = db.session.get(User, user_id)
    if not user or (current_user.role != "superadmin" and user.condominium_id != current_user.condominium_id):
        abort(404)
    form = AdminUserForm(obj=user)
    if form.validate_on_submit():
        old = {"name": user.name, "email": user.email, "phone": user.phone, "role": user.role, "active": user.active}
        email = form.email.data.lower().strip()
        existing = db.session.scalar(db.select(User).where(User.email == email, User.id != user.id))
        if existing:
            flash("Já existe outro usuário com este e-mail.", "danger")
            return render_template("admin/user_form.html", form=form, title="Editar usuário", user=user)
        user.name = form.name.data.strip()
        user.email = email
        user.phone = form.phone.data
        user.role = form.role.data
        user.active = form.active.data
        if form.password.data:
            user.set_password(form.password.data)
        new = {"name": user.name, "email": user.email, "phone": user.phone, "role": user.role, "active": user.active}
        changed = {key: {"old": old[key], "new": new[key]} for key in old if old[key] != new[key]}
        if form.password.data:
            changed["password"] = {"old": "***", "new": "***"}
        log_audit("user.updated", module="admin", entity_type="user", entity_id=user.id, record_label=user.email, details={"changed": changed})
        db.session.commit()
        flash("Usuário atualizado.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", form=form, title="Editar usuário", user=user)


@admin_bp.route("/logins")
def login_history():
    rows = db.session.scalars(tenant_filter(LoginHistory).order_by(LoginHistory.created_at.desc()).limit(300)).all()
    return render_template("admin/login_history.html", rows=rows)


@admin_bp.route("/auditoria")
def audit_logs():
    action = request.args.get("action", "").strip()
    module = request.args.get("module", "").strip()
    stmt = tenant_filter(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if module:
        stmt = stmt.where(AuditLog.module == module)
    rows = db.session.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(500)).all()
    return render_template("admin/audit_logs.html", rows=rows, action=action, module=module)


@admin_bp.route("/auditoria/relatorio.csv")
def audit_report_csv():
    rows = db.session.scalars(tenant_filter(AuditLog).order_by(AuditLog.created_at.desc()).limit(2000)).all()
    output = StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["Usuario", "Data", "Hora", "Acao", "Modulo", "Entidade", "Registro", "IP", "Caminho", "Detalhes"])
    for row in rows:
        writer.writerow([
            row.user.email if row.user else "",
            row.created_at.strftime("%d/%m/%Y"),
            row.created_at.strftime("%H:%M:%S"),
            row.action,
            row.module or "",
            row.entity_type or "",
            row.record_label or row.entity_id or "",
            row.ip_address or "",
            row.path or "",
            row.details or {},
        ])
    log_audit("report.generated", module="admin", entity_type="audit_logs", record_label="auditoria.csv", details={"rows": len(rows)})
    db.session.commit()
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=auditoria_sindcon.csv"},
    )


@admin_bp.route("/auditoria/clique", methods=["POST"])
def audit_click():
    data = request.get_json(silent=True) or request.form
    label = (data.get("label") or data.get("text") or "Clique")[:180]
    log_audit(
        "ui.click",
        module=data.get("module") or request.endpoint,
        entity_type="ui",
        record_label=label,
        details={
            "tag": data.get("tag"),
            "href": data.get("href"),
            "page": data.get("page"),
        },
    )
    db.session.commit()
    return jsonify(ok=True)
