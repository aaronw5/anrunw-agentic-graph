"""agraph check: is everything there that agraph needs? Says what is missing and how to get it; changes nothing."""
import json, os, shutil
from . import adapters, handover, jobs, skills, util
from .config import NAME, REPO


def main(p):
    bad, note = [], []; need = lambda ok, text: ok or bad.append(text)
    for k in p.unknown: bad.append(f'{NAME}: unknown setting {k} (all settings: lib/agraph/defaults.toml)')
    for k in ('agents', 'done', 'archive', 'notes', 'plans', 'results', 'queue', 'pages'): need(os.path.isdir(p.folder(k)), f"folder {p['folders.' + k]} is missing: agraph init {p.root}")
    for k in ('state', 'jobs', 'rules', 'decisions', 'table', 'main', 'pipeline'): need(os.path.exists(p.file(k)), f"file {p['files.' + k]} is missing: agraph init {p.root}")
    try: json.loads(util.read(p.file('pipeline'), '[]') or '[]')
    except ValueError as e: bad.append(f"{p['files.pipeline']}: {e}")
    for r in p.table(): need(r['file'] and os.path.exists(p.at(r['file'])), f"{r['name']}: notes file {r['file'] or '(none in the table)'} is missing")
    m = handover.missing(util.read(p.file('main')))
    if os.path.exists(p.file('main')) and m: bad.append(f"{p['files.main']}: no section {', '.join(m)}")
    if not p.papers: note.append(f'{NAME} names no paper; agents stand under "Other agents"')
    try: A = adapters.used(p)
    except (ValueError, OSError, AttributeError) as e: A = []; bad.append(f'{NAME}, programs.use: {e}')
    for a in A:
        b, n = a.check(); bad += b; note += n
        try: lack = a.hooks.wanted()[1] if a.hooks else None
        except ValueError as e: lack = None; bad.append(str(e))
        if lack: note.append(f"hooks missing for {a.title} ({', '.join(lack)}): agraph hooks --install, after the user has agreed. Without them the loop does the work by the clock (docs/AUTOMATION.md)")
    lack = [n for _, n, _, _, s in skills.state(p) if s in ('missing', 'old')] if A else []
    if lack: note.append(f"skills missing or older than agraph: {', '.join(dict.fromkeys(lack))}: agraph skills --install")
    if A and not p.main_ids() and not A[-1].has('main'): bad.append('no main session yet: in it, ' + ('agraph report main working' if A[0].name == 'files' else 'agraph main this, or agraph main <session id>'))
    if A and not p.ops(): note.append('no operations agent in the table: all alerts go to the main session')
    if A and not p.restarter(): note.append('no Restarter in the table: the main session starts every successor itself (agraph agent add "Restarter (all)" --role restarter)')
    need(shutil.which('git') or not p['git.on'], 'command git is missing')
    if p['git.on']:
        if not os.path.isdir(p.at('.git')): bad.append('no git repository in the project folder: git init (or git.on = false)')
        elif not util.sh(['git', '-C', p.root, 'config', 'user.email'])[1].strip(): bad.append('git does not know who commits: git config user.name and user.email')
    k = p['jobs.kubernetes']
    if p['jobs.kind'] not in ('none', 'local', 'kubernetes'): bad.append('jobs.kind must be none, local or kubernetes')
    if p['jobs.kind'] == 'kubernetes':
        need(shutil.which(k['kubectl']), f"command {k['kubectl']} is missing")
        why = dict(prefix=' (the start of the name of every job of this project)', label=' (key=value, on every job of this project)')
        for x in jobs.incomplete(p): n = x.split('.')[-1]; bad.append(f"{x} is {'wrong' if k[n] else 'missing'}{why.get(n, '')}: until it is right, nothing is sent to the cluster")
        for f in ('manifest', 'shell_manifest'): need(os.path.exists(p.at(k[f])), f'{k[f]} is missing (templates/cluster of this repository)')
        if not jobs.incomplete(p) and shutil.which(k['kubectl']) and jobs.cluster(p) is None: bad.append('the cluster does not answer: ' + jobs.kube(p, 'get', 'jobs', '-l', k['label'])[2].strip()[-150:])
        if not k['helper']: note.append('no helper pod: how a job ended is known only while the cluster keeps it (ttlSecondsAfterFinished)')
    from . import latex, overleaf
    for s in latex.papers(p):
        if latex.cannot(p): note.append(f"{s.x['title']}: {latex.cannot(p)}; the page shows the source, changes are not taken over")
        lack = [x for x in ('pdfinfo', 'pdftotext', 'pdftoppm') if not shutil.which(x)]
        if lack: note.append(f"{s.x['title']}: {', '.join(lack)} missing (poppler): the page has no pictures of the PDF")
        if (s.x.get('overleaf') or '').strip():
            try: overleaf.Joined(p, s.x)
            except latex.Stop as e: bad.append(f"{s.x['title']}: {e}")
            if not overleaf.joined(s): note.append(f"{s.x['title']} has an address of Overleaf and is not joined yet: the user runs agraph overleaf join {s.x['key']} in a terminal")
    if p['backup.kind'] == 'none': note.append('no backup (backup.kind): the project exists only on this disk')
    elif not p['backup.place']: bad.append('backup.place is empty')
    if (util.age(p.q('alive')) or 1e9) > 1200: bad.append('the loop is not running: agraph start')
    return int(bool(bad)), '\n'.join([f"{p['project.name']}: " + (f'{len(bad)} points' if bad else 'everything is there')] + ['MISSING ' + b for b in bad] + ['note    ' + n for n in note])
