import os
import imaplib
import email
from email.header import decode_header
import datetime
from email.utils import parseaddr, parsedate_to_datetime
import uuid
import re
from html.parser import HTMLParser
from app.database import save_email_batch, get_db_connection

# Increase imaplib limit for very large inboxes
imaplib._MAXLINE = 10000000


def decode_mime_words(s):
    if not s:
        return ""
    decoded_words = []
    try:
        parts = decode_header(s)
        for part, encoding in parts:
            if isinstance(part, bytes):
                try:
                    decoded_words.append(part.decode(encoding or 'utf-8', errors='ignore'))
                except Exception:
                    decoded_words.append(part.decode('latin-1', errors='ignore'))
            else:
                decoded_words.append(part)
        return "".join(decoded_words).strip()
    except Exception:
        return str(s)

class HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text = []
    def handle_data(self, d):
        self.text.append(d)
    def get_data(self):
        return ''.join(self.text)

def strip_tags(html):
    try:
        s = HTMLStripper()
        s.feed(html)
        return s.get_data()
    except Exception:
        return re.sub(r'<[^>]+>', '', html)

def get_email_body(msg):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition"))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                try:
                    payload = part.get_payload(decode=True)
                    charset = part.get_content_charset() or 'utf-8'
                    body = payload.decode(charset, errors='ignore')
                    break
                except Exception:
                    pass
        else:
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))
                if content_type == "text/html" and "attachment" not in content_disposition:
                    try:
                        payload = part.get_payload(decode=True)
                        charset = part.get_content_charset() or 'utf-8'
                        html_content = payload.decode(charset, errors='ignore')
                        body = strip_tags(html_content)
                        break
                    except Exception:
                        pass
    else:
        content_type = msg.get_content_type()
        try:
            payload = msg.get_payload(decode=True)
            charset = msg.get_content_charset() or 'utf-8'
            raw_body = payload.decode(charset, errors='ignore')
            if content_type == "text/html":
                body = strip_tags(raw_body)
            else:
                body = raw_body
        except Exception:
            pass
            
    body = re.sub(r'\n\s*\n', '\n\n', body)
    return body.strip()

import json

def fetch_and_sync_emails(limit=50, folder="INBOX"):
    accounts_json = os.getenv("IMAP_ACCOUNTS")
    accounts = []
    if accounts_json:
        try:
            accounts = json.loads(accounts_json)
        except Exception as e:
            return f"Error parsing IMAP_ACCOUNTS JSON: {e}"
    else:
        # Fallback to legacy single account
        imap_server = os.getenv("IMAP_SERVER")
        imap_port = int(os.getenv("IMAP_PORT", "993"))
        imap_username = os.getenv("IMAP_USERNAME")
        imap_password = os.getenv("IMAP_PASSWORD")
        if imap_server and imap_username and imap_password:
            accounts.append({
                "name": "Default",
                "server": imap_server,
                "port": imap_port,
                "user": imap_username,
                "pass": imap_password
            })
            
    if not accounts:
        return "No IMAP accounts configured in .env."

    results_log = []
    
    for acc in accounts:
        imap_server = acc["server"]
        imap_port = int(acc.get("port", 993))
        imap_username = acc["user"]
        imap_password = acc["pass"]
        acc_name = acc.get("name", imap_username)
        
        try:
            mail = imaplib.IMAP4_SSL(imap_server, imap_port)
            mail.login(imap_username, imap_password)
            
            status, data = mail.select(folder)
            if status != "OK":
                mail.logout()
                results_log.append(f"[{acc_name}] Failed to select folder '{folder}'")
                continue

            try:
                total_messages = int(data[0].decode('utf-8'))
            except (IndexError, ValueError):
                mail.logout()
                results_log.append(f"[{acc_name}] Failed to determine message count.")
                continue

            if total_messages == 0:
                mail.logout()
                results_log.append(f"[{acc_name}] No emails in folder.")
                continue

            start_num = max(1, total_messages - limit + 1)
            target_nums = [str(i).encode('utf-8') for i in range(total_messages, start_num - 1, -1)]

            skipped_count = 0
            errors_count = 0
            emails_to_save = []
            
            conn = get_db_connection()
            cursor = conn.cursor()

            for num in target_nums:
                try:
                    status, data = mail.fetch(num, "(BODY[HEADER.FIELDS (MESSAGE-ID)])")
                    if status != "OK":
                        errors_count += 1
                        continue
                    
                    header_data = data[0][1]
                    msg_id_match = re.search(r'(?i)Message-ID:\s*(<[^>]+>)', header_data.decode('utf-8', errors='ignore'))
                    message_id = msg_id_match.group(1).strip() if msg_id_match else f"imap-uid-{num.decode('utf-8')}-{imap_username}"
                    
                    cursor.execute("SELECT id FROM emails WHERE message_id = ?", (message_id,))
                    if cursor.fetchone():
                        skipped_count += 1
                        continue

                    status, data = mail.fetch(num, "(RFC822)")
                    if status != "OK":
                        errors_count += 1
                        continue

                    msg = email.message_from_bytes(data[0][1])
                    subject = decode_mime_words(msg.get("Subject")) or "(No Subject)"
                    from_name, from_email = parseaddr(msg.get("From") or "")
                    to_name, to_email = parseaddr(msg.get("To") or "")
                    
                    from_name = decode_mime_words(from_name)
                    to_name = decode_mime_words(to_name)

                    date_str = msg.get("Date")
                    parsed_date = None
                    if date_str:
                        try:
                            parsed_date = parsedate_to_datetime(date_str)
                        except Exception:
                            pass
                    
                    date_iso = parsed_date.isoformat() if parsed_date else datetime.datetime.now().isoformat()
                    body = get_email_body(msg)

                    emails_to_save.append({
                        "id": str(uuid.uuid4()),
                        "message_id": message_id,
                        "sender": from_email,
                        "sender_name": from_name,
                        "recipient": to_email,
                        "recipient_name": to_name,
                        "date": date_iso,
                        "subject": f"[{acc_name}] {subject}",
                        "body": body,
                        "folder": folder
                    })
                except Exception as e:
                    errors_count += 1

            conn.close()
            mail.logout()
            
            if emails_to_save:
                saved_count = save_email_batch(emails_to_save)
                results_log.append(f"[{acc_name}] Synced {saved_count} new emails. Skipped {skipped_count}.")
            else:
                results_log.append(f"[{acc_name}] No new emails. Skipped {skipped_count}.")

        except Exception as e:
            results_log.append(f"[{acc_name}] Error: {e}")

    return "\n".join(results_log)
