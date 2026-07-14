"""Cloud SQL Database Connections using SQLAlchemy and Cloud SQL Connector"""
import logging
from typing import Optional

import sqlalchemy
from sqlalchemy import text
from sqlalchemy.engine import Engine
from google.cloud.sql.connector import Connector

from app.config import DatabaseConfig

logger = logging.getLogger(__name__)

# Global connector instance (reuse across app)
_connector: Optional[Connector] = None
_eleave_pool: Optional[Engine] = None
_itas_pool: Optional[Engine] = None


def get_connector() -> Connector:
    """Get or create global Cloud SQL Connector instance."""
    global _connector
    if _connector is None:
        _connector = Connector()
        logger.info("Cloud SQL Connector initialized")
    return _connector


def create_connection_pool(instance_name: str, db_user: str, db_pass: str, db_name: str) -> Engine:
    """Create SQLAlchemy connection pool for Cloud SQL."""
    try:
        connector = get_connector()
        
        def getconn():
            return connector.connect(
                instance_name,
                "pymysql",
                user=db_user,
                password=db_pass,
                db=db_name
            )
        
        pool = sqlalchemy.create_engine(
            "mysql+pymysql://",
            creator=getconn,
            pool_pre_ping=True,  # Enable connection health checks
            echo=False
        )
        
        logger.info(f"Connection pool created for {db_name}")
        return pool
    except Exception as e:
        logger.error(f"Failed to create connection pool: {e}")
        raise


class CloudSQLDatabaseManager:
    """Manages Cloud SQL connections using Connector and SQLAlchemy"""
    
    def __init__(self):
        self.eleave_pool = None
        self.itas_pool = None
        self.connector = None
    
    def initialize(self) -> bool:
        """Initialize connections to both databases."""
        try:
            # Get connector instance
            self.connector = get_connector()
            
            # Create eleave_db connection pool
            self.eleave_pool = create_connection_pool(
                instance_name=DatabaseConfig.DB_INSTANCE_CONNECTION_NAME,
                db_user=DatabaseConfig.ELEAVE_DB_USER,
                db_pass=DatabaseConfig.ELEAVE_DB_PASSWORD,
                db_name=DatabaseConfig.ELEAVE_DB_NAME
            )
            logger.info("eleave_db pool created successfully")
            
            # Create itas_db connection pool
            self.itas_pool = create_connection_pool(
                instance_name=DatabaseConfig.DB_INSTANCE_CONNECTION_NAME,
                db_user=DatabaseConfig.ITAS_DB_USER,
                db_pass=DatabaseConfig.ITAS_DB_PASSWORD,
                db_name=DatabaseConfig.ITAS_DB_NAME
            )
            logger.info("itas_db pool created successfully")
            
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Cloud SQL pools: {e}")
            return False
    
    def test_connection(self, pool_name: str) -> dict:
        """Test a connection pool."""
        try:
            if pool_name == "eleave":
                pool = self.eleave_pool
            elif pool_name == "itas":
                pool = self.itas_pool
            else:
                return {"status": "error", "message": f"Unknown pool: {pool_name}"}
            
            if pool is None:
                return {"status": "error", "message": f"{pool_name} pool not initialized"}
            
            with pool.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                result.close()
            
            return {
                "status": "connected",
                "message": f"{pool_name}_db connected successfully",
                "connection_type": "cloud_sql"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "connection_type": "cloud_sql"
            }
    
    def get_all_status(self) -> dict:
        """Get status of all connections."""
        return {
            "eleave_db": self.test_connection("eleave"),
            "itas_db": self.test_connection("itas")
        }
    
    def execute_query(self, pool_name: str, query: str) -> list:
        """Execute a SELECT query on specified pool."""
        try:
            if pool_name == "eleave":
                pool = self.eleave_pool
            elif pool_name == "itas":
                pool = self.itas_pool
            else:
                raise ValueError(f"Unknown pool: {pool_name}")
            
            with pool.connect() as conn:
                result = conn.execute(text(query))
                rows = result.fetchall()
            
            return rows
        except Exception as e:
            logger.error(f"Query execution failed on {pool_name}: {e}")
            return []
    
    def execute_cross_db_query(self, query: str) -> list:
        """Execute a query that joins both databases."""
        try:
            # Use eleave pool (can reference both with proper connection)
            with self.eleave_pool.connect() as conn:
                result = conn.execute(text(query))
                rows = result.fetchall()
            
            return rows
        except Exception as e:
            logger.error(f"Cross-database query failed: {e}")
            return []
    
    def close(self):
        """Close all connections and connector."""
        try:
            if self.eleave_pool:
                self.eleave_pool.dispose()
            if self.itas_pool:
                self.itas_pool.dispose()
            if self.connector:
                self.connector.close()
            logger.info("All connections closed")
        except Exception as e:
            logger.error(f"Error closing connections: {e}")


# Global database manager
cloud_sql_db_manager = CloudSQLDatabaseManager()
