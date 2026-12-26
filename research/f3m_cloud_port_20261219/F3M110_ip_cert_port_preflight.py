import http.server,time,json,sys,shutil,re,pathlib,urllib.request
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/.well-known/acme-challenge/f3m-ip-preflight-20261226":
            self.send_response(200);self.end_headers();self.wfile.write(b"F3M-IP-PORT80-PROBE")
        else:self.send_response(404);self.end_headers()
    def log_message(self,*args):pass
out={"python":sys.version.split()[0],"diskFreeMiB":shutil.disk_usage("/opt").free//1048576}
try:out["pypiReachable"]=urllib.request.urlopen("https://pypi.org/pypi/certbot/5.4.0/json",timeout=5).status==200
except Exception:out["pypiReachable"]=False
try:
    with http.server.HTTPServer(("0.0.0.0",80),Handler) as server:
        server.timeout=.25
        print("F3M110_IP_CERT_PREFLIGHT "+json.dumps({**out,"boundPort80":True}),flush=True)
        end=time.monotonic()+30
        while time.monotonic()<end:server.handle_request()
except OSError as e:
    print("F3M110_IP_CERT_PREFLIGHT "+json.dumps({**out,"boundPort80":False,"exception":type(e).__name__}),flush=True)
