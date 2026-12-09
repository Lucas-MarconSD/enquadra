"""
Core Catalog: Database Initialization
=====================================

Initializes the SQLite database and defines the schema for the image catalog.
"""
import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

def create_connection(db_path: Path) -> sqlite3.Connection | None:
    """
    Creates a database connection to the SQLite database specified by db_path.
    
    :param db_path: Path to the database file.
    :return: Connection object or None if an error occurs.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = None
    try:
        conn = sqlite3.connect(db_path, check_same_thread=False, timeout=10.0)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=10000;")
        logger.info(f"SQLite connection to {db_path} established (WAL mode enabled).")
        return conn
    except sqlite3.Error as e:
        logger.error(f"Error connecting to database {db_path}: {e}")
        
    return None

def create_table(conn: sqlite3.Connection):
    """
    Creates the images table with the required schema.
    
    :param conn: Connection object.
    """
    table_sql = """
    CREATE TABLE IF NOT EXISTS images (
        id TEXT PRIMARY KEY,
        path TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        extension TEXT,
        size INTEGER,
        width INTEGER,
        height INTEGER,
        created_date TEXT,
        status TEXT,
        thumbnail_path TEXT,
        preview_path TEXT,
        metadata_json TEXT
    );
    """
    try:
        c = conn.cursor()
        c.execute(table_sql)
        conn.commit()
        logger.info("Table 'images' created or already exists.")
    except sqlite3.Error as e:
        logger.error(f"Error creating table: {e}")

def initialize_database(db_path: Path) -> sqlite3.Connection:
    """
    Initializes the database, creating it and the table if they don't exist.
    
    :param db_path: Path to the database file.
    :return: A valid database connection.
    """
    conn = create_connection(db_path)
    if conn is not None:
        create_table(conn)
        return conn
    else:
        # In a real app, you might want a more robust fallback
        raise ConnectionError(f"Failed to initialize database at {db_path}")

