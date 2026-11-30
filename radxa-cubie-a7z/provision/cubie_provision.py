#!/usr/bin/env python3
"""Power on and configure the network: the saved data is not connected Wi-Fi Just turn on the hotspot, open the page on your phone and fill in your home network..

None saved Wi-Fi Turn on the hotspot immediately. Wait until there is a saved network 45 seconds, keep quiet when connected.
Block yourself first after submitting the page 90 seconds, then turn off the hotspot to connect; if failed, turn the hotspot back on.
"""

import html
import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

HOTSPOT_CON = "Cubie-Hotspot"
HOTSPOT_ADDRESS = "10.42.0.1"
GRACE_SEC = 45
HOLD_SEC = 90
CONNECT_WAIT_SEC = 25
RUN_DIR = Path("/run/cubie-provision")
HOLD_PATH = RUN_DIR / "hold"
ERROR_PATH = Path("/var/lib/cubie-provision/last-error.txt")
# Studio owns 8000 on every interface, including while the provisioning AP runs.
PORTS = (80,)

_connect_lock = threading.Lock()
_servers = []


def decide(now, boot_at, saved, lan_ip, hold_until):
    """Back hold, client, hotspot, wait one."""
    if lan_ip:
        return "client"
    if hold_until is not None and now < hold_until:
        return "hold"
    if not saved:
        return "hotspot"
    if now - boot_at >= GRACE_SEC:
        return "hotspot"
    return "wait"


def validate(ssid, password):
    if not isinstance(ssid, str) or not ssid.strip():
        return "To be filled in Wi-Fi name"
    ssid = ssid.strip()
    if len(ssid) > 32 or any(ch in ssid for ch in "\r\n\x00"):
        return "Wi-Fi Wrong name"
    if password and (len(password) < 8 or len(password) > 63 or any(ch in password for ch in "\r\n\x00")):
        return "Leave the password blank or fill it in 8 Arrive 63 Bit"
    return ""


def suffix():
    try:
        token = Path("/etc/machine-id").read_text().strip()
    except OSError:
        token = ""
    token = "".join(ch for ch in token if ch in "0123456789abcdef")
    return (token[-4:] if len(token) >= 4 else "a7z0")


def hotspot_ssid():
    return "qiqilong_" + suffix()


CAPTIVE_API = b'{"captive":true,"user-portal-url":"http://10.42.0.1/"}'
CAPTIVE_CONF = """# The distribution network hotspot points all domain names to the local machine, and a page will pop up after the mobile phone is connected..
address=/#/10.42.0.1
dhcp-option=114,http://10.42.0.1/captive-api
"""
CAPTIVE_PATH = Path("/etc/NetworkManager/dnsmasq-shared.d/cubie-captive.conf")


def run(args, timeout):
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "", "Timeout"
    except OSError as exc:
        return 127, "", str(exc)
    return done.returncode, done.stdout, done.stderr


def wifi_device():
    code, out, _err = run(["nmcli", "-t", "-f", "DEVICE,TYPE", "device", "status"], 10)
    if code != 0:
        return "wlan0"
    for line in out.splitlines():
        device, _, kind = line.partition(":")
        if kind == "wifi" and device and device != "--":
            return device
    return "wlan0"


def saved_wifi():
    code, out, _err = run(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"], 10)
    if code != 0:
        return False
    for line in out.splitlines():
        name, _, kind = line.partition(":")
        if kind == "802-11-wireless" and name and name != HOTSPOT_CON:
            return True
    return False


def active_profile(device):
    code, profile, _err = run(
        ["nmcli", "--escape", "no", "--get-values", "GENERAL.CONNECTION", "device", "show", device], 10)
    return profile.strip() if code == 0 else ""


def ipv4_addresses(device):
    code, out, _err = run(["ip", "-4", "-o", "addr", "show", "dev", device], 5)
    if code != 0:
        return
    for line in out.splitlines():
        parts = line.split()
        if "inet" in parts:
            yield parts[parts.index("inet") + 1].split("/", 1)[0]


def lan_ip(device):
    if active_profile(device) in ("", "--", HOTSPOT_CON):
        return ""
    return next((address for address in ipv4_addresses(device)
                 if not address.startswith("169.254.")), "")


def hold_until():
    try:
        return float(HOLD_PATH.read_text().strip())
    except (OSError, ValueError):
        return None


def write_hold(until):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    tmp = HOLD_PATH.with_suffix(".tmp")
    tmp.write_text(str(until))
    os.chmod(tmp, 0o644)
    tmp.replace(HOLD_PATH)


def clear_hold():
    try:
        HOLD_PATH.unlink()
    except OSError:
        pass


def read_error():
    try:
        return ERROR_PATH.read_text(errors="replace").strip()
    except OSError:
        return ""


def write_error(text):
    ERROR_PATH.parent.mkdir(parents=True, exist_ok=True)
    ERROR_PATH.write_text(text.strip())


def clear_error():
    try:
        ERROR_PATH.unlink()
    except OSError:
        pass


def change_hotspot(args, timeout):
    code, _out, err = run(["nmcli", "connection", *args], timeout)
    if code != 0:
        print("hotspot %s failed: %s" % (args[0], err.strip()), flush=True)
        return False
    return True


def ensure_hotspot(device, ssid):
    code, out, _err = run(["nmcli", "-t", "-f", "NAME", "connection", "show"], 10)
    exists = code == 0 and HOTSPOT_CON in {line.strip() for line in out.splitlines()}
    if not exists and not change_hotspot([
        "add", "type", "wifi", "ifname", device, "con-name", HOTSPOT_CON,
        "autoconnect", "no", "ssid", ssid,
    ], 15):
        return False
    if not change_hotspot([
        "modify", HOTSPOT_CON,
        "802-11-wireless.ssid", ssid,
        "802-11-wireless.mode", "ap",
        "802-11-wireless.band", "bg",
        "connection.autoconnect", "no",
        "ipv4.method", "shared",
        "ipv4.addresses", HOTSPOT_ADDRESS + "/24",
    ], 15):
        return False
    run(["nmcli", "connection", "modify", HOTSPOT_CON, "remove", "wifi-sec"], 15)
    if active_profile(device) == HOTSPOT_CON:
        if HOTSPOT_ADDRESS in ipv4_addresses(device):
            return True
        # Editing a connection profile does not change an address already in use.
        if not change_hotspot(["down", HOTSPOT_CON], 15):
            return False
    if not change_hotspot(["up", HOTSPOT_CON, "ifname", device], 30):
        return False
    if HOTSPOT_ADDRESS not in ipv4_addresses(device):
        return False
    print("hotspot %s on %s" % (ssid, device), flush=True)
    return True


def scan(ssid_self):
    code, out, _err = run(
        ["nmcli", "-t", "-f", "SSID,SIGNAL", "device", "wifi", "list", "--rescan", "no"], 15)
    if code != 0:
        return []
    found = []
    seen = set()
    for line in out.splitlines():
        name, sep, signal = line.rpartition(":")
        if not sep:
            continue
        name = name.replace("\\:", ":").strip()
        if not name or name == ssid_self or name in seen:
            continue
        seen.add(name)
        found.append({"ssid": name, "signal": signal})
    return found


def connect_worker(device, ssid, password):
    try:
        time.sleep(1.5)
        run(["nmcli", "connection", "down", HOTSPOT_CON], 15)
        cmd = ["nmcli", "--", "device", "wifi", "connect", ssid, "ifname", device]
        if password:
            cmd[6:6] = ["password", password]
        code, _out, err = run(cmd, 40)
        deadline = time.time() + CONNECT_WAIT_SEC
        ip = ""
        while time.time() < deadline:
            ip = lan_ip(device)
            if ip:
                break
            time.sleep(1)
        if code == 0 and ip:
            clear_error()
            print("joined %s at %s" % (ssid, ip), flush=True)
            return
        reason = " ".join(err.split())[:180] or "Did not get address"
        write_error("Not connected‘%s’: %s" % (ssid, reason))
        print("join failed", ssid, flush=True)
        run(["nmcli", "connection", "up", HOTSPOT_CON], 30)
    finally:
        clear_hold()


def reply_for(path):
    if path == "/scan.json":
        return 200, "application/json; charset=utf-8", None
    if path in ("/captive-api", "/.well-known/captive-portal"):
        return 200, "application/captive+json", CAPTIVE_API
    return 200, "text/html; charset=utf-8", None


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        status, content_type, body = self._body()
        self._send(status, content_type, body, include_body=False)

    def do_GET(self):
        status, content_type, body = self._body()
        self._send(status, content_type, body)

    def _body(self):
        path = self.path.split("?", 1)[0]
        status, content_type, body = reply_for(path)
        if path == "/scan.json":
            body = json.dumps(scan(hotspot_ssid()), ensure_ascii=False).encode()
        elif body is None:
            body = page().encode()
        return status, content_type, body

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/connect":
            self._send(404, "text/plain; charset=utf-8", "There is no such page".encode())
            return
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > 4096:
            self._send(413, "text/plain; charset=utf-8", "Content is too long".encode())
            return
        raw = self.rfile.read(length).decode("utf-8", "replace")
        form = parse_qs(raw, keep_blank_values=True)
        ssid = (form.get("ssid") or [""])[0].strip()
        password = (form.get("password") or [""])[0]
        problem = validate(ssid, password)
        if problem:
            self._send(400, "text/html; charset=utf-8", page(problem).encode())
            return
        if not _connect_lock.acquire(blocking=False):
            self._send(200, "text/html; charset=utf-8", result_page("Connecting, wait until this time is completed and try again..").encode())
            return
        write_hold(time.time() + HOLD_SEC)
        threading.Thread(
            target=_finish_connect, args=(wifi_device(), ssid, password), daemon=True).start()
        self._send(200, "text/html; charset=utf-8", result_page(
            "The board needs to turn off the hotspot, go and connect‘" + ssid + "’.The phone will disconnect, this is normal."
            "If the hotspot appears again after about a minute, reopen this page and the reason why it was not connected will be written in red..").encode())

    def log_message(self, fmt, *args):
        return

    def _send(self, status, content_type, body, include_body=True):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if include_body:
            self.wfile.write(body)


def _finish_connect(device, ssid, password):
    try:
        connect_worker(device, ssid, password)
    finally:
        _connect_lock.release()


def page(banner=""):
    error = banner or read_error()
    notice = "<p class='bad'>" + html.escape(error) + "</p>" if error else ""
    ssid = html.escape(hotspot_ssid())
    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Assign network to the board</title>
<style>
body { font: 18px/1.45 sans-serif; margin: 1.2rem; color: #172018; background: #f4f7f2; }
h1 { font-size: 1.6rem; margin: 0 0 .4rem; }
label { display: block; margin: .9rem 0 .3rem; }
input { width: 100%; box-sizing: border-box; font: inherit; padding: .7rem; }
button { font: inherit; padding: .8rem 1rem; margin-top: .8rem; }
.bad { color: #8d1d1d; }
ul { padding-left: 1.1rem; }
</style></head><body>
<h1>Assign network to the board</h1>
<p>The hot spot is {{SSID}}, No password required. When the mobile phone prompts that there is no network connection, choose to stay connected..</p>
{{NOTICE}}
<form method="post" action="/connect">
<label>Wi-Fi name<input name="ssid" maxlength="32" required autocomplete="off"></label>
<label>Password<input name="password" type="password" maxlength="63" autocomplete="off"></label>
<button type="submit">Connect</button>
</form>
<h2>Nearby networks</h2>
<ul id="nets"><li>Looking at nearby networks…</li></ul>
<script>
fetch("/scan.json").then(r => r.json()).then(rows => {
  const ul = document.getElementById("nets");
  ul.innerHTML = "";
  if (!rows.length) { ul.innerHTML = "<li>I didn’t scan it, so I just wrote my name on it..</li>"; return; }
  rows.forEach(row => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = row.ssid;
    b.onclick = () => { document.querySelector("[name=ssid]").value = row.ssid; };
    li.appendChild(b);
    ul.appendChild(li);
  });
}).catch(() => { document.getElementById("nets").innerHTML = "<li>I didn’t scan it, so I just wrote my name on it..</li>"; });
</script>
</body></html>""".replace("{{SSID}}", ssid).replace("{{NOTICE}}", notice)


def result_page(text):
    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connecting</title>
<style>body { font: 18px/1.45 sans-serif; margin: 1.2rem; }</style></head>
<body><p>""" + html.escape(text) + """</p></body></html>"""


def bind_servers():
    if _servers:
        return
    for port in PORTS:
        try:
            server = ThreadingHTTPServer((HOTSPOT_ADDRESS, port), Handler)
        except OSError as exc:
            print("listen %s failed: %s" % (port, exc), flush=True)
            continue
        threading.Thread(target=server.serve_forever, daemon=True).start()
        _servers.append(server)
        print("listen 10.42.0.1:%s" % port, flush=True)


def stop_servers():
    while _servers:
        server = _servers.pop()
        server.shutdown()
        server.server_close()


def set_hostname():
    name = "cubie-" + suffix()
    current = ""
    try:
        current = Path("/etc/hostname").read_text().strip()
    except OSError:
        pass
    if current != name:
        run(["hostnamectl", "set-hostname", name], 10)
    hosts = Path("/etc/hosts")
    try:
        text = hosts.read_text()
    except OSError:
        return
    lines = []
    changed = False
    for line in text.splitlines(True):
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "127.0.1.1" and parts[1] != name:
            line = "127.0.1.1 " + name + "\n"
            changed = True
        lines.append(line)
    if changed:
        hosts.write_text("".join(lines))


def ensure_captive_dns():
    CAPTIVE_PATH.parent.mkdir(parents=True, exist_ok=True)
    current = ""
    try:
        current = CAPTIVE_PATH.read_text()
    except OSError:
        pass
    if current != CAPTIVE_CONF:
        CAPTIVE_PATH.write_text(CAPTIVE_CONF)


def main():
    boot_at = time.time()
    set_hostname()
    ensure_captive_dns()
    print("cubie provision %s" % hotspot_ssid(), flush=True)
    while True:
        device = wifi_device()
        action = decide(time.time(), boot_at, saved_wifi(), lan_ip(device), hold_until())
        if action == "hotspot":
            if ensure_hotspot(device, hotspot_ssid()):
                bind_servers()
        elif action == "client":
            stop_servers()
        time.sleep(2)


if __name__ == "__main__":
    main()
