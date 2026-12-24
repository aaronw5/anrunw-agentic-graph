"""Loaded by every Python program of a job, because the job has this folder in PYTHONPATH. Stops a program that opens reserved test data without a plan written beforehand (lib/agraph/reserved.py says how and why).
Alone in its folder and without any import of agraph, so that it can also be copied into the Python path of a job on a cluster.
AGRAPH_RESERVED   file with the list: {"root": ..., "files": [patterns], "opened": folder for the records}
AGRAPH_JOB        name of the job          AGRAPH_PLAN   the plan that allows the opening
Not seen: files opened by a library without Python's own open (some readers of HDF5 and ROOT files), programs in other languages, python -S and python -I."""
import fnmatch, hashlib, json, os, re, sys, time
LIST = os.environ.get('AGRAPH_RESERVED'); passed, busy = set(), []


def stop(text):
    print(f'reserved data: {text}', file=sys.stderr, flush=True); os._exit(13)          # not an exception: a program could go on after it


def look(path, D):
    f = os.path.realpath(path); rel = os.path.relpath(f, D['root'])
    if f in passed or not any(fnmatch.fnmatch(rel, x) or fnmatch.fnmatch(f, x) for x in D['files']): return
    job, plan = os.environ.get('AGRAPH_JOB'), os.environ.get('AGRAPH_PLAN')
    how = 'Nothing was read. Develop and choose on validation data. The test is one job of the queue: AGRAPH_PLAN=<the plan> before its command, and in the plan the line "Opens reserved data: ' + rel + '"'
    if not job or not plan: stop(f'{rel} was to be opened by {sys.argv[0] if getattr(sys, "argv", None) else "python"} without a plan. {how}')
    try:
        with open(os.path.join(D['root'], plan), 'rb') as h: t = h.read()
    except OSError: stop(f'the plan {plan} cannot be read. {how}')
    names = [x.strip() for l in re.findall(r'^Opens reserved data: *(.+)$', t.decode(errors='replace'), re.M) for x in l.split(',')]
    if not any(fnmatch.fnmatch(rel, x) for x in names): stop(f'{plan} does not name {rel}. {how}')
    os.makedirs(D['opened'], exist_ok=True); r = os.path.join(D['opened'], re.sub(r'[^A-Za-z0-9._-]', '_', rel) + '.json'); new = dict(file=rel, job=job, plan=plan, sha256=hashlib.sha256(t).hexdigest(), time=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    try:
        with os.fdopen(os.open(r + '.new' + str(os.getpid()), os.O_CREAT | os.O_WRONLY), 'w') as h: json.dump(new, h)
        try: os.link(r + '.new' + str(os.getpid()), r)          # fails if another job was first
        finally: os.remove(r + '.new' + str(os.getpid()))
    except FileExistsError:
        with open(r) as h: old = json.load(h)
        if (old['job'], old['sha256']) != (job, new['sha256']): stop(f"{rel} has been opened already, on {old['time']} by the job {old['job']} with {old['plan']}. It is opened once. If that job broke off before it had a result, the user decides: the record {r} is then moved away")
    passed.add(f); print(f'reserved data: {rel} opened by the job {job} with {plan}', flush=True)


def hook(event, a):
    if event != 'open' or busy or not a or not isinstance(a[0], (str, bytes)) or set(str(a[1] or '')) & set('wax'): return
    busy.append(1)
    try: look(os.fsdecode(a[0]), DATA)
    finally: busy.pop()


if LIST:
    try:
        with open(LIST) as h: DATA = json.load(h)
    except (OSError, ValueError) as e: stop(f'the list {LIST} cannot be read ({e}); nothing is started without it')
    if DATA['files']: sys.addaudithook(hook)
HERE = os.path.dirname(os.path.abspath(__file__))
for x in sys.path:          # this file hides another one of the same name, which some installations of Python need
    f = os.path.join(x or '.', 'sitecustomize.py')
    if os.path.isfile(f) and os.path.dirname(os.path.realpath(f)) != os.path.realpath(HERE):
        with open(f, 'rb') as h: exec(compile(h.read(), f, 'exec'), dict(__name__='sitecustomize', __file__=f))
        break
