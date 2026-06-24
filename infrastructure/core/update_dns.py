#!/usr/bin/env python3
import urllib.request, json, os

# ─── Load Environment Variables ────────────────────────────────────────────────
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
if os.path.exists(env_path):
    with open(env_path, 'r') as f:
        for line in f:
            if line.strip() and not line.startswith('#') and '=' in line:
                k, v = line.strip().split('=', 1)
                os.environ[k] = v

# ─── Configuration ────────────────────────────────────────────────────────────
CF_TOKEN = os.environ.get("CF_API_TOKEN", "REDACTED_CLOUDFLARE_TOKEN")
ZONE = "REDACTED_ZONE_ID"

TS_IP_DEBIAN_SERVER = os.environ.get("TS_IP_DEBIAN_SERVER", "100.125.115.8")
TS_IP_TOWER = os.environ.get("TS_IP_TOWER", "100.79.77.74")
TS_IP_STASH = os.environ.get("TS_IP_STASH", "100.74.169.21")
TS_IP_MACMINI = os.environ.get("TS_IP_MACMINI", "100.117.198.24")
TS_IP_MACBOOK = os.environ.get("TS_IP_MACBOOK", "100.76.154.2")

# We dynamically fetch your residential IP in case your ISP changes it
try:
    PUBLIC_IP = urllib.request.urlopen("https://api.ipify.org").read().decode('utf-8').strip()
except Exception:
    PUBLIC_IP = "1.2.3.4" # Fallback

# The Source of Truth for the Split-Horizon DNS
CONFIGS = {
    # Private Domains: Hidden from internet, points directly to Tailscale
    TS_IP_DEBIAN_SERVER: {  # debian-server Tailscale IP
        "proxied": False, 
        "domains": [
            "dns.example.com", "portainer.example.com", "server.example.com", 
            "status.example.com", "nd.example.com", "portal.example.com", 
            "ollama.example.com", "tower-files.example.com", "server-files.example.com", 
            "macmini-files.example.com", "macbook-files.example.com"
        ]
    },

    TS_IP_TOWER: {   # tower Windows Desktop Tailscale IP
        "proxied": False,
        "domains": ["tower.example.com"]
    },
    TS_IP_STASH: {  # tailscale-stash sidecar Tailscale IP
        "proxied": False,
        "domains": ["stash.example.com"]
    },
    TS_IP_MACMINI: {  # Mac Mini Tailscale IP
        "proxied": False,
        "domains": ["macmini.example.com"]
    },
    TS_IP_MACBOOK: {  # MacBook Pro Tailscale IP
        "proxied": False,
        "domains": ["macbook.example.com"]
    },
    # Public Domains: Exposed to internet, hidden behind Cloudflare Proxy
    PUBLIC_IP: {
        "proxied": True, 
        "domains": ["photos.example.com", "cloud.example.com", "repl.example.com", "stats.example.com", "hub.example.com", "track.example.com", "stream.example.com", "mud.example.com"]
    }
}

headers = {"Authorization": f"Bearer {CF_TOKEN}", "Content-Type": "application/json"}

print(f"[*] Starting Split-Horizon DNS Update...")
print(f"[*] Detected Public IP: {PUBLIC_IP}\n")

for ip, conf in CONFIGS.items():
    proxied = conf["proxied"]
    for domain in conf["domains"]:
        # Check if record exists
        url = f"https://api.cloudflare.com/client/v4/zones/{ZONE}/dns_records?name={domain}"
        req = urllib.request.Request(url, headers=headers)
        try:
            data = json.loads(urllib.request.urlopen(req).read())
        except Exception as e:
            print(f"[!] Failed to fetch {domain}: {e}")
            continue

        payload = json.dumps({
            "type": "A", 
            "name": domain, 
            "content": ip, 
            "ttl": 1, 
            "proxied": proxied
        }).encode('utf-8')
        
        if data["success"] and len(data["result"]) > 0:
            # Update existing record
            rid = data["result"][0]["id"]
            update_req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/zones/{ZONE}/dns_records/{rid}", data=payload, headers=headers, method="PUT")
            try:
                urllib.request.urlopen(update_req)
                print(f"[+] Updated {domain} -> {ip} (Proxied: {proxied})")
            except Exception as e:
                print(f"[!] Failed to update {domain}: {e}")
        else:
            # Create new record
            create_req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/zones/{ZONE}/dns_records", data=payload, headers=headers, method="POST")
            try:
                urllib.request.urlopen(create_req)
                print(f"[+] Created {domain} -> {ip} (Proxied: {proxied})")
            except Exception as e:
                print(f"[!] Failed to create {domain}: {e}")

print("\n[*] DNS Update Complete!")
