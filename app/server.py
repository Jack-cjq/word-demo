import json
import traceback
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

from settings import check

STATIC = Path(__file__).parent / "web"
TYPES = {".html":"text/html", ".css":"text/css", ".js":"text/javascript", ".svg":"image/svg+xml"}


class Handler(BaseHTTPRequestHandler):
    def send(self, payload, mime="application/json", status=200):
        data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime+("; charset=utf-8" if mime.startswith("text/") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith("/ten/"):
            from ten.api import handle
            return handle(self)
        if path in ("/index.html", "/ten.html", "/studio.html", "/atlas.html"):
            self.send_response(302)
            self.send_header("Location","/")
            self.end_headers()
            return
        if path not in ("/","/ten.js","/ten.css","/platform.css","/shelf.js","/agents.js","/basin.svg"):
            return self.send_error(404)
        file = STATIC / ("ten.html" if path == "/" else path.lstrip("/"))
        if file.resolve().parent != STATIC.resolve() or file.suffix not in TYPES or not file.is_file():
            return self.send_error(404)
        self.send(file.read_bytes(), TYPES[file.suffix])

    def do_POST(self):
        try:
            if self.headers.get("Origin") and urlsplit(self.headers["Origin"]).netloc != self.headers["Host"]:
                return self.send_error(403)
            size = int(self.headers.get("Content-Length", 0))
            if self.path.startswith("/ten/"):
                from ten.api import handle
                check(0<size<=65000000,"上传限 60 MB")
                return handle(self,self.rfile.read(size))
            if self.path == "/atlas/book-import":
                from studio.uploads import files
                from atlas.library8 import ingest
                check(0 < size <= 121000000, "单份参考文档限 120 MB")
                parts = list(files(self, self.rfile.read(size)))
                check(len(parts) == 1, '请一次导入一份参考文档')
                return self.send(ingest(*parts[0]))
            return self.send_error(404)
        except HTTPError as exc:
            return self.send(dict(error=f"本地模型服务返回 {exc.code}，请检查模型是否支持该请求"), status=502)
        except (TimeoutError, ConnectionError, OSError):
            return self.send(dict(error="本机模型未响应，请检查 Ollama 后重试"), status=503)
        except (ValueError, zipfile.BadZipFile, TypeError, KeyError, IndexError, AttributeError) as exc:
            return self.send(dict(error=str(exc)), status=400)
        except Exception:
            traceback.print_exc()
            return self.send(dict(error="处理失败，请查看容器日志"), status=500)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
