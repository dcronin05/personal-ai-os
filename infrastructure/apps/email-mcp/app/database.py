import sqlite3
import os
import time

DB_DIR = "/data" if os.path.exists("/data") else os.path.dirname(os.path.dirname(__file__))
DB_PATH = os.path.join(DB_DIR, 'emails.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=60.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            id TEXT PRIMARY KEY,
            message_id TEXT UNIQUE,
            sender TEXT,
            sender_name TEXT,
            recipient TEXT,
            recipient_name TEXT,
            date TEXT,
            subject TEXT,
            body TEXT,
            folder TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_email_batch(emails_data):
    """Save emails safely with WAL and yielding lock."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    saved_count = 0
    for data in emails_data:
        try:
            cursor.execute("""
                INSERT OR IGNORE INTO emails (id, message_id, sender, sender_name, recipient, recipient_name, date, subject, body, folder)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['id'], data['message_id'], data['sender'], data['sender_name'], 
                data['recipient'], data['recipient_name'], data['date'], 
                data['subject'], data['body'], data['folder']
            ))
            if cursor.rowcount > 0:
                saved_count += 1
                
            conn.commit()
            time.sleep(0.05)  # Yield the write-lock to allow concurrent readers/writers
        except Exception as e:
            print(f"DB Error saving email {data.get('message_id')}: {e}")
            
    conn.close()
    return saved_count
