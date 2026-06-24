import sqlite3
import requests
import time
import os

DB_PATH = '/mnt/storage/appdata/email-mcp/emails.db'
MEMEX_URL = 'http://localhost:8001/api/ingest'

def run_bridge():
    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH, timeout=60.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.row_factory = sqlite3.Row
    
    # Ensure tracking column exists
    try:
        conn.execute("ALTER TABLE emails ADD COLUMN memex_ingested INTEGER DEFAULT 0")
        conn.commit()
    except sqlite3.OperationalError:
        pass # Column already exists
        
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM emails WHERE memex_ingested = 0 ORDER BY date ASC LIMIT 20")
    rows = cursor.fetchall()
    
    if not rows:
        print("No new emails to push to Memex.")
        return
        
    for row in rows:
        sender_disp = row["sender_name"] if row["sender_name"] else row["sender"]
        text = f"Email from {sender_disp} ({row['sender']}) to {row['recipient_name']} ({row['recipient']})\n"
        text += f"Date: {row['date']}\n"
        text += f"Subject: {row['subject']}\n\n"
        text += f"{row['body']}"
        
        payload = {
            "text": text,
            "draft": False,
            "source": "email-bridge"
        }
        
        try:
            print(f"Pushing email to Memex: '{row['subject']}'...")
            resp = requests.post(MEMEX_URL, json=payload, timeout=30.0)
            if resp.status_code == 200:
                print(f"  -> Success! Entity ID: {resp.json().get('entity_id')}")
                conn.execute("UPDATE emails SET memex_ingested = 1 WHERE id = ?", (row["id"],))
                conn.commit()
                # Crucial safety yield for SQLite write locks per AGENTS.md rule
                time.sleep(0.05)
            else:
                print(f"  -> Failed. Memex returned {resp.status_code}: {resp.text}")
        except Exception as e:
            print(f"  -> Error reaching Memex: {e}")
            
    conn.close()

if __name__ == "__main__":
    run_bridge()
