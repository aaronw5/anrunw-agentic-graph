"""Takes personal data out of everything that goes on a web page: home and other local folders, user name, e-mail, the words of [private] in agraph.toml, prefix and random ending of cluster names.
clean(p, x)  text, list or dict          bad(p, text)  what is left; a page is written only if that is nothing"""
import getpass, os, re
from . import util
from .secrets import SECRET
MAIL = re.compile(r'[\w.+-]+@[\w-]+\.\w[\w.-]*')
PATH = re.compile(r'(?:(?:/Users|/home|/private|/var/folders|/tmp)(?:/[^\s"\'`<>|,;:()\[\]{}\\]*)?|~/[^\s"\'`<>|,;:()\[\]{}\\]*)')
POD = re.compile(r'(?<![\w-])([a-z][a-z0-9-]*?)-[a-f0-9]{8,10}-[a-z0-9]{5}(?![\w-])')
_words = {}


def words(p):
    if p.root not in _words:
        f = p['private.words_file']; W = {getpass.getuser(), os.path.basename(os.path.expanduser('~'))} | set(p['private.words']) | ({l.strip() for l in util.read(p.at(os.path.expanduser(f))).splitlines()} if f else set())
        _words[p.root] = re.compile('|'.join(re.escape(w) for w in sorted(W, key=len, reverse=True) if len(w) > 2 and not w.startswith('#')) or r'(?!)', re.I)
    return _words[p.root]


def clean(p, x):
    if isinstance(x, dict): return {clean(p, k): clean(p, v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(p, v) for v in x]
    if not isinstance(x, str): return x
    def short(m):          # inside the project the path from its folder on; everything else is only named
        i = m[0].find(p.root); r = m[0][i + len(p.root):].strip('/') if i >= 0 else None
        return 'a local folder' if r is None else r if r not in ('', '.') else 'the project folder'
    x = PATH.sub(short, MAIL.sub('(address)', x)); k = p['jobs.kubernetes']
    for v, y in ((k['prefix'], ''), (k['namespace'], 'namespace'), (k['log_folder'], 'volume')):
        if len(v) > 2: x = re.sub(rf'(?<![\w-]){re.escape(v)}' + ('' if y == '' else r'(?![\w-])'), y, x)
    return words(p).sub('owner', POD.sub(r'\1', x))


def bad(p, t):
    out = {m[0] for r in (words(p), re.compile(r'/Users/\w+|/home/\w+|/private/\w+'), MAIL) for m in r.finditer(t)}; b = t.encode(errors='replace')
    return ['possible ' + n for n, r in SECRET if r.search(b)] + sorted(out)
