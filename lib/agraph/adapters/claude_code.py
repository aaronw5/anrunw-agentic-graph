"""Claude Code. It writes every conversation to <home>/projects/<folder in which it was started>/<session>.jsonl and every agent it starts to <session>/subagents/agent-<id>.jsonl.
Only new lines are read; what was found is kept in queue/facts_claude_code.json (it can be made again). Read are times, the kind of the last entry, the size of the context, who writes to whom,
the order given at the start, and the last messages of the user to the main session (for snapshot.py); never results. Settings: [programs.claude_code] home, size.
An agent that has ended its turn is started again by the end of a command it started in the background, or by a message (SendMessage) of the session that started it. A script cannot reach it."""
import glob, json, os, re, shutil
from . import Base, fact
from .jsonhooks import JsonHooks
from .. import util
from ..secrets import hidden
TOKENS = ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'output_tokens')
TASK = re.compile(r'with ID: (\w+)|\\?"backgroundTaskId\\?":\\?"(\w+)|\\?"taskId\\?":\\?"(\w+)')
VERSION = 3


def letters(c): return len(c) if isinstance(c, str) else sum(len(x.get('text') or '') + letters(x.get('content') or '') for x in c or [] if isinstance(x, dict))


def empty(): return dict(v=VERSION, at=0, born=None, order='', last='', limit=None, resets=None, final=False, context=0, size=None, summaries=0, sent=[], to=[], tasks=[], kept={}, words=[])


def user(a, d, text):
    """A message the user has written. Newer versions of Claude Code say where a message comes from; in older ones, what the program adds itself begins with < or [."""
    who = (d.get('origin') or {}).get('kind'); text = re.sub(r'<system-reminder.*?</system-reminder[^>]*>', '', text, flags=re.S).strip()
    if text and (who == 'human' or not who and not d.get('isMeta') and text[0] not in '<['): a['words'] = (a['words'] + [dict(time=util.seconds(d['timestamp']), text=hidden(text[:1200]))])[-30:]


def entry(a, d, raw, sub, folder):
    """One line of a conversation -> changes in a"""
    if d.get('timestamp') and not a['born']: a['born'] = util.seconds(d['timestamp'])
    kind = d.get('type')
    if kind == 'system' and d.get('subtype') == 'compact_boundary':
        a['summaries'] += 1; a['context'] = 0; a['size'] = (d.get('compactMetadata') or {}).get('preTokens') or a['size']
    if kind in ('user', 'assistant') and ('with ID: ' in raw or 'askId' in raw):
        for m in TASK.finditer(raw):
            t = next(x for x in m.groups() if x)
            if t not in a['tasks']: a['tasks'] = (a['tasks'] + [t])[-400:]
    q = d.get('attachment') if isinstance(d.get('attachment'), dict) else {}          # written while the main session was at work
    if not sub and q.get('type') == 'queued_command' and isinstance(q.get('prompt'), str) and (q.get('origin') or {}).get('kind') == 'human': user(a, dict(q, timestamp=d['timestamp']), q['prompt'])
    if kind not in ('user', 'assistant') or (d.get('isSidechain') and not sub): return
    c = (d.get('message') or {}).get('content')
    blocks = [x for x in c if isinstance(x, dict)] if isinstance(c, list) else []
    text = c if isinstance(c, str) else ' '.join(x.get('text', '') for x in blocks if x.get('type') == 'text')
    if kind == 'user':
        a['last'] = 'interrupted' if '[Request interrupted by user' in text else 'open'
        if not sub and not any(x.get('type') == 'tool_result' for x in blocks): user(a, d, text)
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
        i = x.get('input') or {}; a['final'] = x.get('name') == 'SubagentHandback'
        if x['name'] == 'SendMessage' and i.get('message'):
            a['sent'] = (a['sent'] + [dict(to=str(i.get('to', '')), time=util.seconds(d['timestamp']), text=str(i['message'])[:4000])])[-8:]
            if str(i.get('to')) not in a['to']: a['to'].append(str(i.get('to')))
        w = [i.get('file_path', '')] if x['name'] in ('Write', 'Edit') else re.findall(rf'(?:>>?|open\(|\bf ?=)\s*[\'"]?([^\s\'"]*{re.escape(folder)}/[\w-]+\.md)', i.get('command', '')) if x['name'] == 'Bash' else []
        for f in w:
            g = re.search(rf'(?:^|/)({re.escape(folder)}/[\w-]+\.md)$', f)
            if g: a['kept'][g[1]] = a['kept'].get(g[1], 0) + 1


def advance(a, f, sub, folder):
    size = os.path.getsize(f)
    if a.get('v') != VERSION or size < a['at']: a = empty()
    if size > a['at']:
        with open(f, 'rb') as h: h.seek(a['at']); block = h.read()
        end = block.rfind(b'\n') + 1; a['at'] += end
        for l in block[:end].splitlines():
            try: d = json.loads(l)
            except ValueError: continue
            if isinstance(d, dict):
                try: entry(a, d, l.decode(errors='replace'), sub, folder)
                except (KeyError, TypeError, ValueError, AttributeError): pass          # an unknown form of line says nothing, but does not stop the check
    return a


class Hooks(JsonHooks):
    EVENTS = (('SessionStart', None, 'session'), ('SessionStart', None, 'snapshot'), ('PreCompact', None, 'compact'), ('PostToolUse', None, 'tool'), ('PostToolUse', 'Write|Edit', 'written'), ('UserPromptSubmit', None, 'prompt'), ('PreToolUse', 'Agent', 'spawn'), ('PreToolUse', 'Bash', 'command'),
              ('SubagentStart', None, 'started'), ('SubagentStop', None, 'stopped'), ('StopFailure', 'rate_limit', 'limit'))
    def file(self): return os.path.join(self.p.session_folder(), '.claude', 'settings.json')


class Adapter(Base):
    name = 'claude_code'; title = 'Claude Code'
    ids = r'a(?:[A-Za-z0-9_-]*-)?[0-9a-f]{16}'
    env = ('CLAUDE_CODE_SESSION_ID', 'CLAUDECODE')
    knows = ('context', 'parents', 'limit', 'messages', 'background commands')
    skills = '.claude/skills'
    words = dict(
        start='Agent tool (general-purpose) with the prompt that `agraph prompt "<name>"` prints; the id stands in its result.',
        message='SendMessage to the id in the table; `agraph tell "<name>" "<text>"` for something that can wait until its next tool call or the end of its wait',
        stop='TaskStop with its id.',
        background='Start it with the Bash tool and run_in_background, then end your turn: its end starts you again.',
        compact='After a compaction the main session gets its notes file again by a hook; without the hook, read it yourself.')

    def __init__(self, p): super().__init__(p); self.hooks = Hooks(p, self); self.seen = None; self.deepest = self.c['deepest']

    def folder(self):
        """Folder in which Claude Code keeps the conversations started in the session folder."""
        return os.path.join(self.p.at(os.path.expanduser(self.c['home'])), 'projects', re.sub(r'[^A-Za-z0-9]', '-', self.p.session_folder()))

    def session(self, i): return os.path.join(self.folder(), i + '.jsonl')

    def look(self):
        if self.seen is not None: return self.seen
        p = self.p; ids = p.main_ids(self.name); T = self.folder(); s = p.q('facts_claude_code.json'); store = util.load(s, {}); size = self.c['size']; out = {}; files = {}
        for d in ([os.path.join(T, i) for i in ids] if ids else []):
            for f in glob.glob(os.path.join(glob.escape(d), 'subagents', 'agent-*.jsonl')): files[os.path.basename(f)[6:-6]] = f
        if ids and os.path.exists(self.session(ids[-1])): files['main'] = self.session(ids[-1])
        for i, f in files.items():
            k = i if i != 'main' else 'main:' + ids[-1]
            try: a = store[k] = advance(store.get(k, empty()), f, i != 'main', p['folders.agents']); seen = os.path.getmtime(f)
            except OSError: continue
            m = util.load(f[:-6] + '.meta.json', {}) if i != 'main' else {}
            out[i] = fact(name=m.get('description') or 'agent', parent=m.get('parentAgentId') or 'main', level=m.get('spawnDepth'), seen=seen, full=round(100 * a['context'] / size), **{x: a[x] for x in ('born', 'order', 'last', 'limit', 'resets', 'final', 'summaries', 'sent', 'to', 'tasks', 'kept')}, words=a['words'] if i == 'main' else None)
        util.save(s, store); self.seen = out; return out

    def agents(self): return {i: f for i, f in self.look().items() if i != 'main'}
    def main(self): return self.look().get('main')

    def background(self, names):
        """Found from the list of processes, not from what an agent says."""
        out = []
        for l in util.sh(['ps', '-axww', '-o', 'pid,etime,command'])[1].splitlines():
            a = l.split(None, 2)
            if len(a) < 3 or not re.search(r'shell-snapshots/snapshot-\w+', a[2]): continue
            t = re.search(r'/tasks/(\w+)\.output', os.readlink(f'/proc/{a[0]}/fd/1') if os.path.exists(f'/proc/{a[0]}/fd/1') else util.sh(['lsof', '-a', '-p', a[0], '-d', '1', '-Fn'])[1])
            if not t: continue
            text = a[2] + ''.join(util.read(f) for f in re.findall(r'(/\S+\.sh)\b', a[2]) if 'snapshot' not in f)
            out.append(dict(id=t[1], age=util.elapsed(a[1]), jobs=[n for n in names if re.search(rf'(?<![\w-]){re.escape(n)}(?![\w-])', text)]))
        return out

    def here(self): return os.environ.get('CLAUDE_CODE_SESSION_ID'), None

    def filled(self, i):
        """Counted from the conversation since it was last shortened; sizes and names of files only, never text."""
        ids = self.p.main_ids(self.name); f = self.session(ids[-1]) if i == 'main' and ids else next(iter(glob.glob(os.path.join(glob.escape(self.folder()), '*', 'subagents', f'agent-{glob.escape(i)}.jsonl'))), '')
        new = lambda: dict(tokens=0, kinds={}, files={}); r = new(); call = {}
        def add(k, n): r['kinds'][k] = r['kinds'].get(k, 0) + n
        for l in util.read(f).splitlines():
            try: d = json.loads(l)
            except ValueError: continue
            if d.get('subtype') == 'compact_boundary': r = new()
            c = (d.get('message') or {}).get('content'); c = [dict(type='text', text=c)] if isinstance(c, str) else [x for x in c or [] if isinstance(x, dict)]
            if d.get('type') == 'assistant':
                n = sum((d['message'].get('usage') or {}).get(k) or 0 for k in TOKENS); r['tokens'] = max(r['tokens'], n)
                for x in c:
                    if x.get('type') == 'tool_use': call[x.get('id')] = x; add('commands and files it wrote', len(json.dumps(x.get('input') or {})))
                    else: add('its own text', len(x.get('text') or x.get('thinking') or ''))
            elif d.get('type') == 'user':
                for x in c:
                    n = letters(x.get('content') if x.get('type') == 'tool_result' else x.get('text')); t = call.get(x.get('tool_use_id'), {}); i = t.get('input') or {}; cmd = i.get('command') or ''
                    if x.get('type') != 'tool_result': add('orders and messages', n); continue
                    F = [i.get('file_path') or ''] if t.get('name') == 'Read' else re.findall(r'[\w./~-]*\w\.(?:md|py|sh|json|txt|tex|jsonl|toml|html|log)\b', cmd) if re.search(r'\b(cat|head|tail|sed -n|less)\b', cmd) else []
                    add('files it read' if F else 'output of commands' if t.get('name') == 'Bash' else 'output of other tools', n)
                    for g in {os.path.basename(g) for g in F}: q = r['files'].setdefault(g, [0, 0]); q[0] += n // len(F); q[1] += 1
        return r if r['tokens'] else None

    def check(self):
        bad, note = [], []; T = self.folder(); ids = self.p.main_ids(self.name)
        if not os.path.isdir(T): bad.append(f'no conversations of Claude Code for the folder {self.p.session_folder()}: start Claude Code there, or set programs.folder')
        elif ids and not os.path.exists(self.session(ids[-1])): bad.append(f'the main session {ids[-1]} has no conversation in the folder {self.p.session_folder()}')
        for c in ('ps', 'lsof'):
            if not shutil.which(c): bad.append(f'command {c} is missing')
        size = [a['size'] for a in util.load(self.p.q('facts_claude_code.json'), {}).values() if a.get('size')]
        if size and abs(size[-1] / self.c['size'] - 1) > .1: note.append(f"Claude Code has summarized at {size[-1]} tokens; programs.claude_code.size is {self.c['size']}")
        return bad, note
