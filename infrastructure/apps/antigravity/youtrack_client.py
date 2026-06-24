#!/usr/bin/env python3
import sys
import os
import json
import urllib.request
import urllib.parse
import datetime
import mimetypes
import uuid
def get_auth_token(agent_mode=None):
    # If explicitly in agent mode OR (not explicitly false AND environment variable demands it)
    is_agent = agent_mode is True or (agent_mode is None and os.environ.get("ANTIGRAVITY_AGENT") == "1")
    
    if is_agent:
        token = os.environ.get("YOUTRACK_AGENT_TOKEN")
        if token: return token
    else:
        token = os.environ.get("YOUTRACK_TOKEN")
        if token: return token

    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    
    if is_agent:
        env_path = os.path.join(project_root, 'configs', '.env.youtrack.agent')
    else:
        env_path = os.path.join(project_root, 'configs', '.env.youtrack')

    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            for line in f:
                if line.strip() and not line.startswith('#') and '=' in line:
                    k, v = line.strip().split('=', 1)
                    if (is_agent and k.strip() == "YOUTRACK_AGENT_TOKEN") or (not is_agent and k.strip() == "YOUTRACK_TOKEN"):
                        return v.strip().strip('"').strip("'")
                    # Fallback if both files just use YOUTRACK_TOKEN internally
                    if k.strip() == "YOUTRACK_TOKEN":
                        return v.strip().strip('"').strip("'")
    return None


class YouTrackClient:
    def __init__(self, token=None, base_url="https://track.example.com/api", agent_mode=None):
        self.base_url = base_url.rstrip('/')
        self.token = token or get_auth_token(agent_mode=agent_mode)
        if not self.token:
            print(f"[!] Error: YouTrack Token not found (Agent Mode: {agent_mode}).")
            print("    Please set YOUTRACK_TOKEN environment variable or create configs/.env.youtrack file.")
            sys.exit(1)

    def make_request(self, path, method="GET", body=None, params=None):
        url = f"{self.base_url}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
        }

        data = None
        if body is not None:
            data = json.dumps(body).encode('utf-8')

        req = urllib.request.Request(url, headers=headers, data=data, method=method)

        try:
            with urllib.request.urlopen(req) as res:
                response_data = res.read().decode('utf-8')
                if response_data:
                    return json.loads(response_data)
                return {}
        except urllib.error.HTTPError as e:
            print(f"[!] HTTP Error: {e.code} - {e.reason}")
            try:
                error_details = json.loads(e.read().decode('utf-8'))
                print(f"    Details: {error_details.get('error_description', error_details)}")
            except Exception:
                pass
            sys.exit(1)
        except Exception as e:
            print(f"[!] Request failed: {e}")
            sys.exit(1)

    # --- Core CRUD Operations ---
    
    def get_issue(self, issue_id, fields="id,idReadable,summary,description"):
        return self.make_request(f"/issues/{issue_id}", params={"fields": fields})

    def get_issue_detailed(self, issue_id):
        fields = "id,idReadable,summary,description,customFields(name,value(name,login,text)),comments(id,text,author(login),created),attachments(id,name,url,mimeType),links(direction,linkType(name),issues(idReadable,summary))"
        return self.make_request(f"/issues/{issue_id}", params={"fields": fields})

    def create_issue(self, project_id_or_code, summary, description="", extra_fields=None):
        project_id = project_id_or_code
        if not ("-" in project_id_or_code or len(project_id_or_code) == 24):
            projects = self.make_request("/admin/projects", params={"fields": "id,shortName"})
            for p in projects:
                if p.get("shortName", "").upper() == project_id_or_code.upper():
                    project_id = p.get("id")
                    break

        body = {
            "project": {"id": project_id},
            "summary": summary,
            "description": description
        }
        if extra_fields:
            body.update(extra_fields)
        
        return self.make_request("/issues", method="POST", body=body, params={"fields": "id,idReadable"})

    def update_issue(self, issue_id, summary=None, description=None):
        body = {}
        if summary is not None:
            body["summary"] = summary
        if description is not None:
            body["description"] = description
            
        if not body:
            return None
            
        return self.make_request(f"/issues/{issue_id}", method="POST", body=body, params={"fields": "id,idReadable"})

    def delete_issue(self, issue_id):
        return self.make_request(f"/issues/{issue_id}", method="DELETE")

    # --- Helper Methods ---

    def search_issues(self, query, fields="id,idReadable,summary,description,customFields(name,value(name,login))"):
        return self.make_request("/issues", params={"query": query, "fields": fields})

    def execute_command(self, issue_ids, command_query, comment=None, silent=False):
        if isinstance(issue_ids, str):
            issue_ids = [p.strip() for p in issue_ids.split(",") if p.strip()]

        issues_payload = []
        for issue_id in issue_ids:
            # Resolve to internal database ID if it is a readable ID
            if "-" in issue_id and not issue_id.startswith("2-"):
                issue_data = self.make_request(f"/issues/{issue_id}", params={"fields": "id"})
                if issue_data:
                    issues_payload.append({"id": issue_data.get("id")})
            else:
                issues_payload.append({"id": issue_id})

        if not issues_payload:
            return None

        body = {
            "query": command_query,
            "issues": issues_payload,
            "silent": silent
        }
        if comment:
            body["comment"] = comment

        return self.make_request("/commands", method="POST", body=body)

    def add_comment(self, issue_id, text, author_login=None):
        """Adds a comment to an issue. Authenticates as the client token's owner."""
        body = {"text": text}
        return self.make_request(f"/issues/{issue_id}/comments", method="POST", body=body)
        
    def update_comment(self, issue_id, comment_id, text):
        """Updates the text of an existing comment."""
        body = {"text": text}
        return self.make_request(f"/issues/{issue_id}/comments/{comment_id}", method="POST", body=body, params={"fields": "id"})

    def get_issue_comments(self, issue_id):
        path = f"/issues/{issue_id}/comments"
        params = {"fields": "id,text,author(login),created"}
        res = self.make_request(path, params=params)
        return res if isinstance(res, list) else []
        
    def add_reaction(self, issue_id, comment_id, reaction_name="eyes"):
        """Adds an emoji reaction to a specific comment. Authenticates as the client token's owner."""
        body = {"reaction": reaction_name}
        return self.make_request(f"/issues/{issue_id}/comments/{comment_id}/reactions", method="POST", body=body)

    def link_issues(self, source_id, target_id, link_type_id):
        body = {"id": target_id}
        # e.g., link_type_id = "163-3t" for inward Subtask
        return self.make_request(f"/issues/{source_id}/links/{link_type_id}/issues", method="POST", body=body)
        
    def add_tag(self, issue_id, tag_name):
        return self.execute_command([issue_id], f"add tag {tag_name}", silent=True)

    def remove_tag(self, issue_id, tag_name):
        return self.execute_command([issue_id], f"remove tag {tag_name}", silent=True)

    def download_attachment(self, url, save_path):
        headers = {
            "Authorization": f"Bearer {self.token}",
            "User-Agent": "Mozilla/5.0"
        }
        
        full_url = url
        if url.startswith("/"):
            full_url = self.base_url.rstrip('/api') + url

        req = urllib.request.Request(full_url, headers=headers)
        try:
            with urllib.request.urlopen(req) as response, open(save_path, 'wb') as out_file:
                out_file.write(response.read())
            return True
        except Exception as e:
            print(f"[!] Failed to download attachment: {e}")
            return False

    def upload_attachment(self, issue_id, file_path):
        if not os.path.exists(file_path):
            print(f"[!] File not found: {file_path}")
            return None

        filename = os.path.basename(file_path)
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"

        with open(file_path, "rb") as f:
            file_content = f.read()

        boundary = uuid.uuid4().hex
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
        }

        data = []
        data.append(f"--{boundary}".encode('utf-8'))
        data.append(f'Content-Disposition: form-data; name="document"; filename="{filename}"'.encode('utf-8'))
        data.append(f'Content-Type: {mime_type}'.encode('utf-8'))
        data.append(b"")
        data.append(file_content)
        data.append(f"--{boundary}--".encode('utf-8'))
        data.append(b"")

        body = b"\r\n".join(data)
        url = f"{self.base_url}/issues/{issue_id}/attachments"

        req = urllib.request.Request(url, headers=headers, data=body, method="POST")
        try:
            with urllib.request.urlopen(req) as res:
                response_data = res.read().decode('utf-8')
                if response_data:
                    return json.loads(response_data)
                return {}
        except urllib.error.HTTPError as e:
            print(f"[!] Failed to upload attachment: {e.code} {e.reason}")
            try:
                print(e.read().decode('utf-8'))
            except:
                pass
            return None
        except Exception as e:
            print(f"[!] Failed to upload attachment: {e}")
            return None

def format_issue_as_markdown(issue):
    md = []
    issue_id = issue.get('idReadable', issue.get('id', 'Unknown'))
    summary = issue.get('summary', 'No Summary')
    md.append(f"# [{issue_id}] {summary}")
    md.append(f"**URL:** https://track.example.com/issue/{issue_id}\n")

    # Custom Fields Table
    fields = issue.get("customFields", [])
    if fields:
        md.append("## Properties")
        md.append("| Field | Value |")
        md.append("|---|---|")
        for f in fields:
            name = f.get("name", "Unknown")
            val_obj = f.get("value")
            
            # Extract printable value based on schema type
            if not val_obj:
                val_str = "None"
            elif isinstance(val_obj, list):
                val_str = ", ".join([str(v.get('name', v.get('login', v.get('text', '')))) for v in val_obj])
            elif isinstance(val_obj, dict):
                val_str = str(val_obj.get('name', val_obj.get('login', val_obj.get('text', ''))))
            else:
                val_str = str(val_obj)
            
            # Make it markdown safe
            val_str = val_str.replace('\n', ' ')
            if not val_str.strip(): val_str = "None"
            md.append(f"| {name} | {val_str} |")
        md.append("")

    # Description
    desc = issue.get("description", "")
    md.append("## Description")
    if desc:
        md.append(desc.strip())
    else:
        md.append("_No description provided._")
    md.append("")

    # Links
    links = issue.get("links", [])
    active_links = []
    for l in links:
        linked_issues = l.get("issues", [])
        if linked_issues:
            link_name = l.get("linkType", {}).get("name", "Unknown")
            direction = l.get("direction", "")
            for li in linked_issues:
                active_links.append(f"- **{link_name} ({direction})**: [{li.get('idReadable')}] {li.get('summary')}")
    
    if active_links:
        md.append("## Linked Issues")
        md.extend(active_links)
        md.append("")

    # Attachments
    attachments = issue.get("attachments", [])
    if attachments:
        md.append("## Attachments")
        for att in attachments:
            name = att.get("name", "file")
            url = att.get("url", "")
            md.append(f"- [{name}](https://track.example.com{url})")
        md.append("")

    # Comments
    comments = issue.get("comments", [])
    if comments:
        md.append("## Comments")
        for c in comments:
            author = c.get('author', {}).get('login', 'Unknown')
            created = datetime.datetime.fromtimestamp(c.get('created', 0)/1000.0).strftime('%Y-%m-%d %H:%M:%S') if c.get('created') else 'Unknown'
            text = c.get("text", "")
            md.append(f"**{author}** at {created}:")
            md.append(f"> {text.replace(chr(10), chr(10)+'> ')}")
            md.append("")

    md.append("---\n")
    return "\n".join(md)

# --- CLI Interface ---

def print_usage():
    print("YouTrack Programmatic CLI Utility")
    print("Usage:")
    print("  python3 youtrack_client.py list-projects")
    print("  python3 youtrack_client.py search \"<query>\"")
    print("  python3 youtrack_client.py list-issues <project-id-or-code>")
    print("  python3 youtrack_client.py get <issue-id>")
    print("  python3 youtrack_client.py dump-issue <issue-id>")
    print("  python3 youtrack_client.py dump-project <project-id-or-code>")
    print("  python3 youtrack_client.py create-issue <project-code> \"<summary>\" [\"<description>\"]")
    print("  python3 youtrack_client.py update-issue <issue-id> [--summary=\"<str>\"] [--description=\"<str>\"]")
    print("  python3 youtrack_client.py delete-issue <issue-id>")
    print("  python3 youtrack_client.py command <issue-ids> \"<command-string>\" [\"<comment-string>\"]")
    print("  python3 youtrack_client.py command-query \"<search-query>\" \"<command-string>\" [\"<comment-string>\"]")
    print("  python3 youtrack_client.py add-comment <issue-id> \"<text>\"")
    print("  python3 youtrack_client.py comments <issue-id>")
    print("  python3 youtrack_client.py add-tag <issue-id> \"<tag-name>\"")
    print("  python3 youtrack_client.py remove-tag <issue-id> \"<tag-name>\"")
    print("  python3 youtrack_client.py link-issues <source-id> <target-id> <link-type-id>")
    print("  python3 youtrack_client.py download <url> <local-path>")
    print("  python3 youtrack_client.py upload <issue-id> <local-path>")
    print("  python3 youtrack_client.py get-fields <issue-id>")
    print("\nExamples:")
    print("  python3 youtrack_client.py dump-issue INFRA-1")
    print("  python3 youtrack_client.py update-issue INFRA-54 --summary=\"New Title\"")
    print("  python3 youtrack_client.py command INFRA-54,INFRA-55 \"State Fixed Priority Major\"")

def main():
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    # Parse global --author flag without disrupting sys.argv positional indices
    agent_mode = False
    args_to_keep = []
    i = 0
    while i < len(sys.argv):
        if sys.argv[i] == "--author":
            if i + 1 < len(sys.argv):
                author = sys.argv[i+1].lower()
                if author == "agy" or author == "antigravity":
                    agent_mode = True
                elif author == "student_user":
                    agent_mode = False
                i += 2
                continue
        args_to_keep.append(sys.argv[i])
        i += 1
    sys.argv = args_to_keep

    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    cmd = sys.argv[1].lower()
    client = YouTrackClient(agent_mode=agent_mode)


    if cmd == "list-projects":
        print("[*] Fetching projects from YouTrack...")
        projects = client.make_request("/admin/projects", params={"fields": "id,name,shortName"})
        if not projects:
            print("No projects found.")
            sys.exit(0)
        print("\nAvailable Projects:")
        print("-" * 50)
        for p in projects:
            print(f"Name: {p.get('name')}")
            print(f"ID:   {p.get('id')}")
            print(f"Code: {p.get('shortName')}")
            print("-" * 50)

    elif cmd == "search":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py search \"<query>\"")
            sys.exit(1)
        issues = client.search_issues(sys.argv[2])
        if not issues:
            print("No matching issues found.")
            sys.exit(0)
        print(f"\nSearch Results ({len(issues)}):")
        print("-" * 60)
        for issue in issues:
            desc = issue.get("description", "") or "No description."
            if len(desc) > 120: desc = desc[:117] + "..."
            print(f"[{issue.get('idReadable')}] {issue.get('summary')}")
            print(f"  Desc: {desc}")
            print("-" * 60)

    elif cmd == "list-issues":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py list-issues <project-id-or-code>")
            sys.exit(1)
        query = f"project: {sys.argv[2]} #unresolved"
        issues = client.search_issues(query)
        if not issues:
            print("No unresolved issues found.")
            sys.exit(0)
        print(f"\nUnresolved Issues ({len(issues)}):")
        for issue in issues:
            print(f"[{issue.get('idReadable')}] {issue.get('summary')}")

    elif cmd == "get":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py get <issue-id>")
            sys.exit(1)
        issue = client.get_issue(sys.argv[2])
        if not issue:
            print("[!] Issue not found.")
            sys.exit(1)
        print(f"\n[{issue.get('idReadable')}] {issue.get('summary')}")
        print("-" * 60)
        print(issue.get("description", "No description."))

    elif cmd == "dump-issue":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py dump-issue <issue-id>")
            sys.exit(1)
        issue = client.get_issue_detailed(sys.argv[2])
        if not issue:
            print("[!] Issue not found.")
            sys.exit(1)
        print(format_issue_as_markdown(issue))

    elif cmd == "dump-project":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py dump-project <project-id-or-code>")
            sys.exit(1)
        query = f"project: {sys.argv[2]} #unresolved"
        # Fetch the IDs first, then dump them individually to ensure we get all the deep details
        issues = client.search_issues(query, fields="id,idReadable")
        if not issues:
            print("No unresolved issues found.")
            sys.exit(0)
        
        print(f"[*] Dumping {len(issues)} unresolved issues for project {sys.argv[2]}...\n")
        for issue_stub in issues:
            full_issue = client.get_issue_detailed(issue_stub.get("idReadable"))
            if full_issue:
                print(format_issue_as_markdown(full_issue))

    elif cmd == "create-issue":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py create-issue <project-code> \"<summary>\" [\"<description>\"]")
            sys.exit(1)
        desc = sys.argv[4] if len(sys.argv) > 4 else ""
        issue = client.create_issue(sys.argv[2], sys.argv[3], desc)
        print(f"[+] Issue created successfully: {issue.get('idReadable')} (ID: {issue.get('id')})")

    elif cmd == "update-issue":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py update-issue <issue-id> [--summary=\"<str>\"] [--description=\"<str>\"]")
            sys.exit(1)
        issue_id = sys.argv[2]
        summary = None
        description = None
        for arg in sys.argv[3:]:
            if arg.startswith("--summary="):
                summary = arg.split("=", 1)[1]
            elif arg.startswith("--description="):
                description = arg.split("=", 1)[1]
        
        if summary is None and description is None:
            print("[!] Provide --summary or --description to update.")
            sys.exit(1)
            
        client.update_issue(issue_id, summary=summary, description=description)
        print(f"[+] Issue {issue_id} updated successfully.")

    elif cmd == "delete-issue":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py delete-issue <issue-id>")
            sys.exit(1)
        client.delete_issue(sys.argv[2])
        print(f"[+] Issue {sys.argv[2]} deleted successfully.")

    elif cmd == "command":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py command <issue-ids> \"<command-string>\" [\"<comment-string>\"]")
            sys.exit(1)
        comment = sys.argv[4] if len(sys.argv) > 4 else None
        client.execute_command(sys.argv[2], sys.argv[3], comment)
        print(f"[+] Command executed successfully.")

    elif cmd == "command-query":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py command-query \"<search-query>\" \"<command-string>\" [\"<comment-string>\"]")
            sys.exit(1)
        search_query = sys.argv[2]
        command_str = sys.argv[3]
        comment = sys.argv[4] if len(sys.argv) > 4 else None
        
        issues = client.search_issues(search_query, fields="id")
        if not issues:
            print("[!] No issues found matching query.")
            sys.exit(0)
            
        issue_ids = [i.get("id") for i in issues]
        print(f"[*] Applying command '{command_str}' to {len(issue_ids)} issue(s)...")
        client.execute_command(issue_ids, command_str, comment)
        print(f"[+] Batch command executed successfully.")

    elif cmd == "react":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py react <issue-id> <comment-id> [\"reaction-name\"]")
            sys.exit(1)
        issue_id = sys.argv[2]
        comment_id = sys.argv[3]
        reaction = sys.argv[4] if len(sys.argv) > 4 else "eyes"
        
        try:
            client.add_reaction(issue_id, comment_id, reaction)
            print(f"[+] Successfully added '{reaction}' reaction to comment {comment_id} on {issue_id}")
        except Exception as e:
            print(f"[!] Failed to add reaction: {e}")
            sys.exit(1)

    elif cmd == "upload-attachment":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py upload-attachment <issue-id> <filepath>")
            sys.exit(1)
        client.upload_attachment(sys.argv[2], sys.argv[3])
        print(f"[+] Attachment {sys.argv[3]} uploaded to {sys.argv[2]}")

    elif cmd == "add-comment":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py add-comment <issue-id> \"<text>\"")
            sys.exit(1)
        client.add_comment(sys.argv[2], sys.argv[3])
        print(f"[+] Comment added to {sys.argv[2]}")

    elif cmd == "comments":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py comments <issue-id>")
            sys.exit(1)
        comments = client.get_issue_comments(sys.argv[2])
        if not comments:
            print(f"[*] No comments found.")
        else:
            print(f"[*] Comments for {sys.argv[2]}:")
            for c in comments:
                author = c.get('author', {}).get('login', 'Unknown')
                created = datetime.datetime.fromtimestamp(c.get('created', 0)/1000.0).strftime('%Y-%m-%d %H:%M:%S') if c.get('created') else 'Unknown'
                print(f"[{created}] {author}: {c.get('text', '')}")

    elif cmd == "add-tag":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py add-tag <issue-id> \"<tag-name>\"")
            sys.exit(1)
        client.add_tag(sys.argv[2], sys.argv[3])
        print(f"[+] Tag '{sys.argv[3]}' added to {sys.argv[2]}")

    elif cmd == "remove-tag":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py remove-tag <issue-id> \"<tag-name>\"")
            sys.exit(1)
        client.remove_tag(sys.argv[2], sys.argv[3])
        print(f"[+] Tag '{sys.argv[3]}' removed from {sys.argv[2]}")
        
    elif cmd == "link-issues":
        if len(sys.argv) < 5:
            print("Usage: python3 youtrack_client.py link-issues <source-id> <target-id> <link-type-id>")
            sys.exit(1)
        client.link_issues(sys.argv[2], sys.argv[3], sys.argv[4])
        print(f"[+] Link created between {sys.argv[2]} and {sys.argv[3]} (type {sys.argv[4]})")
        
    elif cmd == "download":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py download <url> <save-path>")
            sys.exit(1)
        success = client.download_attachment(sys.argv[2], sys.argv[3])
        if success:
            print(f"[+] Download complete: {sys.argv[3]}")
        else:
            sys.exit(1)

    elif cmd == "get-fields":
        if len(sys.argv) < 3:
            print("Usage: python3 youtrack_client.py get-fields <issue-id>")
            sys.exit(1)
        issue = client.get_issue_detailed(sys.argv[2])
        if issue:
            fields_dict = {}
            for cf in issue.get('customFields', []):
                name = cf.get('name')
                val = cf.get('value')
                if val is None:
                    fields_dict[name] = None
                elif isinstance(val, dict):
                    fields_dict[name] = val.get('name') or val.get('login') or val.get('text') or str(val)
                elif isinstance(val, list):
                    if len(val) > 0 and isinstance(val[0], dict):
                        fields_dict[name] = ", ".join([v.get('name', str(v)) for v in val])
                    else:
                        fields_dict[name] = ", ".join(map(str, val))
                else:
                    fields_dict[name] = str(val)
            print(json.dumps(fields_dict, indent=2))
        else:
            print(f"[!] No details found for {sys.argv[2]}")
            sys.exit(1)
            
    elif cmd == "upload":
        if len(sys.argv) < 4:
            print("Usage: python3 youtrack_client.py upload <issue-id> <local-path>")
            sys.exit(1)
        res = client.upload_attachment(sys.argv[2], sys.argv[3])
        if res:
            print(f"[+] Upload complete: {sys.argv[3]}")
        else:
            sys.exit(1)

    else:
        print(f"Unknown command: {cmd}\n")
        print_usage()
        sys.exit(1)

if __name__ == "__main__":
    main()
