from flask import Flask

from app.routes.dashboard import dashboard_bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False

    app.register_blueprint(dashboard_bp)

    return app
