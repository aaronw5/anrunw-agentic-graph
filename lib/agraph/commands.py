"""Commands that no agent may run: [forbidden] in agraph.toml. A program whose hooks can refuse a command asks here before it runs; for all others it is a rule in the rules file.
"agraph allowed <command>" says whether a command is allowed (exit 1 = no); an agent whose program has no hooks asks this first when it is in doubt.
Text that only mentions such a command (heredocs, search patterns, commit messages) is not touched. An error in here lets the command pass."""
import re
from . import util
START = r'(?:^|[;&|({`\n]|\$\(|\b(?:then|do|else|time|exec|nohup|env|xargs|sudo)\b)\s*(?:\w+=\S*\s+)*'          # where a command can begin


def bare(c): return re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2(?=\n|$)", '\n', c, flags=re.S).replace('\\\n', ' ')          # bodies of heredocs are data
def hide(c): return re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", lambda m: 'Q' * len(m.group()), c)          # quoted text, same length


def reason(p, cmd, cwd=None):
    """Why this command is refused, or ''"""
    g = p['forbidden']; c = bare(cmd); h = hide(c)
    if any(re.search(x, c) for x in g['allow']): return ''
    if g['cluster_delete']:
        k = re.escape(p['jobs.kubernetes.kubectl'].split('/')[-1])
        for m in re.finditer(START + rf'(?:\S*/)?{k}\b[^;&|\n]*', h):
            part, full = h[m.start():m.end()], c[m.start():m.end()]
            if re.search(r'\sexec\s', part):
                if re.search(r'(?:\s|[\'";&|(/])(?:rm|rmdir|unlink|shred|truncate)\s|\s-delete\b|shutil\.rmtree|os\.(?:remove|unlink|rmdir)', full.split('--', 1)[-1] if '--' in full else full): return 'deleting files in the cluster'
            elif re.search(r'\s(?:delete|drain|cordon|taint)(?:\s|$)', part): return 'deleting or closing something in the cluster'
    if g['push'] and re.search(START + r'git\b[^;&|\n]*\spush\b', h): return 'a push'
    for r in g['refuse']:
        if re.search(START + r'(?:\S*/)?(?:' + r['command'] + ')', h): return r.get('why') or 'forbidden in agraph.toml'
    return ''


def words(p):
    """A coarse filter for hook.sh: only a command with one of these words is looked at with Python."""
    g = p['forbidden']; W = (['push'] if g['push'] else []) + (['delete|drain|cordon|taint|exec'] if g['cluster_delete'] else []) + ([] if not g['refuse'] else ['.'])
    util.write(p.q('forbidden.words'), '|'.join(W) + '\n' if W else '')


def said(p): return [t for t, on in (('git push', p['forbidden.push']), ('deleting or closing anything in the cluster', p['forbidden.cluster_delete'])) if on] + [r.get('why') or r['command'] for r in p['forbidden.refuse']]


def found(p):
    """What could not be refused is found afterwards: a remote branch that has moved since the last look."""
    if not p['forbidden.push']: return {}
    rc, o, _ = util.sh(['git', '-C', p.root, 'for-each-ref', '--format=%(refname:short) %(objectname:short)', 'refs/remotes'])
    f = p.q('remotes.json'); new = dict(l.split() for l in o.splitlines() if len(l.split()) == 2) if rc == 0 else {}; old = util.load(f, None); known = new if old is None else {k: old.get(k) for k in new}
    if old is None: util.save(f, new)
    return {f'PUSH {k}': (f'PUSH {k} is now {v}, it was {known[k] or "not there"}: somebody has pushed or fetched, although a push is forbidden; if it was the user: agraph allowed --accept', 'both') for k, v in new.items() if known[k] != v}


def accept(p): p and util.write(p.q('remotes.json'), ''); return 0, 'the present state of the remote branches is taken as right'
