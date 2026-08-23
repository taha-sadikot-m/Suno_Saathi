from flask import Blueprint, jsonify, render_template
from sqlalchemy import text

from app.extensions import db

bp = Blueprint("pages", __name__)


@bp.get("/")
def landing():
    return render_template("pages/landing.html", user=None, active_nav=None)


@bp.get("/healthz")
def healthz():
    db.session.execute(text("SELECT 1"))
    return jsonify({"status": "ok"})
