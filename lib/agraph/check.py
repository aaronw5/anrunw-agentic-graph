"""agraph check: is everything there that the shell needs? Says what is missing and how to get it; changes nothing."""
import json, os, re, shutil, time
from . import handover, hooks, jobs, util
from .config import NAME, REPO


def main(p):
    bad, note = [], []; need = lambda ok, text: ok or bad.append(text)
    for k in p.unknown: bad.append(f'{NAME}: unknown setting {k} (all settings: lib/agraph/defaults.toml)')
    for k in ('restart', 'done', 'archive', 'notes', 'plans', 'results', 'queue', 'pages'): need(os.path.isdir(p.folder(k)), f"folder {p['folders.' + k]} is missing: agraph init {p.root}")
    for k in ('state', 'ledger', 'rules', 'agents', 'main', 'pipeline'): need(os.path.exists(p.file(k)), f"file {p['files.' + k]} is missing: agraph init {p.root}")
    try: json.loads(util.read(p.file('pipeline'), '[]') or '[]')
    except ValueError as e: bad.append(f"{p['files.pipeline']}: {e}")
    for r in p.table(): need(r['file'] and os.path.exists(p.at(r['file'])), f"{r['name']}: restart file {r['file'] or '(none in the table)'} is missing")
    m = handover.missing(util.read(p.file('main')))
    if os.path.exists(p.file('main')) and m: bad.append(f"{p['files.main']}: no section {', '.join(m)}")
    if not p.papers: note.append(f'{NAME} names no paper; agents stand under "Other agents"')
    ids = p.main_ids(); T = p.transcripts()
    if not os.path.isdir(T): bad.append(f'no conversations of Claude Code for the session folder {p.session_folder()}: start Claude Code there, or set claude.session_folder')
    if not ids: bad.append(f"no main session yet: in it, agraph main <session id> (the newest *.jsonl in the folder of its conversations)")
    elif not os.path.exists(os.path.join(T, ids[-1] + '.jsonl')): bad.append(f'the main session {ids[-1]} has no conversation in the session folder')
    if not p.ops(): note.append('no operations agent in the table: all alerts go to the main session')
    try: lack = hooks.wanted(p)[2]
    except ValueError as e: lack = []; bad.append(str(e))
    if lack: bad.append(f"hooks missing ({', '.join(lack)}): agraph hooks --install, after the user has agreed")
    for c in ('git', 'ps', 'lsof'): need(shutil.which(c), f'command {c} is missing')
    if p['git.on']:
        if not os.path.isdir(p.at('.git')): bad.append('no git repository in the project folder: git init (or git.on = false)')
        elif not util.sh(['git', '-C', p.root, 'config', 'user.email'])[1].strip(): bad.append('git does not know who commits: git config user.name and user.email')
    k = p['jobs.kubernetes']
    if p['jobs.kind'] not in ('none', 'local', 'kubernetes'): bad.append('jobs.kind must be none, local or kubernetes')
    if p['jobs.kind'] == 'kubernetes':
        need(shutil.which(k['kubectl']), f"command {k['kubectl']} is missing")
        need('=' in k['label'], 'jobs.kubernetes.label must have the form key=value: it tells the jobs of this project from all others')
        need(k['prefix'], 'jobs.kubernetes.prefix is empty: the names of the jobs should begin with something that belongs to this project')
        for f in ('manifest', 'shell_manifest'): need(os.path.exists(p.at(k[f])), f'{k[f]} is missing (templates/cluster of this repository)')
        if '=' in k['label'] and shutil.which(k['kubectl']) and jobs.cluster(p) is None: bad.append('the cluster does not answer: ' + jobs.kube(p, 'get', 'jobs', '-l', k['label'])[2].strip()[-150:])
        if not k['helper']: note.append('no helper pod: how a job ended is known only while the cluster keeps it (ttlSecondsAfterFinished)')
    if p['backup.kind'] == 'none': note.append('no backup (backup.kind): the project exists only on this disk')
    elif not p['backup.place']: bad.append('backup.place is empty')
    seen = [a['size'] for a in util.load(p.q('facts.json'), {}).values() if a.get('size')]
    if seen and abs(seen[-1] / p['context.size'] - 1) > .1: note.append(f"Claude Code has summarized at {seen[-1]} tokens; context.size is {p['context.size']}")
    if (util.age(p.q('alive')) or 1e9) > 1200: bad.append('the loop is not running: agraph start')
    return int(bool(bad)), '\n'.join([f"{p['project.name']}: " + (f'{len(bad)} points' if bad else 'everything is there')] + ['MISSING ' + b for b in bad] + ['note    ' + n for n in note])
