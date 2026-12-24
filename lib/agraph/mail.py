"""Messages between agents of any program: queue/mail/<id>/<time>.json until they are read, then queue/mail/<id>/read/.
An agent gets its messages at the end of its "agraph wait", beside its next tool result (where its program has hooks), with "agraph report" and with "agraph inbox".
If a script can reach its program, the loop notifies it with the message as soon as it is not at work."""
import glob, json, os, time
from . import adapters, util


def folder(p, i): return p.q('mail', i)
def waiting(p, i): return sorted(glob.glob(glob.escape(folder(p, i)) + '/*.json'))


def all(p):
    out = []
    for l in util.read(p.q('messages.jsonl')).splitlines()[-400:]:
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


def tell(p, to, text, sender):
    """-> how it will be delivered"""
    from .agents import waits
    m = {'to': to, 'from': sender, 'time': time.time(), 'text': text}; util.append(p.q('messages.jsonl'), json.dumps(m) + '\n'); util.save(os.path.join(folder(p, to), f"{time.time_ns()}.json"), m)
    if any(w.get('id') == to for w in waits(p) if w['pid'] != 'loop'): return 'delivered: it ends the wait of the agent'
    a, _ = adapters.target(p, to)
    if a.can_notify: return 'in its mailbox: the loop notifies it with the message at its next turn, unless it is at work; then it comes when that turn has ended'
    return 'in its mailbox: it reads it at the end of its next wait, with its next agraph report or inbox' + (', or beside its next tool result' if a.hooks else '')


def text(p, files): return '\n'.join(f"Message from {name(p, m['from'])} ({util.utc(m['time'])}): {m['text']}" for m in (util.load(f, None) for f in files) if m)


def read(p, i, files):
    for f in files: to = os.path.join(folder(p, i), 'read', os.path.basename(f)); os.makedirs(os.path.dirname(to), exist_ok=True); os.replace(f, to)


def take(p, i): L = waiting(p, i); t = text(p, L); read(p, i, L); return t          # the unread messages as one text; they count as read
def name(p, i): return 'the main session' if i == 'main' else next((r['name'] for r in p.table() if r['id'] == i), i)
