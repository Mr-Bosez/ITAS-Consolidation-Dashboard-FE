"""Database connection and management."""
import logging
import os
import threading
import time
from typing import Optional, Dict, Any
import certifi
import pymysql
from pymysql.cursors import DictCursor

from app.config import DatabaseConfig

logger = logging.getLogger(__name__)

# Ensure Google auth HTTP calls trust a valid CA bundle on Windows/Python 3.14.
if not os.environ.get("SSL_CERT_FILE"):
    os.environ["SSL_CERT_FILE"] = certifi.where()
if not os.environ.get("REQUESTS_CA_BUNDLE"):
    os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()


# Try to import Cloud SQL Connector (optional)
try:
    from google.cloud.sql.connector import Connector
    CLOUD_SQL_CONNECTOR_AVAILABLE = True
except ImportError:
    CLOUD_SQL_CONNECTOR_AVAILABLE = False
    logger.warning("google-cloud-sql-connector not available - Cloud SQL Proxy connections will not work")


class DatabaseConnection:
    """Manages a single database connection."""
    
    def __init__(self, host: str, port: int, database: str, user: str, password: str, 
                 db_name: str, instance_connection_name: str = None):
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.db_name = db_name
        self.instance_connection_name = instance_connection_name
        self.connection = None
        self.connection_type = "direct"  # or "cloud_sql"
    
    def connect(self) -> bool:
        """Establish connection to the database."""
        try:
            # Try Cloud SQL connection if instance name is provided
            if self.instance_connection_name and CLOUD_SQL_CONNECTOR_AVAILABLE:
                return self._connect_cloud_sql()
            else:
                return self._connect_direct()
        except Exception as e:
            logger.warning(f"Failed to connect to {self.db_name}: {e}")
            return False
    
    def _connect_cloud_sql(self) -> bool:
        """Connect using Cloud SQL Proxy connector."""
        try:
            from google.cloud.sql.connector import Connector
            
            connector = Connector()
            
            # Get connection function for Cloud SQL
            getconn = lambda: connector.connect(
                self.instance_connection_name,
                "pymysql",
                user=self.user,
                password=self.password,
                db=self.database
            )
            
            # Create connection pool
            self.connection = getconn()
            self.connection_type = "cloud_sql"
            logger.info(f"Connected to {self.db_name} via Cloud SQL Proxy")
            return True
        except Exception as e:
            logger.warning(f"Cloud SQL connection failed, falling back to direct: {e}")
            return self._connect_direct()
    
    def _connect_direct(self) -> bool:
        """Connect directly to MySQL server."""
        # Try without SSL first, then with SSL if that fails
        connection_attempts = [
            {
                'name': 'No SSL',
                'params': {
                    'host': self.host,
                    'port': self.port,
                    'user': self.user,
                    'password': self.password,
                    'database': self.database,
                    'cursorclass': DictCursor,
                    'autocommit': True,
                    'connect_timeout': 2,
                    'read_timeout': 3,
                    'write_timeout': 3,
                    'ssl_disabled': True
                }
            },
            {
                'name': 'With SSL (no verify)',
                'params': {
                    'host': self.host,
                    'port': self.port,
                    'user': self.user,
                    'password': self.password,
                    'database': self.database,
                    'cursorclass': DictCursor,
                    'autocommit': True,
                    'connect_timeout': 2,
                    'read_timeout': 3,
                    'write_timeout': 3,
                    'ssl': {'ssl': True, 'check_hostname': False, 'verify_cert': False}
                }
            }
        ]
        
        for attempt in connection_attempts:
            try:
                self.connection = pymysql.connect(**attempt['params'])
                self.connection_type = "direct"
                logger.info(f"Connected to {self.db_name} directly ({attempt['name']})")
                return True
            except Exception as e:
                logger.debug(f"Connection attempt '{attempt['name']}' failed: {e}")
        
        logger.warning(f"Failed to connect to {self.db_name}: All connection attempts exhausted")
        return False
    
    def test_connection(self) -> bool:
        """Test the database connection."""
        try:
            if self.connection is None:
                return False
            
            with self.connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                logger.info(f"Connection to {self.db_name} is healthy")
            return True
        except Exception as e:
            logger.error(f"Connection test failed for {self.db_name}: {e}")
            return False
    
    def execute_query(self, query: str, params: tuple = None) -> Optional[list]:
        """Execute a SELECT query."""
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params or ())
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"Query execution failed for {self.db_name}: {e}")
            return None
    
    def execute_update(self, query: str, params: tuple = None) -> bool:
        """Execute INSERT, UPDATE, or DELETE query."""
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params or ())
                self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Update execution failed for {self.db_name}: {e}")
            self.connection.rollback()
            return False
    
    def close(self):
        """Close the database connection."""
        try:
            if self.connection:
                self.connection.close()
                logger.info(f"Closed connection to {self.db_name}")
        except Exception as e:
            logger.error(f"Error closing {self.db_name} connection: {e}")


class DatabaseManager:
    """Manages connections to multiple databases."""
    
    def __init__(self):
        self.eleave_db = None
        self.itas_db = None
        self._connection_lock = threading.Lock()
        self._reconnect_thread = None
        self._should_reconnect = True
    
    def initialize_connections(self) -> bool:
        """Initialize database connection objects (non-blocking)."""
        try:
            # Create connection objects
            self.eleave_db = DatabaseConnection(
                host=DatabaseConfig.ELEAVE_DB_HOST,
                port=DatabaseConfig.ELEAVE_DB_PORT,
                database=DatabaseConfig.ELEAVE_DB_NAME,
                user=DatabaseConfig.ELEAVE_DB_USER,
                password=DatabaseConfig.ELEAVE_DB_PASSWORD,
                db_name="eleave_db",
                instance_connection_name=DatabaseConfig.DB_INSTANCE_CONNECTION_NAME
            )
            
            self.itas_db = DatabaseConnection(
                host=DatabaseConfig.ITAS_DB_HOST,
                port=DatabaseConfig.ITAS_DB_PORT,
                database=DatabaseConfig.ITAS_DB_NAME,
                user=DatabaseConfig.ITAS_DB_USER,
                password=DatabaseConfig.ITAS_DB_PASSWORD,
                db_name="itas_db",
                instance_connection_name=DatabaseConfig.DB_INSTANCE_CONNECTION_NAME
            )
            
            # Start background connection thread (non-blocking)
            self._start_background_connection()
            
            return True
        except Exception as e:
            logger.error(f"Failed to initialize database objects: {e}")
            return False
    
    def _start_background_connection(self):
        """Start background thread to establish connections."""
        if self._reconnect_thread is None or not self._reconnect_thread.is_alive():
            self._should_reconnect = True
            self._reconnect_thread = threading.Thread(target=self._background_connect, daemon=True)
            self._reconnect_thread.start()
            logger.info("Started background database connection thread")
    
    def _background_connect(self):
        """Background thread to establish and maintain connections."""
        while self._should_reconnect:
            try:
                with self._connection_lock:
                    # Attempt to connect if not already connected
                    if self.eleave_db and self.eleave_db.connection is None:
                        logger.debug("Attempting to connect to eleave_db...")
                        if self.eleave_db.connect():
                            logger.info("eleave_db connected!")
                    
                    if self.itas_db and self.itas_db.connection is None:
                        logger.debug("Attempting to connect to itas_db...")
                        if self.itas_db.connect():
                            logger.info("itas_db connected!")
                
                # Wait before retrying
                time.sleep(5)
            except Exception as e:
                logger.debug(f"Background connection error: {e}")
                time.sleep(5)
    
    def reconnect(self) -> dict:
        """Manually reconnect to databases."""
        try:
            with self._connection_lock:
                # Close existing connections
                if self.eleave_db and self.eleave_db.connection:
                    self.eleave_db.close()
                if self.itas_db and self.itas_db.connection:
                    self.itas_db.close()
                
                # Attempt reconnection
                eleave_ok = self.eleave_db.connect() if self.eleave_db else False
                itas_ok = self.itas_db.connect() if self.itas_db else False
                
                return {
                    "success": eleave_ok and itas_ok,
                    "eleave_db": "connected" if eleave_ok else "disconnected",
                    "itas_db": "connected" if itas_ok else "disconnected"
                }
        except Exception as e:
            logger.error(f"Reconnection failed: {e}")
            return {"success": False, "error": str(e)}
    
    
    def get_connection_status(self, db_name: str) -> dict:
        """Get connection status for a specific database."""
        if db_name.lower() == "eleave":
            db = self.eleave_db
        elif db_name.lower() == "itas":
            db = self.itas_db
        else:
            return {"status": "unknown", "message": "Database not found"}
        
        if db is None:
            return {
                "status": "not_initialized",
                "message": "Database connection not initialized",
                "connection_type": None
            }
        
        if db.connection is None:
            return {
                "status": "disconnected",
                "message": "Not connected. Click Reconnect to try.",
                "connection_type": None,
                "host": db.host,
                "port": db.port,
                "database": db.database
            }
        
        try:
            with db.connection.cursor() as cursor:
                cursor.execute("SELECT 1 as test")
                result = cursor.fetchone()
            return {
                "status": "connected",
                "message": "Successfully connected and verified",
                "connection_type": db.connection_type,
                "host": db.host,
                "port": db.port,
                "database": db.database,
                "test_query": result
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Connection error: {str(e)[:100]}",
                "connection_type": db.connection_type,
                "host": db.host,
                "port": db.port,
                "database": db.database
            }
    
    def get_all_status(self) -> dict:
        """Get connection status for all databases."""
        with self._connection_lock:
            return {
                "eleave_db": self.get_connection_status("eleave"),
                "itas_db": self.get_connection_status("itas")
            }



# Global database manager instance
db_manager = DatabaseManager()

