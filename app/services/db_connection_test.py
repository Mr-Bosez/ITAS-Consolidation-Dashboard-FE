"""Database connection testing and diagnostics service."""
import logging
import socket
import time
from typing import Dict, Any

import pymysql

from app.config import DatabaseConfig
from app.database import db_manager

logger = logging.getLogger(__name__)


class DatabaseConnectionTester:
    """Test and diagnose database connectivity issues."""
    
    @staticmethod
    def test_host_connectivity(host: str, port: int, timeout: int = 5) -> Dict[str, Any]:
        """Test if host is reachable via TCP."""
        try:
            socket.create_connection((host, port), timeout=timeout)
            return {
                "status": "reachable",
                "message": f"Host {host}:{port} is reachable"
            }
        except socket.timeout:
            return {
                "status": "timeout",
                "message": f"Timeout connecting to {host}:{port} (network unreachable or firewall blocked)"
            }
        except socket.gaierror:
            return {
                "status": "dns_error",
                "message": f"Could not resolve hostname {host}"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Connection error: {str(e)}"
            }
    
    @staticmethod
    def test_mysql_connection(host: str, port: int, database: str, user: str, 
                            password: str, timeout: int = 5) -> Dict[str, Any]:
        """Test MySQL database connection."""
        try:
            conn = pymysql.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                database=database,
                charset='utf8mb4',
                connect_timeout=timeout
            )
            
            # Test the connection
            with conn.cursor() as cursor:
                cursor.execute("SELECT VERSION()")
                version = cursor.fetchone()
            
            conn.close()
            
            return {
                "status": "connected",
                "message": f"Successfully connected to MySQL {version}",
                "version": str(version)
            }
        except pymysql.err.OperationalError as e:
            error_code = e.args[0] if e.args else "Unknown"
            return {
                "status": "connection_error",
                "message": f"MySQL Error {error_code}: {e.args[1] if len(e.args) > 1 else str(e)}",
                "error_code": error_code
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Unexpected error: {str(e)}"
            }
    
    @staticmethod
    def test_all_databases() -> Dict[str, Any]:
        """Test all configured databases."""
        results = {}
        
        databases = [
            {
                "name": "eleave_db",
                "host": DatabaseConfig.ELEAVE_DB_HOST,
                "port": DatabaseConfig.ELEAVE_DB_PORT,
                "database": DatabaseConfig.ELEAVE_DB_NAME,
                "user": DatabaseConfig.ELEAVE_DB_USER,
                "password": DatabaseConfig.ELEAVE_DB_PASSWORD
            },
            {
                "name": "itas_db",
                "host": DatabaseConfig.ITAS_DB_HOST,
                "port": DatabaseConfig.ITAS_DB_PORT,
                "database": DatabaseConfig.ITAS_DB_NAME,
                "user": DatabaseConfig.ITAS_DB_USER,
                "password": DatabaseConfig.ITAS_DB_PASSWORD
            }
        ]
        
        for db_config in databases:
            db_name = db_config["name"]
            
            # Test host connectivity first
            host_test = DatabaseConnectionTester.test_host_connectivity(
                db_config["host"],
                db_config["port"],
                timeout=3
            )
            
            results[db_name] = {
                "host_test": host_test
            }
            
            # If host is reachable, test MySQL connection
            if host_test["status"] == "reachable":
                mysql_test = DatabaseConnectionTester.test_mysql_connection(
                    db_config["host"],
                    db_config["port"],
                    db_config["database"],
                    db_config["user"],
                    db_config["password"],
                    timeout=3
                )
                results[db_name]["mysql_test"] = mysql_test
                results[db_name]["overall_status"] = mysql_test["status"]
            else:
                results[db_name]["mysql_test"] = None
                results[db_name]["overall_status"] = "host_unreachable"
        
        return results
    
    @staticmethod
    def reconnect_all_databases() -> Dict[str, Any]:
        """Attempt to reconnect all databases."""
        logger.info("Attempting to reconnect to all databases...")
        
        # Re-initialize connections
        db_manager.initialize_connections()
        
        # Get current status
        status = db_manager.get_all_status()
        
        return {
            "message": "Reconnection attempt completed",
            "databases": status
        }
