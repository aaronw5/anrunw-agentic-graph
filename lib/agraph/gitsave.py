"""Commits the project folder once an hour (git.every_minutes) and copies the repository to a second place (backup in agraph.toml). No agent has to remember it.
Left out and named in queue/git.txt: large files that are not listed in git_large_ok.txt or git_left_out.txt, files with something that looks like a password or key,
files written in the last seconds. Never: a remote, a push, a command that changes the working files, deleting or overwriting a backup."""
import fcntl, hashlib, os, re, shutil, subprocess, sys, time
from . import jobs, util
from .config import REPO
from .secrets import secret
QUIET = 20          # seconds: a file written this recently may be half written
ENV = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}


def git(p, *a, data=None, need=True):
    r = subprocess.run(['git', '-C', p.root, '-c', 'core.quotepath=off', '-c', 'commit.gpgsign=false', *a], input=data, capture_output=True, env=ENV, timeout=600)
    if need and r.returncode: raise RuntimeError('git ' + a[0] + ': ' + r.stderr.decode(errors='replace').strip()[-300:])
    return r.stdout


def names(p, f): return {l.split('#')[0].strip() for l in util.read(p.at(f)).splitlines()} - {''}


def stage(p):
    p.young = 0          # files left for the next commit because they were just written
    ok = names(p, 'git_large_ok.txt'); index, done, large, bad, marks, imp = [], [], [], [], [], None; mf = p.at('.git', 'agraph.marks')
    for l in git(p, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames').split(b'\0'):
        if not l: continue
        f = os.fsdecode(l[3:]); q = p.at(f)
        if not os.path.lexists(q): index.append(b'0 ' + b'0' * 40 + b'\t' + os.fsencode(f)); done.append(f); continue
        try:
            if os.path.islink(q): b = os.fsencode(os.readlink(q)); mode = b'120000'
            else:
                st = os.stat(q)
                if time.time() - st.st_mtime < QUIET: p.young += 1; continue
                if st.st_size > (p['git.data_limit_bytes'] if re.search(r'\.(jsonl?|csv|tsv)$', f) else p['git.limit_bytes']) and f not in ok: large.append((f, st.st_size)); continue
                with open(q, 'rb') as h: b = h.read()
                mode = b'100755' if st.st_mode & 0o100 else b'100644'
                if os.stat(q).st_mtime_ns != st.st_mtime_ns or len(b) != st.st_size: continue
        except OSError: continue
        n = secret(b)          # exactly the bytes that are committed are searched
        if n: bad.append((f, n)); continue
        done.append(f); marks.append((mode, f))
        if not imp: imp = subprocess.Popen(['git', '-C', p.root, 'fast-import', '--quiet', '--export-marks=' + mf], stdin=subprocess.PIPE, env=ENV)          # one process for all files
        imp.stdin.write(b'blob\nmark :%d\ndata %d\n' % (len(marks), len(b)) + b + b'\n')
    if imp:
        imp.stdin.close()
        if imp.wait(): raise RuntimeError('git fast-import failed')
        with open(mf, 'rb') as h: sha = dict(l.split() for l in h)
        index += [m + b' ' + sha[b':%d' % (i + 1)] + b'\t' + os.fsencode(f) for i, (m, f) in enumerate(marks)]
    if index: git(p, 'update-index', '-z', '--index-info', data=b'\0'.join(index) + b'\0')
    return done, large, bad


def areas(paths):
    n = {}
    for f in paths: k = '/'.join(f.split('/')[:2]) if f.count('/') > 1 else f.split('/')[0]; n[k] = n.get(k, 0) + 1
    L = [f'{k} ({v})' if v > 1 else k for k, v in sorted(n.items(), key=lambda x: (-x[1], x[0]))]
    return ', '.join(L[:6]) + (f' and {len(L) - 6} more' if len(L) > 6 else '')


def commit(p):
    lock = p.at('.git', 'index.lock')
    if os.path.exists(lock):
        if util.age(lock) < 1800: raise RuntimeError('another git command is running')
        os.rename(lock, lock + '.left_' + util.stamp())          # left by a git that was killed
    done, large, bad = stage(p)
    first = not git(p, 'rev-parse', '-q', '--verify', 'HEAD', need=False)
    if done if first else git(p, 'diff', '--cached', '--name-only', '-z'):
        t = p['git.trailer'].strip(); git(p, 'commit', '-q', '--no-verify', '-F', '-', data=(f"Saved {util.utc()}: {areas(done) or 'staged by hand'}" + (f'\n\n{t}' if t else '') + '\n').encode())
    known = names(p, 'git_left_out.txt'); new = [x for x in large if x[0] not in known]
    L = [f"{util.utc()} last commit {git(p, 'log', '-1', '--format=%h %cI', need=False).decode().strip()}; {len(large)} large files left out, {len(new)} of them new; {len(bad)} with a possible secret"]
    L += [f'LARGE {f} {s / 1e6:.1f} MB is not saved: name it in git_large_ok.txt (save it) or in git_left_out.txt (leave it out)' for f, s in new]
    L += [f"SECRET {f} looks like {', '.join(n)}: not saved" for f, n in bad]
    util.write(p.q('git.txt'), '\n'.join(L) + '\n'); return len(done)


def hourly(p, now=False):
    if not os.path.isdir(p.at('.git')): return 'no git repository here'
    f = p.q('git.json'); s = util.load(f, {}); t = time.time(); s.setdefault('since', t); out = 'not due'
    if now or t - max(s.get('saved', 0), s.get('tried', 0)) >= p['git.every_minutes'] * 60:
        s['tried'] = t
        try: out = f'{commit(p)} files saved' + (f'; {p.young} written in the last {QUIET} seconds left for the next time' if p.young else ''); s['saved'] = t; s.pop('error', None)
        except (RuntimeError, OSError, subprocess.SubprocessError) as e: s['error'] = out = str(e)[-200:]
    if p['backup.kind'] != 'none' and s.get('saved') and t - max(s.get('copied', 0), s.get('copy_tried', 0) + 3600 - p['backup.every_hours'] * 3600) >= p['backup.every_hours'] * 3600:
        s['copy_tried'] = t; subprocess.Popen([sys.executable, os.path.join(REPO, 'agraph'), '--project', p.root, 'backup'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    util.save(f, s); return out


def backup(p, full=False):
    """A git bundle: first a full one, then only what is new; compared by checksum. To restore: git clone <full bundle>, then git pull --ff-only <each later one> main"""
    if p['backup.kind'] == 'none': return 1, 'backup.kind in agraph.toml is "none"'
    if not p['backup.place']: return 1, 'backup.place in agraph.toml is empty'
    with open(p.q('backup.lock'), 'a') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: return 1, 'a backup is already running'
        if util.sh(['git', '-C', p.root, 'rev-parse', '--verify', '-q', 'HEAD'])[0]: return 0, f'nothing has been committed yet, so there is nothing to copy (agraph save commits files that have not changed for {QUIET} seconds)'
        bf = p.q('backup.json'); s = util.load(bf, {})
        def note(**k): g = util.load(p.q('git.json'), {}); g.update(k); util.save(p.q('git.json'), g)
        try:
            head = git(p, 'rev-parse', 'HEAD').decode().strip(); old = s.get('head'); place = p['backup.place']
            if head == old and not full: note(copied=time.time(), copy_error=None); return 0, 'nothing new to copy'
            full = full or not old; name = f"{p['project.name']}_{util.stamp()}_" + (f'full_{head[:10]}' if full else f'{old[:10]}_to_{head[:10]}') + '.bundle'; name = re.sub(r'[^\w.-]', '-', name)
            tmp = p.at('.git', name); branch = git(p, 'rev-parse', '--abbrev-ref', 'HEAD').decode().strip(); git(p, 'bundle', 'create', tmp, branch, *([] if full else ['^' + old]))
            with open(tmp, 'rb') as h: b = h.read()
            md5 = hashlib.md5(b).hexdigest()
            if p['backup.kind'] == 'folder':
                d = p.at(os.path.expanduser(place)); os.makedirs(d, exist_ok=True); to = os.path.join(d, name)
                if os.path.exists(to): raise RuntimeError(f'{name} exists already')
                shutil.copyfile(tmp, to)
                with open(to, 'rb') as h: got = hashlib.md5(h.read()).hexdigest()
            else:
                k = p['jobs.kubernetes']
                a = ['exec', '-i', k['helper'], '--', 'sh', '-c']; why = 'jobs.kubernetes.helper is empty' if not k['helper'] else jobs.forbidden(p, *a)
                if why: raise RuntimeError(why)
                c = [k['kubectl'], '-n', k['namespace'], *a]
                r = subprocess.run(c + [f"set -e; set -C; mkdir -p '{place}'; cd '{place}'; cat > {name}"], input=b, capture_output=True, timeout=1800)          # set -C: no file is overwritten
                if r.returncode: raise RuntimeError(r.stderr.decode(errors='replace')[-200:])
                got = (jobs.helper(p, f"cd '{place}' && md5sum {name}")[1].split() or [''])[0]
            if got != md5: raise RuntimeError(f'the copy {name} differs from the original; the next one gets a new name')
            util.append(p.q('backups.txt'), f'{util.utc()} {name} {len(b)} bytes md5 {md5}\n'); util.save(bf, dict(head=head)); note(copied=time.time(), copy_error=None); os.remove(tmp)
            return 0, f'{name}, {len(b) / 1e6:.1f} MB, checksum equal'
        except (RuntimeError, OSError, subprocess.SubprocessError) as e: note(copy_error=str(e)[-200:]); return 1, str(e)
