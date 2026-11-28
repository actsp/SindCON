from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

from .balances import latest_saldos_fundos, set_manual_fund_balance
from .fund_classifier import carregar_fundos_condominiais_itens, classificar_compras_por_fundo
from .models import make_purchase_item_model
from .quotes import quote_purchase_item, quote_purchase_items
from .services import KANBAN_COLUMNS, kanban_payload, mark_purchase_bought, purchase_status_label, revert_before_delete


def identity_decorator(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        return view(*args, **kwargs)

    return wrapper


def parse_date(value):
    return date.fromisoformat(value) if value else None


def parse_money(value):
    raw = str(value or "").strip().replace(",", ".")
    if not raw:
        return None
    return Decimal(raw)


def create_purchase_blueprint(
    *,
    db,
    login_required_decorator=None,
    condominium_id_getter=None,
    user_label_getter=None,
    template_name="purchases/index.html",
):
    purchase_bp = Blueprint("purchases", __name__, template_folder="../templates", static_folder="../static")
    PurchaseItem = make_purchase_item_model(db)
    protect = login_required_decorator or identity_decorator

    def current_condominium_id():
        return condominium_id_getter() if condominium_id_getter else None

    def current_user_label():
        return user_label_getter() if user_label_getter else "administrador"

    def base_query():
        stmt = db.select(PurchaseItem)
        cid = current_condominium_id()
        if cid is not None:
            stmt = stmt.where(PurchaseItem.condominium_id == cid)
        return stmt

    def get_item_or_404(item_id):
        item = db.session.get(PurchaseItem, item_id)
        cid = current_condominium_id()
        if not item or (cid is not None and item.condominium_id != cid):
            abort(404)
        return item

    @purchase_bp.route("/", methods=["GET", "POST"])
    @protect
    def index():
        if request.method == "POST":
            try:
                item = PurchaseItem(
                    condominium_id=current_condominium_id(),
                    title=request.form["title"],
                    description=request.form.get("description"),
                    priority=request.form.get("priority", "media"),
                    status=request.form.get("status", "aberta"),
                    category=request.form.get("category"),
                    due_date=parse_date(request.form.get("due_date")),
                    estimated_value=parse_money(request.form.get("estimated_value")),
                    selected_fund=(request.form.get("selected_fund") or "").strip() or None,
                )
            except (InvalidOperation, ValueError):
                flash("Informe um valor estimado valido.", "danger")
                return redirect(url_for("purchases.index"))
            db.session.add(item)
            db.session.commit()
            flash("Compra cadastrada.", "success")
            return redirect(url_for("purchases.index"))

        q = (request.args.get("q") or "").strip()
        stmt = base_query()
        if q:
            stmt = stmt.where(PurchaseItem.title.ilike(f"%{q}%"))
        rows = db.session.scalars(stmt.order_by(PurchaseItem.created_at.desc())).all()
        rows = sorted(rows, key=lambda item: ((item.description or item.title or "").casefold(), item.id))
        return render_template(
            template_name,
            rows=rows,
            quotes=quote_purchase_items(rows),
            funds=classificar_compras_por_fundo(rows),
            fund_options=list(carregar_fundos_condominiais_itens().keys()),
            balances=latest_saldos_fundos(),
            kanban_columns=kanban_payload(rows),
            status_columns=KANBAN_COLUMNS,
        )

    @purchase_bp.post("/<int:item_id>/editar")
    @protect
    def edit(item_id):
        item = get_item_or_404(item_id)
        try:
            item.title = request.form["title"]
            item.description = request.form.get("description")
            item.priority = request.form.get("priority", "media")
            item.status = request.form.get("status", "aberta")
            item.category = request.form.get("category")
            item.due_date = parse_date(request.form.get("due_date"))
            item.estimated_value = parse_money(request.form.get("estimated_value"))
            item.selected_fund = (request.form.get("selected_fund") or "").strip() or None
        except (InvalidOperation, ValueError):
            flash("Informe um valor estimado valido.", "danger")
            return redirect(url_for("purchases.index"))
        db.session.commit()
        flash("Compra atualizada.", "success")
        return redirect(url_for("purchases.index"))

    @purchase_bp.post("/<int:item_id>/excluir")
    @protect
    def delete(item_id):
        item = get_item_or_404(item_id)
        balance_result = revert_before_delete(item)
        db.session.delete(item)
        db.session.commit()
        flash("Compra excluida e saldo revisado." if balance_result.get("reverted") else "Compra excluida.", "success")
        return redirect(url_for("purchases.index"))

    @purchase_bp.post("/<int:item_id>/comprado")
    @protect
    def toggle_bought(item_id):
        item = get_item_or_404(item_id)
        checked = request.form.get("checked") == "1"
        result = mark_purchase_bought(item, checked)
        db.session.commit()
        status = 200 if result["ok"] else 400
        return jsonify({
            "ok": result["ok"],
            "error": result.get("error", ""),
            "status": item.status,
            "status_label": purchase_status_label(item.status),
            "checked": item.status == "comprado",
            "balance": result.get("balance", {}),
        }), status

    @purchase_bp.post("/<int:item_id>/valor-estimado")
    @protect
    def update_estimated_value(item_id):
        item = get_item_or_404(item_id)
        try:
            item.estimated_value = parse_money(request.form.get("estimated_value"))
        except (InvalidOperation, ValueError):
            return jsonify({"ok": False, "error": "Informe um valor estimado valido."}), 400
        db.session.commit()
        return jsonify({"ok": True, "estimated_value": str(item.estimated_value or ""), "quote": quote_purchase_item(item)})

    @purchase_bp.post("/<int:item_id>/fundo")
    @protect
    def update_fund(item_id):
        item = get_item_or_404(item_id)
        selected_fund = (request.form.get("selected_fund") or "").strip()
        available_funds = carregar_fundos_condominiais_itens()
        if selected_fund and selected_fund not in available_funds:
            return jsonify({"ok": False, "error": "Fundo informado nao existe."}), 400
        item.selected_fund = selected_fund or None
        db.session.commit()
        balances = latest_saldos_fundos()
        return jsonify({"ok": True, "selected_fund": item.selected_fund or "", "Saldo_Fundo": balances.get(item.selected_fund, "Saldo nao encontrado") if item.selected_fund else "Saldo nao encontrado"})

    @purchase_bp.post("/fundos/<path:variavel>/saldo")
    @protect
    def update_balance(variavel):
        result = set_manual_fund_balance(variavel, request.form.get("valor_reconhecido"), current_user_label())
        flash("Saldo atualizado." if result.get("updated") else "Informe um saldo valido.", "success" if result.get("updated") else "danger")
        return redirect(url_for("purchases.index"))

    @purchase_bp.post("/api/<int:item_id>/kanban")
    @protect
    def update_kanban(item_id):
        item = get_item_or_404(item_id)
        payload = request.get_json(silent=True) or {}
        status = payload.get("status")
        valid_statuses = {column_id for column_id, _label in KANBAN_COLUMNS}
        if status not in valid_statuses:
            return jsonify({"ok": False, "error": "Status invalido."}), 400
        item.status = status
        item.kanban_position = int(payload.get("kanban_position") or 0)
        db.session.commit()
        return jsonify({"ok": True, "id": item.id, "status": item.status, "kanban_position": item.kanban_position})

    return purchase_bp
