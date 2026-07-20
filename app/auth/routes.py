from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_user, logout_user
from ..audit import log_audit, log_login
from ..extensions import db
from ..forms import LoginForm
from ..models import User

auth_bp = Blueprint("auth", __name__, template_folder="../templates")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        user = db.session.scalar(db.select(User).where(User.email == email))
        if user and user.check_password(form.password.data):
            log_login(email, True, user=user)
            log_audit("login.success", module="auth", entity_type="user", entity_id=user.id, record_label=user.email, user=user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("main.dashboard"))
        log_login(email, False, user=user, failure_reason="Credenciais invalidas")
        db.session.commit()
        flash("E-mail ou senha inválidos.", "danger")
    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout")
def logout():
    if current_user.is_authenticated:
        log_audit("logout", module="auth", entity_type="user", entity_id=current_user.id, record_label=current_user.email)
        db.session.commit()
    logout_user()
    return redirect(url_for("auth.login"))
