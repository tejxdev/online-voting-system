import os
import sqlite3
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

# Check if PostgreSQL is being used (for Render/Cloud)
USE_POSTGRES = os.getenv('DATABASE_URL') is not None

if USE_POSTGRES:
    # PostgreSQL connection pool
    db_pool = psycopg2.pool.SimpleConnectionPool(
        1, 20,
        dsn=os.getenv('DATABASE_URL')
    )
else:
    # SQLite for local development
    pass

def get_db_config():
    if USE_POSTGRES:
        return {
            'db_type': 'postgres',
            'url': os.getenv('DATABASE_URL')
        }
    else:
        return {
            'db_type': 'sqlite',
            'db_file': os.getenv('SQLITE_DB_PATH', 'voting_db.sqlite3')
        }

def get_db_connection():
    config = get_db_config()
    
    if config['db_type'] == 'postgres':
        # PostgreSQL connection
        conn = db_pool.getconn()
        return conn
    else:
        # SQLite connection (local development)
        conn = sqlite3.connect(config['db_file'], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        return conn

def close_db_connection(conn):
    """Close database connection properly"""
    if USE_POSTGRES:
        db_pool.putconn(conn)
    else:
        conn.close()
