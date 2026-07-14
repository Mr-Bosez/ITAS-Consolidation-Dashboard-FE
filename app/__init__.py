import logging
from flask import Flask

from app.config import AppConfig
from app.database import db_manager
from app.routes.dashboard import dashboard_bp

logger = logging.getLogger(__name__)


def create_app() -> Flask:
    app = Flask(__name__)
    
    # Load configuration
    app.config["JSON_SORT_KEYS"] = AppConfig.JSON_SORT_KEYS
    app.config["DEBUG"] = AppConfig.DEBUG
    app.config["USE_JSON_ONLY"] = AppConfig.USE_JSON_ONLY
    
    if not AppConfig.USE_JSON_ONLY:
        logger.info("Initializing database manager...")
        db_manager.initialize_connections()
    else:
        logger.info("JSON-only mode enabled. Skipping database initialization.")
    
    # Register blueprints
    app.register_blueprint(dashboard_bp)
    
    # Register teardown to close DB connections
    @app.teardown_appcontext
    def teardown_db(exception):
        pass  # SQLAlchemy handles connection pooling
    
    return app
