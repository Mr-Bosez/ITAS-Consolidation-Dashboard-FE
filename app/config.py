"""Database and application configuration."""
import os
from dotenv import load_dotenv

load_dotenv()


class DatabaseConfig:
    """Database configuration for multiple databases."""
    
    # eleave_db Configuration
    ELEAVE_DB_HOST = os.getenv("ELEAVE_DB_HOST", "localhost")
    ELEAVE_DB_PORT = int(os.getenv("ELEAVE_DB_PORT", 3306))
    ELEAVE_DB_NAME = os.getenv("ELEAVE_DB_NAME", "eleave_db")
    ELEAVE_DB_USER = os.getenv("ELEAVE_DB_USER", "root")
    ELEAVE_DB_PASSWORD = os.getenv("ELEAVE_DB_PASSWORD", "")
    
    # itas_db Configuration
    ITAS_DB_HOST = os.getenv("ITAS_DB_HOST", "localhost")
    ITAS_DB_PORT = int(os.getenv("ITAS_DB_PORT", 3306))
    ITAS_DB_NAME = os.getenv("ITAS_DB_NAME", "itas_db")
    ITAS_DB_USER = os.getenv("ITAS_DB_USER", "root")
    ITAS_DB_PASSWORD = os.getenv("ITAS_DB_PASSWORD", "")
    
    # Cloud SQL Configuration (optional)
    DB_INSTANCE_CONNECTION_NAME = os.getenv("DB_INSTANCE_CONNECTION_NAME", "")


class AppConfig:
    """Flask application configuration."""
    
    DEBUG = os.getenv("DEBUG", "True").lower() == "true"
    USE_JSON_ONLY = os.getenv("USE_JSON_ONLY", "True").lower() == "true"
    JSON_SORT_KEYS = False
    TESTING = False

