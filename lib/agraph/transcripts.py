"""What the conversations of the agents say about their state. Claude Code writes every conversation to <claude.home>/projects/<session folder>/<session>.jsonl
and every agent it starts to <session>/subagents/agent-<id>.jsonl. Only new lines are read; what was found is kept in queue/facts.json (it can be made again).
Read are: times, kind of the last entry, size of the context, who writes to whom, order given at the start. Never results."""
import glob, json, os, re
from . import util
from .config import AGENT
TOKENS = ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'output_tokens')
TASK = re.compile(r'with ID: (\w+)|\\?"backgroundTaskId\\?":\\?"(\w+)|\\?"taskId\\?":\\?"(\w+)')
VERSION = 1


def empty(): return dict(v=VERSION, at=0, born=None, order='', last='', limit=None, resets=None, handed=False, context=0, size=None, summaries=0, sent=[], to=[], tasks=[], kept={})


def entry(a, d, raw, sub, restart):
    """One line of a conversation -> changes in the facts a"""
    if d.get('timestamp') and not a['born']: a['born'] = util.seconds(d['timestamp'])
    kind = d.get('type')
    if kind == 'system' and d.get('subtype') == 'compact_boundary':
        a['summaries'] += 1; a['context'] = 0; a['size'] = (d.get('compactMetadata') or {}).get('preTokens') or a['size']
    if kind in ('user', 'assistant') and ('with ID: ' in raw or 'askId' in raw):
        for m in TASK.finditer(raw):
            t = next(x for x in m.groups() if x)
            if t not in a['tasks']: a['tasks'] = (a['tasks'] + [t])[-400:]
    if kind not in ('user', 'assistant') or (d.get('isSidechain') and not sub): return
    c = (d.get('message') or {}).get('content')
    blocks = [x for x in c if isinstance(x, dict)] if isinstance(c, list) else []
    text = c if isinstance(c, str) else ' '.join(x.get('text', '') for x in blocks if x.get('type') == 'text')
    if kind == 'user':
        a['last'] = 'interrupted' if '[Request interrupted by user' in text else 'open'
        if not a['order'] and sub: a['order'] = re.sub(r'\s+', ' ', re.sub(r'<system-reminder.*?</system-reminder[^>]*>', '', text, flags=re.S)).strip()[:1500]
        return
    if d.get('isApiErrorMessage'):
        a['last'] = 'limit' if d.get('apiError') == 'usage_limit_reached' or d.get('error') == 'rate_limit' else 'error'
        if a['last'] == 'limit': a['limit'] = util.seconds(d['timestamp']); a['resets'] = ((d.get('apiErrorParams') or {}).get('rate_limit_info') or {}).get('resetsAt')
        return
    m = d.get('message') or {}; a['last'] = 'end' if m.get('stop_reason') == 'end_turn' else 'open'
    n = sum((m.get('usage') or {}).get(k) or 0 for k in TOKENS); a['context'] = n or a['context']
    for x in blocks:
        if x.get('type') != 'tool_use': continue
        i = x.get('input') or {}; a['handed'] = x.get('name') == 'SubagentHandback'
        if x['name'] == 'SendMessage' and i.get('message'):
            a['sent'] = (a['sent'] + [dict(to=str(i.get('to', '')), time=util.seconds(d['timestamp']), text=str(i['message'])[:4000])])[-8:]
            if str(i.get('to')) not in a['to']: a['to'].append(str(i.get('to')))
        w = [i.get('file_path', '')] if x['name'] in ('Write', 'Edit') else re.findall(rf'(?:>>?|open\(|\bf ?=)\s*[\'"]?([^\s\'"]*{re.escape(restart)}/[\w-]+\.md)', i.get('command', '')) if x['name'] == 'Bash' else []
        for f in w:
            g = re.search(rf'(?:^|/)({re.escape(restart)}/[\w-]+\.md)$', f)
            if g: a['kept'][g[1]] = a['kept'].get(g[1], 0) + 1


def advance(a, f, sub, restart):
    size = os.path.getsize(f)
    if a.get('v') != VERSION or size < a['at']: a = empty()
    if size > a['at']:
        with open(f, 'rb') as h: h.seek(a['at']); block = h.read()
        end = block.rfind(b'\n') + 1; a['at'] += end
        for l in block[:end].splitlines():
            try: d = json.loads(l)
            except ValueError: continue
            if isinstance(d, dict):
                try: entry(a, d, l.decode(errors='replace'), sub, restart)
                except (KeyError, TypeError, ValueError, AttributeError): pass          # an unknown form of line says nothing, but does not stop the check
    return a


class Session:
    """files: agent id -> file; meta: agent id -> parent, description; facts: agent id or 'main' -> what the conversation says"""
    def __init__(self, p):
        self.files, self.meta, self.facts = {}, {}, {}; ids = p.main_ids(); T = p.transcripts(); store = util.load(p.q('facts.json'), {})
        folders = [os.path.join(T, i) for i in ids] if ids else sorted(glob.glob(os.path.join(glob.escape(T), '*')))
        for d in folders:
            for f in glob.glob(os.path.join(glob.escape(d), 'subagents', 'agent-*.jsonl')):
                i = os.path.basename(f)[6:-6]; self.files[i] = f; self.meta[i] = util.load(f[:-6] + '.meta.json', {})
        own = [os.path.join(T, i + '.jsonl') for i in ids[-1:]] if ids else sorted(glob.glob(os.path.join(glob.escape(T), '*.jsonl')), key=os.path.getmtime)[-1:]
        self.main = next((f for f in own if os.path.exists(f)), None)
        for i, f in list(self.files.items()) + ([('main:' + os.path.basename(self.main)[:-6], self.main)] if self.main else []):
            try: self.facts[i.split(':')[0]] = store[i] = advance(store.get(i, empty()), f, i[:5] != 'main:', p['folders.restart'])
            except OSError: pass
        util.save(p.q('facts.json'), store)

    def parent(self, i): return self.meta.get(i, {}).get('parentAgentId') or 'main'
    def told(self, i): return self.meta.get(i, {}).get('description', 'agent')
    def silent(self, i):
        f = self.main if i == 'main' else self.files.get(i); return util.age(f) if f else None
