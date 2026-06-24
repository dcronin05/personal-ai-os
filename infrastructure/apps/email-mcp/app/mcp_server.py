from mcp.server.fastmcp import FastMCP
import os
import smtplib
from email.message import EmailMessage
from app.database import init_db, get_db_connection
from app.sync import fetch_and_sync_emails

mcp = FastMCP("EmailSyncMCP")

# Ensure DB is initialized
init_db()

@mcp.tool()
def sync_recent_emails(limit: int = 50, folder: str = "INBOX") -> str:
    """Connect to the IMAP server and sync the latest emails to the local standalone database."""
    return fetch_and_sync_emails(limit, folder)

@mcp.tool()
def search_local_emails(query: str = "", sender: str = "", limit: int = 20) -> str:
    """Search the standalone email database for downloaded emails."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    sql = "SELECT sender_name, sender, date, subject, body FROM emails WHERE 1=1"
    params = []
    
    if sender:
        sql += " AND (sender LIKE ? OR sender_name LIKE ?)"
        params.extend([f"%{sender}%", f"%{sender}%"])
    if query:
        sql += " AND (subject LIKE ? OR body LIKE ?)"
        params.extend([f"%{query}%", f"%{query}%"])
        
    sql += " ORDER BY date DESC LIMIT ?"
    params.append(limit)
    
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        return "No matching emails found in local database."
        
    results = []
    for row in rows:
        preview = row["body"][:200] + "..." if row["body"] and len(row["body"]) > 200 else (row["body"] or "No content")
        sender_disp = row["sender_name"] if row["sender_name"] else row["sender"]
        results.append(f"Date: {row['date']}\nFrom: {sender_disp}\nSubject: {row['subject']}\nPreview: {preview}")
        
    return "\n---\n".join(results)

@mcp.tool()
def get_email_trends(limit: int = 50) -> str:
    """Analyze recent emails and generate a structured intelligence summary using Gemini."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT sender_name, sender, date, subject, body FROM emails ORDER BY date DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        return "No emails available to analyze. Please run sync_recent_emails first."
        
    emails_text = []
    for i, row in enumerate(rows):
        sender_disp = row["sender_name"] if row["sender_name"] else row["sender"]
        content = row["body"] or ""
        preview = content[:200] + "..." if len(content) > 200 else content
        emails_text.append(f"{i+1}. From: {sender_disp} | Date: {row['date']} | Subject: {row['subject']}\nPreview: {preview}")
        
    emails_formatted = "\n".join(emails_text)
    api_key = os.getenv("GEMINI_API_KEY")
    
    if not api_key:
        # Fallback summary
        senders = {}
        for row in rows:
            s = row["sender_name"] or row["sender"]
            senders[s] = senders.get(s, 0) + 1
        sorted_senders = sorted(senders.items(), key=lambda x: x[1], reverse=True)
        
        summary = f"Analyzed {len(rows)} emails. Configure GEMINI_API_KEY for AI trends.\n\nTop Senders:\n"
        for s, count in sorted_senders[:5]:
            summary += f"- {s}: {count} emails\n"
        return summary
        
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = f"Analyze these {len(rows)} recent emails. Identify 1) Critical updates/actions, 2) Core ongoing discussions/trends. Keep it structured and concise.\n\nEmails:\n{emails_formatted}"
        return model.generate_content(prompt).text
    except Exception as e:
        return f"Error generating trend report with Gemini: {e}"

@mcp.tool()
def send_smtp_email(to: str, subject: str, body: str) -> str:
    """Send an email using SMTP."""
    server = os.environ.get("SMTP_SERVER")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    
    if not all([server, user, password]):
        return "SMTP credentials not configured."
        
    msg = EmailMessage()
    msg.set_content(body)
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to
    
    try:
        with smtplib.SMTP(server, port) as s:
            s.starttls()
            s.login(user, password)
            s.send_message(msg)
        return "Email sent successfully."
    except Exception as e:
        return f"Error sending email: {e}"

if __name__ == "__main__":
    if os.environ.get("MCP_TRANSPORT") == "sse":
        mcp.run(transport="sse")
    else:
        mcp.run()
