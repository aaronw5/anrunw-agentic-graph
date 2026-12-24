"""Codex CLI. Written from its documentation and its source (rust-v0.154.0: codex-rs/protocol, rollout, exec, hooks, thread-store) and from the form of its files.
The program says that the form of these files may change; what cannot be read any more becomes unknown.
  Conversations   <home>/sessions/YYYY/MM/DD/rollout-<local time>-<thread id>.jsonl, one JSON object per line {timestamp, type, payload}. The first line, session_meta, has id, cwd and parent_thread_id.
                  The file of an agent started by another one begins with a copy of its parent's history: lines before subagent_history_start_ordinal are left out.
  State           task_started, task_complete (with error.codex_error_info "usage_limit_exceeded" for a limit), turn_aborted.
  Context         token_count: info.last_token_usage.total_tokens; the conversation is shortened at 90 % of the whole window, and model_context_window in the file is 95 % of it.
  Notifying          a thread that no process has open: codex exec resume; an open one: codex queue (it starts a turn when the thread is idle). Agents started by an agent inside a thread
                  (its own subagents) take no message from outside: write to the thread that started them.
  Background      the end of a background command starts nobody again: use "agraph wait ... --then-notify".
  Hooks           <folder>/.codex/hooks.json; the user has to approve them once in the program with /hooks, until then they are skipped.
Settings: [programs.codex] home, command, options."""
import fcntl, glob, json, os, re, shutil, subprocess, time
from . import Base, environment, fact, me
from .jsonhooks import JsonHooks
from .. import util
UUID = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'; VERSION = 1


def empty(): return dict(v=VERSION, at=0, n=0, id=None, parent=None, skip=0, name='agent', born=None, order='', last='', limit=None, snapshot=None, tokens=None, window=None, summaries=0, kept={}, level=None)


def entry(a, d, n, folder):
    """Line number n of a file -> changes in a"""
    kind, x = d.get('type'), d.get('payload') or {}
    if kind == 'session_meta' and not a['id']:
        s = x.get('source'); s = (s.get('subagent') or {}) if isinstance(s, dict) else {}; s = (s.get('thread_spawn') or {}) if isinstance(s, dict) else {}
        a.update(id=x['id'], parent=x.get('parent_thread_id') or s.get('parent_thread_id'), level=s.get('depth'), skip=x.get('subagent_history_start_ordinal') or 0, name=x.get('agent_nickname') or 'agent', born=util.seconds(x.get('timestamp') or d['timestamp'])); return
    if d.get('ordinal', n) < a['skip']: return
    if kind == 'compacted': a['summaries'] += 1; return
    if kind == 'response_item' and x.get('type') != 'message':
        for f in re.findall(rf'(?:\*\*\* (?:Update|Add) File: |>>? ?)[^\s\\"]*?({re.escape(folder)}/[\w-]+\.md)', json.dumps(x)): a['kept'][f] = a['kept'].get(f, 0) + 1
    if kind != 'event_msg': return
    t = x.get('type')
    if t == 'user_message' and not a['order']: a['order'] = re.sub(r'\s+', ' ', x.get('message') or '')[:1500]
    elif t in ('task_started', 'turn_started'): a['last'] = 'open'; a['window'] = x.get('model_context_window') or a['window']
    elif t in ('task_complete', 'turn_complete'):
        e = x.get('error'); a['last'] = 'limit' if isinstance(e, dict) and e.get('codex_error_info') == 'usage_limit_exceeded' else 'end'
        if a['last'] == 'limit': a['limit'] = util.seconds(d['timestamp'])
    elif t == 'turn_aborted': a['last'] = 'interrupted'
    elif t == 'token_count':
        i = x.get('info') or {}; u = (i.get('last_token_usage') or {}).get('total_tokens'); a['tokens'] = a['tokens'] if u is None else u; a['window'] = i.get('model_context_window') or a['window']
        r = x.get('rate_limits') or {}; q = r.get('primary') or {}          # at the stop itself there is no time; the last figures before it have it
        if r.get('limit_id') in (None, 'codex') and q.get('resets_at'): a['snapshot'] = [util.seconds(d['timestamp']), q['resets_at']]


def advance(a, f, folder):
    size = os.path.getsize(f)
    if a.get('v') != VERSION or size < a['at']: a = empty()
    if size > a['at']:
        with open(f, 'rb') as h: h.seek(a['at']); block = h.read()
        end = block.rfind(b'\n') + 1; a['at'] += end
        for l in block[:end].splitlines():
            n = a['n']; a['n'] += 1
            try: entry(a, json.loads(l), n, folder)
            except (ValueError, KeyError, TypeError, AttributeError): pass          # an unknown form of line says nothing
    return a


class Hooks(JsonHooks):
    EVENTS = (('SessionStart', None, 'session'), ('SessionStart', None, 'snapshot'), ('PostToolUse', None, 'tool'), ('UserPromptSubmit', None, 'prompt'), ('PreToolUse', 'Bash', 'command'), ('PreToolUse', 'spawn_agent', 'spawn'), ('SubagentStart', None, 'started'), ('SubagentStop', None, 'stopped'))
    def file(self): return os.path.join(self.p.session_folder(), '.codex', 'hooks.json')
    def note(self): return 'Codex skips them until the user has approved them once: open Codex in this folder and use /hooks'


class Adapter(Base):
    name = 'codex'; title = 'Codex CLI'; ids = UUID; can_notify = can_start = True; knows = ('context', 'parents', 'limit'); env = ('CODEX_THREAD_ID',); reads = True
    skills = '.agents/skills'
    words = dict(
        start='`agraph launch "<name>"` starts it as a thread of its own (codex exec) and enters its id. A helper for a short piece of work can be started inside your thread; it ends with your turn.',
        message='`agraph tell "<name>" "<text>" --from "<your name>"`',
        stop='Codex has no command for it: `agraph tell` asks it to stop; a process that runs is ended by the user.',
        background='Add --then-notify to it and end your turn: the loop waits and notifies you with a message. A command you leave running in the background starts nobody again.',
        compact='With the hooks the main session gets its notes file again after a compaction; without them run `agraph reload` or read the file yourself.')

    def __init__(self, p): super().__init__(p); self.hooks = Hooks(p, self); self.seen = None

    @property
    def home(self): return os.path.expanduser(os.environ.get('CODEX_HOME') or self.p.at(os.path.expanduser(self.c['home'])))
    def files(self): return {m[1]: f for f in glob.glob(glob.escape(self.home) + '/sessions/*/*/*/rollout-*.jsonl') for m in [re.search(rf'-({UUID})(?:_{UUID})?\.jsonl$', f)] if m}

    def look(self):
        """Threads of this project: the main session, the rows of the table, those agraph has started, and everything these have started"""
        if self.seen is not None: return self.seen
        p = self.p; s = p.q('facts_codex.json'); store = util.load(s, {}); own = util.load(p.q('codex_threads.json'), {}); ids = p.main_ids(self.name); rows = {r['id'] for r in p.table() if re.fullmatch(UUID, r['id'])}; out = {}
        F = self.files() if ids or own or rows else {}; want = (set(own) | set(ids[-1:]) | rows) & set(F); g = p.q('codex_parents.json'); parents = util.load(g, {}) if F else {}
        for i, f in F.items():
            if i not in parents:
                try:
                    with open(f) as h: parents[i] = (json.loads(h.readline()).get('payload') or {}).get('parent_thread_id') or ''
                except (OSError, ValueError, AttributeError): parents[i] = ''
        if F: util.save(g, parents)
        while True:
            new = {i for i, q in parents.items() if q in want and i in F} - want; want |= new
            if not new: break
        for i in want:
            try: store[i] = advance(store.get(i, {}), F[i], p['folders.agents'])
            except OSError: continue
        snap = max((a['snapshot'] for a in store.values() if a.get('snapshot')), default=None)
        for i in want & set(store):
            a = store[i]; seen = os.path.getmtime(F[i]); last = a['last']; size = (a['window'] or 0) * .9 / .95; q = own.get(i, {}); parent = a['parent'] or q.get('parent') or 'main'
            if last == 'open' and time.time() - seen > 60 and self.open(i) is False: last = 'interrupted'          # its process has gone in the middle of a turn
            out['main' if i in ids else i] = fact(name=q.get('name') or a['name'], parent='main' if parent in ids else parent, level=1 + a['level'] if a['level'] else None, born=a['born'], seen=seen, order=a['order'], last=last, limit=a['limit'],
                resets=snap[1] if last == 'limit' and snap and snap[1] > a['limit'] else None, summaries=a['summaries'], kept=a['kept'], full=round(100 * a['tokens'] / size) if a['tokens'] is not None and size else None)
        util.save(s, store); self.seen = out; return out

    def agents(self): return {i: f for i, f in self.look().items() if i != 'main'}
    def main(self): return self.look().get('main')
    def here(self): i = os.environ.get('CODEX_THREAD_ID'); return i, i

    def open(self, i):
        """Has a process this thread open? None if that cannot be seen. The program keeps a lock on a file as long as it has the thread open."""
        d = os.path.join(self.home, 'thread-writer-locks')
        if not os.path.isdir(d): return None
        try:
            with open(os.path.join(d, i + '.lock'), 'rb') as h: fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB); return False
        except FileNotFoundError: return False
        except BlockingIOError: return True
        except OSError: return None

    def run(self, more, text, log):
        """codex exec in a process of its own, the text on its standard input"""
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, 'a') as h: k = subprocess.Popen([self.c['command'], 'exec', '-C', self.p.session_folder(), *map(str, self.c['options']), *more], cwd=self.p.session_folder(), stdin=subprocess.PIPE, stdout=h, stderr=subprocess.STDOUT, text=True, start_new_session=True, env=environment(self.p))
        k.stdin.write(text); k.stdin.close(); return k

    def notify(self, i, text):
        if self.open(i):
            rc, _, o = util.sh([self.c['command'], 'queue', '--thread', i, '--message', text], 60); return rc == 0, 'message queued; its thread takes it when it is idle' if rc == 0 else o.strip()[-200:]
        if (util.load(self.p.q('facts_codex.json'), {}).get(i) or {}).get('level'): return False, 'this agent lives inside the thread that started it: write to that one'
        log = self.p.q('logs', f'agent_{i}.log')
        try: k = self.run(['resume', '--json', '--skip-git-repo-check', i, '-'], text, log)
        except OSError as e: return False, str(e)
        time.sleep(2); ok = k.poll() in (None, 0); return ok, 'its thread goes on; output: ' + self.p.rel(log) if ok else util.read(log)[-200:]

    def start(self, name, prompt):
        log = self.p.q('logs', f'start_{util.stamp()}_{os.getpid()}.log'); found = lambda: re.search(rf'"thread\.started".*?"thread_id":\s*"({UUID})"', util.read(log)); end = time.time() + 60
        try: k = self.run(['--json', '--skip-git-repo-check', '-'], prompt, log)
        except OSError as e: return None, str(e)
        while time.time() < end and not found() and k.poll() is None: time.sleep(.3)
        m = found()
        if not m: return None, 'codex did not start a thread: ' + util.read(log)[-300:]
        f = self.p.q('codex_threads.json'); own = util.load(f, {}); own[m[1]] = dict(name=name, parent=me(self.p) or 'main'); util.save(f, own); return m[1], 'started; its output: ' + self.p.rel(log)

    def check(self):
        bad = [] if shutil.which(self.c['command']) else [f"command {self.c['command']} is missing"]
        if not os.path.isdir(self.home): bad.append(f'no folder {self.home}: has Codex been used on this machine?')
        return bad, ['the hooks of Codex work only after the user has approved them in it with /hooks; the loop does not depend on them'] if os.path.exists(self.hooks.file()) else []
