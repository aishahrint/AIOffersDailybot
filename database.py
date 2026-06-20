import sqlite3
import os

DB_PATH = os.getenv('DB_PATH', 'offers.db')

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True) if os.path.dirname(DB_PATH) else None
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS seen_offers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ai_name TEXT NOT NULL,
            offer_url TEXT NOT NULL UNIQUE,
            offer_title TEXT,
            seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def is_seen(url: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT 1 FROM seen_offers WHERE offer_url = ?', (url,))
    result = c.fetchone()
    conn.close()
    return result is not None

def mark_seen(ai_name: str, url: str, title: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute(
            'INSERT INTO seen_offers (ai_name, offer_url, offer_title) VALUES (?, ?, ?)',
            (ai_name, url, title)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()
