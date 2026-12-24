"""Jobs on this machine or on a Kubernetes cluster: submit, see how they ended, look at the running ones. Never deletes, stops or suspends a job.
Marks of the look (queue/jobs.txt), each means "look at it", not "stop it":
IDLE  runs, but uses neither processor nor graphics card, after the time it has for its start (jobs.idle_minutes)
QUIET no new line in its log for longer than half of its age and at least 30 min
WAITS has no machine yet          PAUSED suspended"""
import json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from . import reserved, util
from .config import REPO
END = re.compile(r'^\[.*\] exit (-?\d+);')


def last(text): return next((l for l in reversed(text.replace('\r', '\n').splitlines()) if l.strip()), '')


# ---- this machine
def record(p, n): return p.q('local', n + '.json')
def logfile(p, n): return p.q('logs', n + '.log')


def local_alive(p, n):
    r = util.load(record(p, n), None)
    if not r or not util.alive(r['pid']): return None
    return r if n in util.sh(['ps', '-o', 'command=', '-p', str(r['pid'])])[1] else None          # a process number can be given to somebody else


def run(p, n, cmd):
    """The body of a local job: log with a last line that says how it ended."""
    os.makedirs(p.q('logs'), exist_ok=True); t = time.time()
    with open(logfile(p, n), 'a') as f:
        f.write(f'[{util.utc()}] start; command: {cmd}\n'); f.flush()
        rc = subprocess.run(['bash', '-c', cmd], cwd=p.root, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUNBUFFERED='1', **reserved.environment(p, n))).returncode
        f.write(f'\n[{util.utc()}] exit {rc}; wall {time.time() - t:.0f}s\n')
    return rc


# ---- cluster
def incomplete(p):
    """Without these three agraph could not tell the jobs of this project from those of other people, so it says nothing to the cluster."""
    k = p['jobs.kubernetes']; return [f'jobs.kubernetes.{x}' for x, ok in (('namespace', k['namespace']), ('prefix', k['prefix']), ('label', re.fullmatch(r'[\w./-]+=[\w.-]+', k['label']))) if not ok]


def refusal(p):
    """Why the loop does not start with these settings, or ''"""
    lack = incomplete(p) if p['jobs.kind'] == 'kubernetes' else []
    return f'The loop does not start: jobs.kind is "kubernetes", but {", ".join(lack)} {"is" if len(lack) == 1 else "are"} empty or wrong in agraph.toml. Without them the jobs of this project cannot be told from those of other people.' if lack else ''


def forbidden(p, *a):
    """'' if this command may be sent to the cluster, else why nothing is sent. kube() asks it, and gitsave.py, which sends a file."""
    if p['jobs.kind'] != 'kubernetes' and not p['jobs.kubernetes.helper'] or incomplete(p): return 'nothing was sent to the cluster; agraph.toml lacks ' + (', '.join(incomplete(p)) or 'jobs.kind = "kubernetes"')
    if a[0] not in ('get', 'create', 'exec', 'top', 'logs'): return f'agraph never sends "{a[0]}" to a cluster'
    return foreign(p, a, lambda *b: send(p, *b)) if a[0] in ('exec', 'top', 'logs') else ''


def send(p, *a, t=60, data=None): k = p['jobs.kubernetes']; return util.sh([k['kubectl'], '-n', k['namespace']] + list(a), t, data)          # only for the two functions beside it


def kube(p, *a, t=60, data=None):
    """Every word to the cluster goes through here."""
    why = forbidden(p, *a); return (1, '', why) if why else send(p, *a, t=t, data=data)


def foreign(p, a, send):
    """Asked right before every command that concerns one pod or job: '' if it is ours, by its name and by its label, else why nothing is sent. The helper pod is named in agraph.toml by the user."""
    k = p['jobs.kubernetes']; n = next((x for x in a[2 if a[0] == 'top' else 1:] if not x.startswith('-')), '')
    if a[0] == 'exec' and k['helper'] and n == k['helper']: return ''
    kind, _, bare = n.rpartition('/')
    if not bare.startswith(k['prefix']): return f'{n or "(no name)"} is not ours: its name does not begin with {k["prefix"]}; nothing was sent'
    key, _, value = k['label'].partition('='); rc, o, _ = send('get', kind or 'pod', bare, '-o', 'json')
    try: mine = rc == 0 and ((json.loads(o).get('metadata') or {}).get('labels') or {}).get(key) == value
    except ValueError: mine = False
    return '' if mine else f'{n} does not show the label {k["label"]}, so it is not taken for ours; nothing was sent'


def ours(p, pods): x = p['jobs.kubernetes.prefix']; return [o for o in pods if o['metadata']['name'].startswith(x)]          # the label chooses, the prefix must agree


def fill(p, template, x):
    k = p['jobs.kubernetes']; key, _, value = k['label'].partition('=')
    v = dict(name=k['prefix'] + x['name'], job=x['name'], namespace=k['namespace'], label_key=key, label_value=value, command=json.dumps(x.get('cmd') or ''), cpu=x.get('cpu', 1), mem=x.get('mem', 2), gpu=x.get('gpu', 0), seconds=round(float(x.get('hours') or 24) * 3600), log_folder=k['log_folder'])
    text = util.read(p.at(template)); gpu = float(v['gpu'] or 0) > 0
    text = re.sub(r'(?m)^.*# if gpu *$\n?', (lambda m: re.sub(r' *# if gpu *$', '', m[0], flags=re.M)) if gpu else '', text)
    return re.sub(r'\{\{(\w+)\}\}', lambda m: str(v[m[1]]), text)


def cluster(p):
    """{name: status} of all jobs of this project"""
    k = p['jobs.kubernetes']; rc, o, _ = kube(p, 'get', 'jobs', '-l', k['label'], '-o', 'json')
    if rc: return None
    return {j['metadata']['name'].removeprefix(k['prefix']): dict(j.get('status', {}), suspend=j.get('spec', {}).get('suspend')) for j in json.loads(o or '{"items":[]}')['items'] if j['metadata']['name'].startswith(k['prefix'])}


def helper(p, cmd, t=90, data=None):
    k = p['jobs.kubernetes']; return kube(p, 'exec', *(['-i'] if data is not None else []), k['helper'], '--', 'sh', '-c', cmd, t=t, data=data)


def tails(p, names):
    """{name: (minutes since the last line, last line)}, from the volume if there is a helper pod, else from the cluster's own logs"""
    k = p['jobs.kubernetes']; out = {}
    if not names: return out
    if k['helper'] and k['log_folder']:
        o = helper(p, f"cd '{k['log_folder']}' && date +%s; for n in {' '.join(names)}; do [ -f $n.log ] && echo \"$n $(stat -c %Y $n.log) $(tail -c 400 $n.log | tr '\\r' '\\n' | grep . | tail -1 | cut -c1-200)\"; done")[1].splitlines()
        t0 = int(o[0]) if o and o[0].strip().isdigit() else 0
        for l in o[1:]:
            a = l.split(' ', 2)
            if len(a) > 1 and a[1].isdigit(): out[a[0]] = (max(0, t0 - int(a[1])) / 60, a[2] if len(a) > 2 else '')
        return out
    for n in names:
        rc, o, _ = kube(p, 'logs', 'job/' + k['prefix'] + n, '--tail=3', '--timestamps')
        l = last(o) if rc == 0 else ''; m = re.match(r'^(\d{4}-\S+)\s(.*)', l)
        if m: out[n] = (max(0, time.time() - util.seconds(m[1])) / 60, m[2])
    return out


# ---- both
def submit(p, x):
    """-> ('ok' | 'later' | 'refused', text)"""
    if x['cmd'] is None:          # a launcher of the project; it says itself whether there is room
        rc, _, o = util.sh(x['line'], 120, cwd=p.at(x['folder']), env=dict(os.environ, AUTOQ='1', AGRAPH_QUEUE='1'))
        return ('ok' if re.search(r'\bcreated\b|\bsubmitted\b', o) else 'later' if rc == 75 or 'already running' in o or 'cap' in o.split() else 'refused'), o
    if p['jobs.kind'] == 'local':
        s = util.load(p.q('state.json'), {})
        if sum(1 for n, v in s.items() if v == 'submitted' and local_alive(p, n)) >= p['jobs.at_once']: return 'later', ''
        k = subprocess.Popen([sys.executable, os.path.join(REPO, 'agraph'), '--project', p.root, '_run', x['name'], x['cmd']], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        util.save(record(p, x['name']), dict(pid=k.pid, start=time.time())); KIDS.append(k); return 'ok', ''
    J = cluster(p)
    if J is None: return 'later', 'the cluster does not answer'
    if sum(1 for s in J.values() if s.get('active')) >= p['jobs.at_once']: return 'later', ''
    text = fill(p, p['jobs.kubernetes']['manifest'], x)
    rc, _, o = kube(p, 'create', '-f', '-', data=text); return ('ok' if rc == 0 else 'later' if rc == 124 else 'refused'), o


KIDS = []          # local jobs started by this process, so that ended ones do not stay behind as zombies


def ended(p, names):
    """{name: exit code} of those that have ended; -1 = killed without a last line"""
    out = {}
    if not names: return out
    KIDS[:] = [k for k in KIDS if k.poll() is None]
    if p['jobs.kind'] == 'local':
        for n in names:
            if not os.path.exists(record(p, n)): continue
            m = END.match(last(util.read(logfile(p, n))))
            if m: out[n] = int(m[1])
            elif not local_alive(p, n) and util.age(record(p, n)) > 5: out[n] = -1
    elif p['jobs.kind'] == 'kubernetes':
        k = p['jobs.kubernetes']
        if k['helper'] and k['log_folder']:
            for n, (_, l) in tails(p, names).items():
                m = END.match(l)
                if m: out[n] = int(m[1])
        for n, s in (cluster(p) or {}).items():
            if n in names and n not in out and not s.get('active'):
                if s.get('succeeded'): out[n] = 0
                elif s.get('failed'): out[n] = -1 if k['helper'] else 1
    return out


def look(p):
    """-> [dict(name, mark, age, gpu, cpu, quiet, last)], first the ones to look at"""
    out = []; s = util.load(p.q('state.json'), {}); limit = p['jobs.idle_minutes']
    if p['jobs.kind'] == 'local':
        for n in [n for n, v in s.items() if v == 'submitted']:
            r = local_alive(p, n)
            if not r: continue
            t = (time.time() - r['start']) / 60; q = (util.age(logfile(p, n)) or 0) / 60
            cpu = sum(float(a[1]) for a in (l.split() for l in util.sh(['ps', '-axo', 'pgid,pcpu'])[1].splitlines()[1:]) if len(a) == 2 and a[0] == str(r['pid']))
            out.append(dict(name=n, age=round(t), gpu=0, cpu=f'{cpu / 100:.1f}', quiet=round(q), last=last(util.read(logfile(p, n)))[:90], mark=' '.join(['IDLE'] * (t > limit and cpu < 5) + ['QUIET'] * (q > max(30, t / 2))) or 'ok'))
    elif p['jobs.kind'] == 'kubernetes':
        k = p['jobs.kubernetes']; pods = ours(p, json.loads(kube(p, 'get', 'pods', '-l', k['label'], '-o', 'json')[1] or '{"items":[]}')['items'])
        name = lambda o: (o['metadata'].get('labels', {}).get('job-name') or re.sub(r'-[a-z0-9]{5}$', '', o['metadata']['name'])).removeprefix(k['prefix'])
        pods = [o for o in pods if o['status'].get('phase') in ('Running', 'Pending') and 'deletionTimestamp' not in o['metadata'] and o['metadata'].get('labels', {}).get('session') != 'interactive']; T = tails(p, [name(o) for o in pods if o['status']['phase'] == 'Running'])
        def one(o):
            n = name(o); st = o['status']; t = (time.time() - util.seconds(st.get('startTime') or o['metadata']['creationTimestamp'])) / 60; r = o['spec']['containers'][0].get('resources', {}).get('requests', {}); g = int(r.get('nvidia.com/gpu', 0) or 0)
            if st['phase'] == 'Pending': return dict(name=n, mark='WAITS', age=round(t), gpu=g, cpu='-', quiet=None, last=(next((c.get('message', '') for c in st.get('conditions', []) if c.get('status') == 'False'), '') or 'starting')[:110])
            top = kube(p, 'top', 'pod', o['metadata']['name'], '--no-headers')[1].split(); mc = int(re.sub(r'\D', '', top[1])) if len(top) > 1 and re.search(r'\d', top[1]) else None
            use = [int(v) for v in re.findall(r'\d+', kube(p, 'exec', o['metadata']['name'], '--', 'nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits')[1])] if g else []
            q, l = T.get(n, (None, 'no log')); m = ['IDLE'] * (t > limit and mc is not None and mc < 50 and (not g or bool(use) and max(use) == 0)) + ['QUIET'] * (q is not None and q > max(30, t / 2))
            return dict(name=n, mark=' '.join(m) or 'ok', age=round(t), gpu=g, cpu='-' if mc is None else f'{mc / 1000:.1f}', quiet=None if q is None else round(q), last=l[:90])
        with ThreadPoolExecutor(8) as ex: out = list(ex.map(one, pods))
        out += [dict(name=n, mark='PAUSED', age=None, gpu=0, cpu='-', quiet=None, last='') for n, j in (cluster(p) or {}).items() if j.get('suspend')]
    out.sort(key=lambda r: (r['mark'] == 'ok', -(r['age'] or 0))); util.save(p.q('jobs.json'), out)
    L = [f"{util.utc()} {len(out)} active, {sum(r['mark'] != 'ok' for r in out)} to look at"] + [f"{r['mark']:11s} {r['name']:20s} age {util.hm((r['age'] or 0) * 60)} cores {r['cpu']} last line {util.hm(None if r['quiet'] is None else r['quiet'] * 60)} ago | {r['last']}" for r in out]
    return out, L


# ---- interactive pods for short checks; they end by themselves
def shell(p, a):
    k = p['jobs.kubernetes']; key = k['prefix'] + 'i-'; name = a[1] if len(a) > 1 else ''
    if p['jobs.kind'] != 'kubernetes': return 1, 'interactive pods need jobs.kind = "kubernetes"; on this machine simply run the command'
    P = [(o['metadata']['name'], o['status'].get('phase')) for o in ours(p, json.loads(kube(p, 'get', 'pods', '-l', k['label'] + ',session=interactive', '-o', 'json')[1] or '{"items":[]}')['items'])]
    live = [n for n, s in P if s in ('Running', 'Pending')]; mine = next((n for n in live if n.startswith(f'{key}{name}-')), None)
    if a[0] == 'list': return 0, '\n'.join(live) or 'none open'
    if not re.fullmatch(r'[a-z0-9-]+', name): return 1, 'usage: agraph shell start|run|stop <agent, lowercase> [command]   agraph shell list'
    if a[0] == 'start':
        if mine: return 0, 'already open: ' + mine
        if len(live) >= k['shells_at_once']: return 1, f"{len(live)} interactive pods are open (jobs.kubernetes.shells_at_once); put the work into the queue or wait"
        rc, _, o = kube(p, 'create', '-f', '-', data=fill(p, k['shell_manifest'], dict(name='i-' + name))); return rc, o.strip()
    if not mine: return 1, f'no open pod for {name}'
    if a[0] == 'run': rc, _, o = kube(p, 'exec', mine, '--', 'bash', '-c', f"touch /tmp/used; {' '.join(a[2:])}; rc=$?; touch /tmp/used; exit $rc", t=3600); return rc, o
    if a[0] == 'stop': rc, _, o = kube(p, 'exec', mine, '--', 'touch', '/tmp/stop'); return rc, o or 'asked to finish: ' + mine
    return 1, 'start, run, stop or list'
