from __future__ import annotations

import os

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError

from app.config import CONFIG_BY_NAME, ProductionConfig
from app.extensions import csrf, db, limiter, migrate


def create_app(config_name: str | object | None = None) -> Flask:
    app = Flask(__name__)
    selected = config_name or os.getenv("FLASK_ENV", "development")
    config = CONFIG_BY_NAME.get(selected, selected) if isinstance(selected, str) else selected
    app.config.from_object(config)

    if config is ProductionConfig:
        ProductionConfig.validate()

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)

    # Import all models before migrations and relationship configuration run.
    from app import models as _models  # noqa: F401
    from app.blueprints import ALL_BLUEPRINTS

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        return (
            render_template(
                "pages/error.html",
                error_title="Your session expired",
                error_message="Refresh the page and try that action again.",
            ),
            400,
        )

    @app.errorhandler(403)
    def forbidden(_error):
        return (
            render_template(
                "pages/error.html",
                error_title="You cannot open this page",
                error_message="Only the people in this call can access it.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("pages/404.html"), 404

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return render_template("pages/error.html"), 500

    return app
