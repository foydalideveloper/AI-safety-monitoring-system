# safety_project_backend/app/database/database_manager.py

import sqlite3
import pandas as pd
import logging
import json
from contextlib import contextmanager
from app.config import settings # Import settings to get the DB path

class DatabaseManager:
    """Manages all database operations for logging safety events."""

    def __init__(self, db_path: str = settings.DATABASE_PATH):
        """Initializes the DatabaseManager with the path from the central config."""
        self.db_path = db_path
        self._create_table()

    @contextmanager
    def get_connection(self):
        """
        A context manager to safely handle database connections.
        This is the missing method that main.py needs.
        It ensures the connection is always closed, even if errors occur.
        """
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            yield conn
        except sqlite3.Error as e:
            logging.error(f"Database connection error: {e}")
            raise
        finally:
            if conn:
                conn.close()

    def _create_table(self):
        """Creates the 'events' table if it doesn't exist."""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        camera_id TEXT,
                        track_id INTEGER,
                        details TEXT,
                        snapshot_path TEXT,
                        severity TEXT
                    )
                """)
                conn.commit()
            logging.info(f"Database table 'events' is ready at {self.db_path}")
        except sqlite3.Error as e:
            logging.error(f"Database error during table creation: {e}")

    def log_event(self, event_data: dict):
        """Inserts a new event record into the 'events' table."""
        sql = """
            INSERT INTO events (timestamp, event_type, camera_id, track_id, details, snapshot_path, severity)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                data = (
                    event_data.get('timestamp'),
                    event_data.get('event_type'),
                    event_data.get('camera_id'),
                    event_data.get('track_id'),
                    json.dumps(event_data.get('details')),
                    event_data.get('snapshot_path'),
                    event_data.get('severity')
                )
                cursor.execute(sql, data)
                conn.commit()
            logging.info(f"Successfully logged event for track_id: {event_data.get('track_id')}")
        except sqlite3.Error as e:
            logging.error(f"Failed to log event: {e}")

    def execute_query(self, sql_query: str) -> pd.DataFrame:
        """Safely executes a SELECT SQL query and returns the result as a DataFrame."""
        if not sql_query.strip().upper().startswith("SELECT"):
            logging.warning(f"Blocked non-SELECT query: {sql_query}")
            return pd.DataFrame([{"error": "Only SELECT queries are allowed."}])
        try:
            with self.get_connection() as conn:
                df = pd.read_sql_query(sql_query, conn)
            logging.info(f"Query successful. Found {len(df)} rows.")
            return df
        except sqlite3.Error as e:
            logging.error(f"Database error executing query '{sql_query}': {e}")
            return pd.DataFrame([{"error": f"SQL Error: {e}"}])