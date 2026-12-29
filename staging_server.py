"""Private, fictional-data staging entry point for HSS alpha111.
RC1 FIX21 HSS review. Railway terminates HTTPS; no TCP proxy.
"""
import base64
import hmac
import os
import re
import threading
from http.server import ThreadingHTTPServer
import server as hss

def validate_config(env):
    if env.get("HSS_STAGING") != "1" or env.get("HSS_INSECURE_TEST"):
        raise ValueError("Explicit HSS_STAGING=1 required; insecure mode forbidden")
    values = []
    for key, minimum in (("HSS_STAGE_PASSWORD",24), ("HSS_ADMIN_PASSWORD",24), ("HSS_GESTOR_SYNC_TOKEN",32)):
        value = env.get(key,"")
        if not re.fullmatch(r"[A-Za-z0-9_-]{"+str(minimum)+r",128}",value):
            raise ValueError("Invalid or missing " + key)
        values.append(value)
    if len(set(values)) != 3:
        raise ValueError("Three different credentials required")
    if env.get("RAILWAY_VOLUME_MOUNT_PATH") != "/data" or env.get("HSS_DB") != "/data/hss-staging.sqlite3":
        raise ValueError("Dedicated staging volume /data and HSS_DB required")
    port = int(env.get("PORT","8080"))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid PORT")
    return port

class StagingHandler(hss.Handler):
    def send_header(self, keyword, value):
        # Do not let an intermediary cache an authenticated static response.
        if keyword.lower() == "cache-control":
            value = "no-store"
        super().send_header(keyword, value)

    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Robots-Tag","noindex, nofollow, noarchive")
        self.send_header("X-HSS-Stage","rc1-fix29-fictional")
        super().end_headers()

    def log_message(self, fmt, *args):
        # Do not log request URLs, headers, cookies, or body.
        pass

    def stage_ok(self):
        auth = self.headers.get("Authorization","")
        expected = "Basic " + base64.b64encode(("hss:"+os.environ["HSS_STAGE_PASSWORD"]).encode()).decode()
        if hmac.compare_digest(auth.encode(),expected.encode()):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate",'Basic realm="HSS private staging", charset="UTF-8"')
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length","0")
        self.end_headers()
        return False

    def do_GET(self):
        if self.path == "/health":
            try:
                with hss.db() as c:
                    c.execute("SELECT 1").fetchone()
            except Exception:
                return self.reply(503,{"status":"unavailable"})
            return self.reply(200,{"status":"ok"})
        # The core checks the dedicated read-only bearer credential itself.
        if self.path == "/api/gestor/v2/snapshot":
            return super().do_GET()
        if self.stage_ok():
            return super().do_GET()

    def do_POST(self):
        if self.stage_ok():
            return super().do_POST()

def main():
    port = validate_config(os.environ)
    if not hss.SECURE:
        raise ValueError("Secure cookies required")
    with hss.db():
        pass
    stop = threading.Event()
    threading.Thread(target=hss.backup_worker,args=(stop,),daemon=True).start()
    try:
        with ThreadingHTTPServer(("0.0.0.0",port),StagingHandler) as http:
            print("Private fictional RC1 FIX21 staging ready",flush=True)
            http.serve_forever()
    finally:
        stop.set()

if __name__ == "__main__":
    main()
