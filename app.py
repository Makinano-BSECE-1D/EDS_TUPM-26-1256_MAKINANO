"""Flask entry point: authentication, protected dashboard, protected output files."""
import os
import secrets

from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, url_for)
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf import CSRFProtect

import config as cfg
from analysis.pipeline import PipelineError, load_summary, run_pipeline
from forms import LoginForm, RegisterForm
from models import User, db

login_manager = LoginManager()
csrf = CSRFProtect()
OUTPUT_FOLDERS = {"static", "animations", "tables"}  # only these folders can be served


def create_app():
    app = Flask(__name__)
    # Set SECRET_KEY in the environment for real use (see README). Without it a random
    # key is made at start-up, which signs everyone out whenever the app restarts.
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"  # saved in instance/
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "login"
    login_manager.login_message = "Sign in to open the research dashboard."
    login_manager.login_message_category = "info"

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    with app.app_context():
        db.create_all()

    # ------------------------------------------------------------------ auth
    @app.route("/")
    def index():
        return redirect(url_for("dashboard" if current_user.is_authenticated else "login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        form = RegisterForm()
        if form.validate_on_submit():
            user = User(username=form.username.data.strip(), email=form.email.data.strip().lower())
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            return render_template("register_success.html", username=user.username)
        return render_template("register.html", form=form)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter(User.username.ilike(form.username.data.strip())).first()
            if user and user.check_password(form.password.data):
                login_user(user, remember=form.remember.data)
                nxt = request.args.get("next", "")
                if nxt.startswith("/") and not nxt.startswith("//"):  # only local redirects
                    return redirect(nxt)
                return redirect(url_for("dashboard"))
            flash("Incorrect username or password. Check both and try again.", "error")
        return render_template("login.html", form=form)

    @app.route("/logout", methods=["POST"])
    def logout():
        logout_user()
        return render_template("logout.html")

    # ------------------------------------------------------------- dashboard
    @app.route("/dashboard")
    @login_required
    def dashboard():
        summary = load_summary()
        has_data = bool(list(cfg.DATA_DIR.glob("*.csv"))) or bool(cfg.DATA_FILE)
        return render_template("dashboard.html", s=summary, has_data=has_data, cfg=cfg)

    @app.route("/run-analysis", methods=["POST"])
    @login_required
    def run_analysis():
        try:
            summary = run_pipeline()
            flash(f"Analysis finished: {summary['rows_analyzed']} cleaned observations.", "success")
        except PipelineError as exc:
            flash(str(exc), "error")
        except Exception:  # unexpected: keep the details in the terminal, show a safe message
            app.logger.exception("Pipeline failed")
            flash("The analysis failed unexpectedly. Check the terminal for the error details.", "error")
        return redirect(url_for("dashboard"))

    @app.route("/outputs/<folder>/<path:filename>")
    @login_required
    def outputs(folder, filename):
        if folder not in OUTPUT_FOLDERS:
            abort(404)
        return send_from_directory(cfg.OUT_DIR / folder, filename)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)