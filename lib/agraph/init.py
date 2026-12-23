"""agraph init <folder>: a new project. Only adds what is not there; an existing file is never changed, so it can be run again."""
import os, re, shutil, sys
from . import util
from .config import NAME, REPO, Project
T = os.path.join(REPO, 'templates')


def toml(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def main(a):
    from .cli import filled, flag, option
    name = option(a, '--name'); papers = option(a, '--paper', many=True); kind = option(a, '--jobs'); session = option(a, '--session-folder'); nogit = flag(a, '--no-git'); agreed = flag(a, '--agreed'); nohooks = flag(a, '--no-hooks')
    if len(a) != 1 or a[0].startswith('-'): return 1, 'usage: agraph init <folder> [--name N] [--paper KEY:Title[:subject]] ... [--jobs none|local|kubernetes] [--session-folder F] [--no-git] [--no-hooks]'
    if kind not in (None, 'none', 'local', 'kubernetes'): return 1, '--jobs is none, local or kubernetes'
    root = os.path.realpath(os.path.expanduser(a[0])); os.makedirs(root, exist_ok=True); made = []; f = os.path.join(root, NAME)
    if not os.path.exists(f):
        ask = sys.stdin.isatty()
        def q(text, d): return (input(f'{text} [{d}]: ').strip() or d) if ask else d
        name = name or q('Name of the project', os.path.basename(root))
        if not papers: papers = [f'P{i + 1}:{t.strip()}' for i, t in enumerate(q('Titles of the papers, with ; between them', 'Paper 1').split(';')) if t.strip()]
        kind = kind or q('Jobs: none, local or kubernetes', 'none')
        t = util.read(os.path.join(T, NAME)).replace('{{name}}', toml(name)).replace('{{kind}}', toml(kind)).replace('{{session}}', toml(session or '.'))
        for x in papers:
            k, _, r = x.partition(':'); title, _, subject = r.partition(':'); d = re.sub(r'[^a-z0-9]+', '', k.lower())
            t += f'\n[[paper]]\nkey = {toml(k)}\ntitle = {toml(title or k)}\nsubject = {toml(subject)}\ndraft = "{d}/main.pdf"\npage = "pages/{d}/index.html"\n'
        util.write(f, t); made.append(NAME)
    p = Project(root)
    for k in p['folders']:
        if not os.path.isdir(p.folder(k)): os.makedirs(p.folder(k)); made.append(p['folders.' + k] + '/')
    for k, t in (('state', 'STATE.md'), ('ledger', 'LEDGER.md'), ('rules', 'RULES.md'), ('agents', 'AGENT_TABLE.md'), ('main', 'main_session.md'), ('pages', 'PAGES.md')):
        if not os.path.exists(p.file(k)): util.write(p.file(k), filled(p, util.read(os.path.join(T, t))).replace('{{now}}', util.utc())); made.append(p['files.' + k])
    f = p.folder('restart', 'README.md')
    if not os.path.exists(f): util.write(f, filled(p, util.read(os.path.join(T, 'RESTART_README.md')))); made.append(p.rel(f))
    for k, t in (('pipeline', '[]\n'), ('entered', '{}\n')):
        if not os.path.exists(p.file(k)): util.write(p.file(k), t); made.append(p['files.' + k])
    if p['jobs.kind'] == 'kubernetes':
        for k in ('manifest', 'shell_manifest'):
            to = p.at(p['jobs.kubernetes'][k])
            if not os.path.exists(to): os.makedirs(os.path.dirname(to), exist_ok=True); shutil.copyfile(os.path.join(T, 'cluster', 'job.yaml' if k == 'manifest' else 'shell.yaml'), to); made.append(p['jobs.kubernetes'][k])
    w = p.at('agraph')
    if not os.path.exists(w): util.write(w, f'#!/bin/sh\n# the shell of this project: ./agraph help\nexec python3 "{os.path.join(REPO, "agraph")}" --project "$(cd "$(dirname "$0")" && pwd)" "$@"\n'); os.chmod(w, 0o755); made.append('agraph')
    if p['git.on'] and not nogit:
        if not os.path.exists(p.at('.gitignore')): util.write(p.at('.gitignore'), f"{p['folders.queue']}/\n__pycache__/\n.DS_Store\n"); made.append('.gitignore')
        if not os.path.isdir(p.at('.git')): util.sh(['git', 'init', '-q', '-b', 'main', root]); made.append('.git/')
    util.append(p.q('log.txt'), f'{util.utc()} set up: {" ".join(made) or "nothing new"}\n')
    from . import loop, notes
    E = []; loop.draw(p, E.append)
    text = [f"{p['project.name']} in {root}", 'made: ' + (', '.join(made) or 'nothing, all was there')] + E
    if not nohooks:
        from . import hooks
        text.append('hooks: ' + hooks.install(p, agreed)[1])
    text += ['Next: 1. start Claude Code in ' + p.session_folder() + '; 2. there: ./agraph main <session id>; 3. ./agraph start; 4. ./agraph check; 5. ./agraph role main']
    return 0, '\n'.join(text)
