from __future__ import annotations

from datetime import date, datetime
from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, url_for

from .models import make_agenda_event_model
from .services import (
    MONTH_NAMES_PT,
    WEEKDAY_SHORT_PT,
    agenda_month_grid,
    calendar_event_google_link,
    group_events_by_date,
    month_bounds,
    parse_month,
    previous_month,
)


def identity_decorator(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        return view(*args, **kwargs)

    return wrapper


def create_agenda_blueprint(
    *,
    db,
    login_required_decorator=None,
    condominium_id_getter=None,
    template_name="agenda/index.html",
):
    agenda_bp = Blueprint("agenda", __name__, template_folder="../templates", static_folder="../static")
    AgendaEvent = make_agenda_event_model(db)
    protect = login_required_decorator or identity_decorator

    def current_condominium_id():
        return condominium_id_getter() if condominium_id_getter else None

    @agenda_bp.route("/", methods=["GET", "POST"])
    @protect
    def index():
        if request.method == "POST":
            start_at = datetime.fromisoformat(request.form["start_at"])
            event = AgendaEvent(
                condominium_id=current_condominium_id(),
                title=request.form["title"],
                event_type=request.form.get("event_type", "geral") or "geral",
                start_at=start_at,
                end_at=datetime.fromisoformat(request.form["end_at"]) if request.form.get("end_at") else None,
                location=request.form.get("location"),
                description=request.form.get("description"),
            )
            db.session.add(event)
            db.session.commit()
            flash("Evento agendado.", "success")
            return redirect(url_for("agenda.index", mes=start_at.strftime("%Y-%m")))

        month_date = parse_month(request.args.get("mes"))
        month_start, month_end, next_month = month_bounds(month_date)
        stmt = db.select(AgendaEvent).where(
            AgendaEvent.start_at >= month_start,
            AgendaEvent.start_at < month_end,
        )
        condominium_id = current_condominium_id()
        if condominium_id is not None:
            stmt = stmt.where(AgendaEvent.condominium_id == condominium_id)

        rows = db.session.scalars(stmt.order_by(AgendaEvent.start_at)).all()
        google_links = {event.id: calendar_event_google_link(event) for event in rows}
        return render_template(
            template_name,
            rows=rows,
            google_links=google_links,
            events_by_date=group_events_by_date(rows),
            month_date=month_date,
            month_name=MONTH_NAMES_PT[month_date.month],
            weekday_labels=WEEKDAY_SHORT_PT,
            month_grid=agenda_month_grid(month_date, rows),
            previous_month=previous_month(month_date),
            next_month=next_month,
            today=date.today(),
        )

    return agenda_bp
