"""agraph serve [--port N]     shows the pages of this project in a browser on this machine, and takes what is saved on the page of a draft.
It listens on 127.0.0.1 only. A save is accepted only from a page that this command has served itself. Ends with Ctrl-C."""
import functools, http.server, json, os, re
from . import edits, latex, util, web
LIMIT = 4_000_000          # bytes of one save


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(s, p, *a, **k): s.p = p; super().__init__(*a, directory=p.folder('pages'), **k)
    def log_message(s, *a): pass
    def own(s): return s.headers.get('Host', '') in (f'127.0.0.1:{s.server.server_port}', f'localhost:{s.server.server_port}')          # another name for this address: a foreign page
    def paper(s):
        m = re.fullmatch(r'/(draft-[a-z0-9-]+)/edits', s.path.partition('?')[0]); return next((x for x in latex.papers(s.p) if m and web.draft(x.x) == m[1]), None)
    def answer(s, code, x):
        b = json.dumps(x).encode(); s.send_response(code); s.send_header('Content-Type', 'application/json'); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def end_headers(s): s.send_header('Cache-Control', 'no-store'); s.send_header('X-Content-Type-Options', 'nosniff'); super().end_headers()

    def do_GET(s):
        if not s.own(): return s.send_error(403)
        x = s.paper(); return s.answer(200, dict(edits=edits.pending(x), states=edits.states(x))) if x else super().do_GET()
    def do_HEAD(s): return super().do_HEAD() if s.own() else s.send_error(403)

    def do_POST(s):
        if not s.own() or s.headers.get('Origin', '') not in (f'http://{s.headers["Host"]}',) or s.headers.get('Content-Type', '') != 'application/json': return s.send_error(403)
        x = s.paper(); n = int(s.headers.get('Content-Length') or 0)
        if not x: return s.send_error(404)
        if not 0 < n <= LIMIT: return s.answer(413, dict(error='the file is too long to be saved here'))
        try: d = json.loads(s.rfile.read(n)); i = d['id']
        except (ValueError, KeyError, TypeError): return s.answer(400, dict(error='not understood'))
        with util.lock(s.p.q('draft.lock')): ok = edits.drop(x, i, d['drop']) if 'drop' in d else edits.take_in(x, i, d.get('data')) > 0
        return s.answer(200 if ok else 409, dict(ok=ok) if ok else dict(error='this is in the paper already' if 'drop' in d else 'not understood'))


def server(p, port): return http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Handler, p))


def main(p, port):
    try: h = server(p, port)
    except OSError as e: return 1, f'port {port}: {e.strerror}; another one: agraph serve --port N'
    print(f'http://127.0.0.1:{h.server_port}/agents/index.html\n' + '\n'.join(f'http://127.0.0.1:{h.server_port}/{web.draft(x.x)}/index.html' for x in latex.papers(p)), flush=True)
    try: h.serve_forever()
    except KeyboardInterrupt: return 0, ''
