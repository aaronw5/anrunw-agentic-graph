"""The interface between agraph and the program an agent runs in. Everything else in this repository knows nothing of any program.

An adapter is a file adapters/<name>.py (or a .py file of the project, named by its path) with a class Adapter(Base). agraph.toml names the adapters a project uses:
    [programs]
    use = ["claude_code"]          # the first one is the program of the main session; "files" is always added
    [programs.claude_code]         # settings of that adapter: self.c
Several may be used at once: each agent belongs to the adapter that knows its id.

What an adapter answers. All of it is optional: what it does not know stays None and is shown as unknown, never as 0.
    agents()              {id: fact(...)}: every agent of this project the program knows, at work or ended
    main()                fact(...) of the main session, or None
    background(names)     background commands of the agents that are alive: [dict(id, age in seconds, jobs named in it)], or None if they cannot be seen
    notify(id, text)        gives an existing agent a message and lets it go on: (True, what was done) or (False, how somebody else can do it)
    start(name, prompt)   starts an agent: (id, what was done) or (None, how somebody else can do it)
    here()                (id of the session, id of the agent) this command was started from, as far as the environment says so
    hooks                 events of the program that call agraph (jsonhooks.py); None if there are none
    filled(id)            what has filled the context of an agent: dict(tokens, kinds {kind: characters}, files {file: [characters, times read]}), or None
    check()               (what is missing, notes) for "agraph check"
    words                 how this program does what the role texts ask for; keys: WORDS below
    env                   environment variables by which here() recognises the program; an agent started by a script does not inherit those of others
The guide with an example: docs/ADAPTERS.md. The smallest complete adapter: files.py."""
import importlib, importlib.util, os, re

ID = r'[A-Za-z0-9][\w-]{2,}'          # what an id looks like in the table; each adapter has its own, stricter form
WORDS = dict(
    start='Start it with the means of your program and give it the prompt.',
    message='`agraph tell "<name>" "<text>"`',
    stop='Stop it with the means of your program.',
    background='Run the command and wait for its end.',
    compact='When your program has shortened the conversation, read your notes file again.')


def fact(**k):
    """What is known of one agent. None = the program does not say."""
    f = dict(
        name='agent',       # its title when it was started
        parent='main',      # id of the agent that started it
        born=None,          # start, seconds since 1970
        seen=None,          # last sign of life
        order='',           # first text it was given
        last='',            # 'open' in the middle of a turn, 'end' turn ended, 'limit' stopped by a usage limit, 'interrupted' by the user, 'error', '' unknown
        limit=None,         # when the limit stopped it
        resets=None,        # when the limit ends
        final=False,       # it has sent its final report: its work as this agent is over
        full=None,          # per cent of the context that is used
        summaries=None,     # how often the program has shortened its conversation
        level=None,         # 1 = started by the main session, 2 = by one of those, ...
        words=None,         # main session: last messages of the user, dict(time, text); None if the program does not show them
        sent=[],            # last messages: dict(to, time, text)
        to=[],              # ids of all it has written to
        tasks=[],           # ids of background commands it started
        kept={})            # notes files it wrote: {path: how often}
    unknown = set(k) - set(f)
    if unknown: raise TypeError(f'fact() has no {", ".join(sorted(unknown))}')
    f.update(k); return f


class Base:
    name = ''; title = ''          # name of the file; name for people
    ids = ID                       # form of the ids of this program
    can_notify = False               # True: notify() works from a script, so the loop may use it
    can_start = False              # True: start() works from a script
    deepest = None                 # level on which an agent can start no other agent
    knows = ()                     # for people: which of 'context', 'parents', 'limit', 'messages', 'background commands' it can see
    hooks = None
    words = {}
    env = ()
    skills = ''                    # folder below the one it is started in where the program looks for skills (<name>/SKILL.md), if it does
    reads = False                  # True: the program shows AGENTS.md to its agents by itself

    seen = None          # what the last look found; every new look sets it back to None (agent_list.py)

    def __init__(self, p): self.p = p; self.c = p['programs'].get(self.name, {})
    def agents(self): return {}
    def main(self): return None
    def background(self, names): return None
    def notify(self, i, text): return False, self.word('message')
    def start(self, name, prompt): return None, self.word('start')
    def here(self): return None, None
    def filled(self, i): return None
    def check(self): return [], []
    def word(self, k): return self.words.get(k) or WORDS[k]


def load(p, name):
    if name.endswith('.py'):
        s = importlib.util.spec_from_file_location('agraph_adapter_' + re.sub(r'\W', '_', name), p.at(name)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    else:
        if name not in names(): raise ValueError(f'no adapter "{name}"; there are: {", ".join(names())}')
        m = importlib.import_module('agraph.adapters.' + name)
    return m.Adapter(p)


def names(): return sorted(f[:-3] for f in os.listdir(os.path.dirname(__file__)) if f.endswith('.py') and f not in ('__init__.py', 'jsonhooks.py'))


def used(p):
    if not getattr(p, '_adapters', None): p._adapters = [load(p, n) for n in dict.fromkeys(list(p['programs.use']) + ['files'])]
    return p._adapters


def first(p): return used(p)[0]


def of(p, i):
    """The adapter an id belongs to: "files" if the agent reports itself, else the first one whose ids look like it."""
    A = used(p); return A[-1] if A[-1].has(i) else next((a for a in A if re.fullmatch(a.ids, i)), A[-1])


def target(p, i):
    """(adapter, id for its notify()) of an agent or of 'main'"""
    if i != 'main': return of(p, i), i
    a = first(p)
    if a.name == 'files' or used(p)[-1].has('main'): return used(p)[-1], 'main'          # it reports itself
    ids = p.main_ids(a.name); return a, ids[-1] if ids else 'main'


def me(p):
    """Who runs this command, as far as the environment says so: 'main', the id of an agent, or None"""
    for a in reversed(used(p)):
        i = a.here()[1]
        if i: return 'main' if i == 'main' or i in p.main_ids(a.name) else i
    return None


def mine(p):
    """The adapter of the program this command was started from; without a sign of it, that of the main session"""
    return next((a for a in reversed(used(p)) if any(a.here())), None) or first(p)


def who(p, name):
    """'main', or the id behind a name, an id or a notes file; None if there is no such agent"""
    if name.lower() in ('main', 'main session', p['files.main'].lower()) or name in p.main_ids(): return 'main'
    r = p.named(name); return r['id'] if r else name if any(name in a.agents() for a in used(p)) else None


def environment(p, **more):
    """For an agent that a script starts"""
    drop = {k for n in names() for k in importlib.import_module('agraph.adapters.' + n).Adapter.env}; return {**{k: v for k, v in os.environ.items() if k not in drop}, **more}


def around():
    """Name of the adapter whose program this command runs in, before there is a project; None without a sign"""
    return next((n for n in names() if n != 'files' and any(os.environ.get(k) for k in importlib.import_module('agraph.adapters.' + n).Adapter.env)), None)
