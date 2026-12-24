"""Any program that can run a command. Nothing is watched: an agent says itself what it does ("agraph report"), and what it does not say is unknown.
Its reports are queue/reports/<id>.json. It is started again by the end of its own "agraph wait", or by a command of the project:
    [programs.files]
    start = "myagent --folder {root} --prompt-file {prompt}"      # optional
    notify  = "myagent --resume {id} --prompt-file {prompt}"        # optional
Both run detached with AGRAPH_AGENT=<id> in their environment; their output goes to queue/logs/agent_<id>.log."""
import glob, os, re, shlex, subprocess, time
from . import Base, environment, fact, me
from .. import util
STATES = dict(working='open', waiting='end', done='end', limit='limit', stopped='interrupted')          # what an agent may report -> what agraph calls it


class Adapter(Base):
    name = 'files'; title = 'any program (reports itself)'
    ids = r'[a-z0-9][a-z0-9-]*-\d+'
    env = ('AGRAPH_AGENT',)
    STATES = STATES
    words = dict(
        start='Start it with the means of its program and give it the prompt that `agraph prompt "<name>"` prints.',
        message='`agraph tell "<name>" "<text>"`; it gets the text at the end of its wait, or with its next report',
        stop='Stop it with the means of its program, then `agraph report "<name>" stopped`.',
        background='Run the command in the foreground: it ends when there is something to do. If your program cuts long commands off, start it again; nothing is lost. If your program can run a command in the background and starts you again at its end, do that instead.',
        compact='agraph does not see when your program shortens your conversation: when you notice it, read your notes file again. If you can see how full you are, say so: `agraph report "<your name>" working --context 45`.')

    @property
    def can_notify(self): return bool(self.c.get('notify'))
    @property
    def can_start(self): return bool(self.c.get('start'))

    def folder(self, *more): return self.p.q('reports', *more)
    def file(self, i): return self.folder(i + '.json')
    def has(self, i): return os.path.exists(self.file(i))

    def one(self, i, table):
        r = util.load(self.file(i), {})
        x = fact(name=r.get('name') or i, parent=r.get('parent') or 'main', born=r.get('born'), seen=r.get('time'), order=r.get('order') or '', last=STATES.get(r.get('state'), ''), final=r.get('state') == 'done', full=r.get('context'), resets=r.get('resets'), limit=r.get('time') if r.get('state') == 'limit' else None)
        file = table.get(i)
        if file and os.path.exists(self.p.at(file)): x['seen'] = max(x['seen'] or 0, os.path.getmtime(self.p.at(file)))          # its notes file is a sign of life too
        return x

    def agents(self):
        table = {r['id']: r['file'] for r in self.p.table()}
        return {i: self.one(i, table) for f in glob.glob(glob.escape(self.folder()) + '/*.json') for i in [os.path.basename(f)[:-5]] if i != 'main'}

    def main(self): return self.one('main', {'main': self.p['files.main']}) if self.has('main') else None

    def new(self, name):
        """A new id: the name in small letters and a number that was never used. A row that was never started keeps the id it has."""
        r = self.p.named(name)
        if r and self.has(r['id']) and not util.load(self.file(r['id']), {}).get('state'): return r['id']
        s = re.sub(r'[^a-z0-9]+', '-', re.sub(r' \([^()]*\)$', '', name).lower()).strip('-') or 'agent'
        old = [re.fullmatch(re.escape(s) + r'-(\d+)\.json', f) for f in (os.listdir(self.folder()) if os.path.isdir(self.folder()) else [])]
        return f'{s}-{1 + max([int(m[1]) for m in old if m], default=0)}'

    def report(self, i, **k):
        r = util.load(self.file(i), dict(id=i, born=time.time())); r.update({a: b for a, b in k.items() if b is not None}, time=time.time())
        if k.get('state') not in (None, 'limit'): r.pop('resets', None)
        util.save(self.file(i), r); return r

    def run(self, what, i, text):
        f = self.folder('prompts', f'{i}_{util.stamp()}.txt'); util.write(f, text); v = dict(root=self.p.root, id=i, prompt=f)
        c = re.sub(r'\{(root|id|prompt)\}', lambda m: shlex.quote(v[m[1]]), self.c[what]); log = self.p.q('logs', f'agent_{i}.log'); os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, 'a') as h: subprocess.Popen(['sh', '-c', c], cwd=self.p.root, stdin=subprocess.DEVNULL, stdout=h, stderr=subprocess.STDOUT, start_new_session=True, env=environment(self.p, AGRAPH_AGENT=i))
        return self.p.rel(log)

    def notify(self, i, text):
        if not self.can_notify: return False, self.word('message')
        self.report(i, state='working'); return True, 'started again; its output: ' + self.run('notify', i, text)

    def start(self, name, prompt):
        if not self.can_start: return None, self.word('start')
        i = self.new(name); self.report(i, name=name, state='working', parent=me(self.p) or 'main', order=prompt[:1500]); return i, 'started; its output: ' + self.run('start', i, prompt.replace('<id>', i))

    def here(self): i = os.environ.get('AGRAPH_AGENT'); return ('main', None) if i == 'main' else (None, i)
