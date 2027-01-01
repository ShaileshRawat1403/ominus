"""Optional owner-local Console entry point. No browser writes or file selectors."""
import argparse,base64,hashlib,hmac,http.server,pathlib,secrets,urllib.parse
from render import assemble,render,ROOT,HERE

def content_policy():
    def source(name):
        return "'sha256-"+base64.b64encode(hashlib.sha256((HERE/"static"/name).read_bytes()).digest()).decode()+"'"
    return "default-src 'none'; script-src "+source("app.js")+"; style-src "+source("style.css")+"; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session",action="append",default=[]);p.add_argument("--review",nargs=2,action="append",default=[]);p.add_argument("--peer",nargs=2,action="append",default=[])
    p.add_argument("--binary",default=str(ROOT/"bin/ominus"));p.add_argument("--port",type=int,default=8792)
    a=p.parse_args();token=secrets.token_urlsafe(32)
    # Validate explicit owner scope before binding. Each load rechecks retained
    # source (not live external effects). Browser cannot supply paths or mutate.
    assemble(a.session,a.review,a.peer,a.binary)
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def response(self,code,body,mime):
            self.send_response(code);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer");self.send_header("Content-Security-Policy",content_policy())
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            host=self.headers.get("Host","");url=urllib.parse.urlsplit(self.path)
            params=urllib.parse.parse_qs(url.query,keep_blank_values=True)
            supplied=params.get("access",[])
            if host not in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}") or url.path!="/" or set(params)!={"access"} or len(supplied)!=1 or not hmac.compare_digest(supplied[0].encode(),token.encode()):
                self.response(403,b"Owner-local access required.","text/plain; charset=utf-8");return
            try:
                data=assemble(a.session,a.review,a.peer,a.binary);data["served"]=True
                html=render(data).encode("utf-8")
            except (ValueError,RuntimeError,KeyError,TypeError,OSError):
                self.response(409,b"Selected evidence changed or could not be verified; reconfigure owner scope.","text/plain; charset=utf-8");return
            self.response(200,html,"text/html; charset=utf-8")
        def do_POST(self):self.response(405,b"Read-only console.","text/plain; charset=utf-8")
    server=http.server.ThreadingHTTPServer(("127.0.0.1",a.port),Handler)
    print(f"OMINUS owner-local console http://127.0.0.1:{server.server_port}/?access={token}",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=="__main__":main()
