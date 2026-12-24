"""All agents of the project, whatever program they run in: what the adapters know, and the messages sent with "agraph tell"."""
import time
from . import adapters, mail


class AgentList:
    """facts: id or 'main' -> fact (adapters/__init__.py); by: id -> its adapter"""
    def __init__(self, p):
        self.p = p; self.facts, self.by = {}, {}; A = adapters.used(p)
        for a in A: a.seen = None          # look anew: the loop keeps its adapters for days
        for a in A:
            for i, f in a.agents().items():
                if i not in self.facts or a.name == 'files': self.facts[i] = f; self.by[i] = a          # what an agent says itself comes after what was seen, and wins
        seen = [(f, a) for a in A for f in [a.main()] if f]
        if seen: self.facts['main'], self.by['main'] = next(((f, a) for f, a in seen if a is A[0]), seen[-1])
        for m in mail.all(p):
            f = self.facts.get(m['from'])
            if f: f['sent'] = sorted(f['sent'] + [dict(to=m['to'], time=m['time'], text=m['text'])], key=lambda x: x['time'])[-8:]; f['to'] = f['to'] + [m['to']] * (m['to'] not in f['to'])

    def agents(self): return [i for i in self.facts if i != 'main']
    def parent(self, i): return (self.facts.get(i) or {}).get('parent') or 'main'
    def told(self, i): return (self.facts.get(i) or {}).get('name') or 'agent'
    def seen(self, i): return (self.facts.get(i) or {}).get('seen')
    def silent(self, i): t = self.seen(i); return max(0, time.time() - t) if t else None

    def above(self, i):
        """who started it, who started that one, ... without the main session"""
        out = []; q = self.parent(i)
        while q != 'main' and q not in out: out.append(q); q = self.parent(q)
        return out

    def background(self, names):
        """-> (background commands that are alive, with their agent; programs in which they cannot be seen)"""
        out, blind = [], set()
        for a in adapters.used(self.p):
            L = a.background(names)
            if L is None: blind.add(a.name); continue
            owner = {t: i for i, f in self.facts.items() if self.by[i] is a for t in f['tasks']}
            out += [dict(x, agent=owner.get(x['id'])) for x in L]
        return out, blind
