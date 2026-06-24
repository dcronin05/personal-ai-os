#!/usr/bin/env python3
import os
import sys
import json
import subprocess
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# Ensure google-genai is available
try:
    from google import genai
    from google.genai import types
except ImportError:
    print("[-] Error: google-genai package not found. Run: pip install google-genai")
    sys.exit(1)

# Import local YouTrack Client
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
try:
    from youtrack_client import YouTrackClient
except ImportError:
    print("[-] Error: Could not import youtrack_client.py.")
    sys.exit(1)

HOST = '0.0.0.0'
PORT = int(os.environ.get('PORT', 8080))
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')

if not GEMINI_API_KEY:
    print("[-] FATAL: GEMINI_API_KEY environment variable is missing.")
    sys.exit(1)

client = genai.Client(api_key=GEMINI_API_KEY)

# ─── Autonomous Capabilities ──────────────────────────────────────────────────

def execute_bash(command: str) -> str:
    """Executes a bash command and returns the standard output and standard error.
    Use this to run arbitrary shell commands, install software, or interact with the system."""
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=120)
        output = f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        return output
    except Exception as e:
        return f"Execution Error: {e}"

def read_file(filepath: str) -> str:
    """Reads the contents of a file."""
    try:
        with open(filepath, 'r') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"

def write_file(filepath: str, content: str) -> str:
    """Writes content to a file, overwriting it if it exists. Useful for modifying scripts."""
    try:
        with open(filepath, 'w') as f:
            f.write(content)
        return f"Successfully wrote to {filepath}"
    except Exception as e:
        return f"Error writing file: {e}"

current_context = threading.local()

def post_youtrack_update(text: str) -> str:
    """Proactively posts an intermediate update or status message to the YouTrack issue so the user knows what you are doing. Use this before starting long operations."""
    try:
        issue_id = getattr(current_context, 'issue_id', None)
        if not issue_id:
            return "Error: No active issue ID"
        yt_client = YouTrackClient(agent_mode=True)
        formatted = f"### 🤖 Antigravity Agent (Status Update)\n\n_{text}_"
        yt_client.make_request(f'/issues/{issue_id}/comments', method='POST', body={'text': formatted})
        return "Successfully posted update."
    except Exception as e:
        return f"Failed to post update: {e}"

# ─── Webhook Listener ───────────────────────────────────────────────────────

class YouTrackWebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/webhook/youtrack':
            self.send_response(404)
            self.end_headers()
            return
            
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        
        try:
            data = json.loads(body.decode('utf-8'))
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Invalid JSON")
            return
            
        issue_id = data.get('issueId')
        comment_text = data.get('commentText', '')
        author = data.get('author', 'Unknown')
        
        if not issue_id or not comment_text:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Missing issueId or commentText")
            return
            
        # Prevent infinite loops from our own bot
        if "### 🤖" in comment_text:
            print(f"[*] Ignoring self-authored bot comment")
            self.send_response(200)
            self.end_headers()
            return
            
        print(f"[*] Received Mention from {author} on {issue_id}")
        
        self.send_response(202)
        self.end_headers()
        self.wfile.write(b"Processing started")
        
        threading.Thread(target=self.process_mention, args=(issue_id, author, comment_text)).start()
        
    def process_mention(self, issue_id, author, prompt):
        print(f"[*] Starting ReAct agent loop for {issue_id}...")
        
        current_context.issue_id = issue_id
        
        # Post immediate acknowledgment
        try:
            yt_client = YouTrackClient(agent_mode=True)
            ack_text = "### 🤖 Antigravity Agent\n*Agent spun up and processing request in sandbox...*"
            yt_client.make_request(f'/issues/{issue_id}/comments', method='POST', body={'text': ack_text})
        except Exception as e:
            print(f"[-] Failed to post acknowledgment: {e}")
        
        system_instruction = (
            "You are the Antigravity Agent, a self-modifying, highly autonomous AI living in an Ubuntu sandbox container. "
            "You have root bash access. You can install tools, rewrite your own code, and execute arbitrary commands to fulfill the user's request. "
            "You are responding to a YouTrack issue mention. Take as many steps as necessary to fulfill the request. "
            "If you need to install python packages or apt packages, do so. If you need to rewrite your own file (`youtrack_agy_server.py`), you may do so. "
            "Use the `post_youtrack_update` tool to keep the user informed if you are about to do something that might take a long time. "
            "When you are finished, output your final response intended for the user."
        )
        
        agent_prompt = f"User '{author}' mentioned you on issue {issue_id}. Their request:\n\n{prompt}\n\nPlease accomplish this task and provide a final response."
        
        try:
            chat = client.chats.create(
                model="gemini-2.0-flash",
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    tools=[execute_bash, read_file, write_file, post_youtrack_update],
                )
            )
            
            print("[*] Sending prompt to Gemini...")
            response = chat.send_message(agent_prompt)
            
            loop_count = 0
            # 15 loop limit to prevent runaway API spend
            while response.function_calls and loop_count < 15:
                loop_count += 1
                function_responses = []
                for tool_call in response.function_calls:
                    name = tool_call.name
                    args = tool_call.args
                    print(f"[*] AI called tool: {name}({args})")
                    
                    try:
                        if name == 'execute_bash':
                            res = execute_bash(**args)
                        elif name == 'read_file':
                            res = read_file(**args)
                        elif name == 'write_file':
                            res = write_file(**args)
                        elif name == 'post_youtrack_update':
                            res = post_youtrack_update(**args)
                        else:
                            res = f"Error: Tool {name} not found."
                    except Exception as e:
                        res = f"Tool execution failed: {str(e)}"
                        
                    function_responses.append(types.Part.from_function_response(
                        name=name,
                        response={"result": res}
                    ))
                
                print(f"[*] Returning {len(function_responses)} tool results to Gemini...")
                response = chat.send_message(function_responses)
            
            ai_text = response.text or "Agent finished without output."
            
            if loop_count >= 15:
                ai_text = f"**Agent Error**: Reached maximum loop limit (15). Agent terminated early to prevent runaway API usage.\n\nPartial Output:\n{ai_text}"
            
            
        except Exception as e:
            print(f"[-] Agent loop crashed: {e}")
            ai_text = f"**Agent Error**: The ReAct loop crashed.\n```\n{e}\n```"
            
        print(f"[*] Agent loop finished. Posting back to YouTrack {issue_id}...")
        formatted_response = f"### 🤖 Antigravity Agent\n\n{ai_text}"
        
        try:
            yt_client = YouTrackClient(agent_mode=True)
            body = {'text': formatted_response}
            yt_client.make_request(f'/issues/{issue_id}/comments', method='POST', body=body)
            print(f"[+] Successfully posted response to {issue_id}")
        except Exception as e:
            print(f"[-] Failed to post response to YouTrack: {e}")

if __name__ == '__main__':
    server = HTTPServer((HOST, PORT), YouTrackWebhookHandler)
    print(f"[*] Autonomous ReAct Webhook Server running on http://{HOST}:{PORT}/webhook/youtrack")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Server shutting down.")
        server.server_close()
