"""An invented project about bread, with invented conversations of agents, so that agraph can be tried and tested without Claude Code.
Everything here is made up. The conversations have the form in which Claude Code writes them; they lie in the example's own folder, not in ~/.claude."""
import json, os, re, shutil, subprocess, sys, time
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SESSION = '00000000-0000-4000-8000-000000000001'
def aid(n): return 'a' + f'{n:016x}'
OPS, DIR1, DIR2, PROOF, CRUST, WRITER, PAGE, OLD, HELPER = (aid(n) for n in range(1, 10))
def iso(t): return time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime(t))


class Example:
    def __init__(self, folder, session=SESSION):
        self.root = os.path.realpath(folder); self.session = session; self.claude = os.path.join(self.root, 'claude_home')
        self.talks = os.path.join(self.claude, 'projects', re.sub(r'[^A-Za-z0-9]', '-', self.root))

    def agraph(self, *a, data=None, ok=None):
        r = subprocess.run([sys.executable, os.path.join(REPO, 'agraph'), '--project', self.root, *a], input=data, capture_output=True, text=True, cwd=self.root)
        if ok is not None and r.returncode != ok: raise AssertionError(f'agraph {" ".join(a)}: code {r.returncode}\n{r.stdout}{r.stderr}')
        return r.stdout + r.stderr

    def background(self, *a): return subprocess.Popen([sys.executable, os.path.join(REPO, 'agraph'), '--project', self.root, *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def write(self, f, text, mtime=None):
        f = os.path.join(self.root, f); os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'w') as h: h.write(text)
        if mtime: os.utime(f, (mtime, mtime))

    def read(self, f):
        f = os.path.join(self.root, f)
        return open(f).read() if os.path.exists(f) else ''

    def paper(self, folder='p1'):
        """The draft of the first paper, invented as well (example/paper)"""
        shutil.copytree(os.path.join(REPO, 'example', 'paper'), os.path.join(self.root, folder), dirs_exist_ok=True)

    # ---- conversations
    def file(self, i): return os.path.join(self.talks, self.session + '.jsonl') if i == 'main' else os.path.join(self.talks, self.session, 'subagents', f'agent-{i}.jsonl')

    def say(self, i, *entries, silent=0):
        """Adds entries to a conversation; silent: minutes since the last one"""
        f = self.file(i); os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'a') as h: h.write(''.join(json.dumps(e) + '\n' for e in entries))
        t = time.time() - 60 * silent; os.utime(f, (t, t))

    def begin(self, i, name, order, parent=None, ago=60):
        self.say(i, dict(type='user', isSidechain=True, timestamp=iso(time.time() - 60 * ago), message=dict(role='user', content=order)))
        self.write(os.path.relpath(self.file(i)[:-6] + '.meta.json', self.root), json.dumps(dict(description=name, agentType='general-purpose', **({'parentAgentId': parent} if parent else {}))))


def turn(full=20, tool=None, input=None, side=True, ago=0, end=False, text='', size=370000):
    """An answer of an agent; full: per cent of its context"""
    c = ([dict(type='text', text=text)] if text else []) + ([dict(type='tool_use', id='t1', name=tool, input=input or {})] if tool else [])
    return dict(type='assistant', isSidechain=side, timestamp=iso(time.time() - 60 * ago), message=dict(role='assistant', stop_reason='end_turn' if end else 'tool_use', content=c, usage=dict(input_tokens=10, cache_read_input_tokens=round(full / 100 * size) - 20, output_tokens=10)))
def message(to, text, **k): return turn(tool='SendMessage', input=dict(to=to, message=text), **k)
def limit(resets, ago=0): return dict(type='assistant', isSidechain=True, timestamp=iso(time.time() - 60 * ago), isApiErrorMessage=True, error='rate_limit', apiError='usage_limit_reached', apiErrorParams=dict(rate_limit_info=dict(status='rejected', resetsAt=resets)), message=dict(role='assistant', stop_reason='stop_sequence', content=[dict(type='text', text='limit')]))
def interrupted(): return dict(type='user', isSidechain=True, timestamp=iso(time.time()), message=dict(role='user', content=[dict(type='text', text='[Request interrupted by user]')]))
def user(text='go on', side=True): return dict(type='user', isSidechain=side, timestamp=iso(time.time()), message=dict(role='user', content=text))


NOTES = '# {0}\n## Task\n{1}\n## State\n{2}\n## Next\n{3}\n## Closed\nThe loaves kept back for the test.\n## Results\n{4}\n'
BAKE = '''"""Invented measurement: height of a loaf against the time the dough rests."""
import json, os, random, sys, time
name, seed = sys.argv[1], int(sys.argv[2]); random.seed(seed); time.sleep(float(sys.argv[3]) if len(sys.argv) > 3 else 1)
rows = [dict(hours=h, height=round(6 + 5 * h / (1 + h) - 0.25 * max(0, h - 4) + random.gauss(0, .15), 2)) for h in range(9)]
os.makedirs(f'experiments/results/{name}', exist_ok=True); json.dump(rows, open(f'experiments/results/{name}/heights_{seed}.json', 'w')); print('best', max(rows, key=lambda r: r['height']))
'''


SHORT_RESULT = """# Short rests
Mean height of 6 loaves at each resting time, two ovens.

| hours of rest | height (cm) |
|---|---|
| 0 | 6.0 |
| 1 | 8.5 |
| 2 | 9.3 |
| 3 | 9.7 |

- FAILED: "the growth does not slow down": the first hour adds 2.5 cm, the last one only 0.4 cm.
- Held: no loaf shrinks.
"""
SHORT = """title: Loaf height after short rests
paper: P1
order: 1
question: How much does a loaf grow in the first three hours of rest?
why: Recipes ask for very different resting times. The paper needs to know first whether resting changes the height at all.
experiment: We baked 24 loaves from the same dough in two ovens, six after each of four resting times. The height was measured one hour after baking.
result: Loaves that had rested for 3 hours were 9.7 cm high, those without rest 6.0 cm. Most of the growth came in the first hour (2.5 cm). The third hour added only 0.4 cm, although we had predicted that the growth would not slow down.
conclusion: Resting makes a loaf higher, but each further hour helps less. Whether a loaf falls again after a long rest is not shown by these data.
figure: heights.svg | Mean height of six loaves against the hours of rest. The curve flattens after the first hour.
table: hours of rest | height (cm)
row: 0 | 6.0
row: 1 | 8.5
row: 2 | 9.3
row: 3 | 9.7
failed: The growth does not slow down. The last hour added 0.4 cm, the first one 2.5 cm.
held: No loaf shrinks.
limits: One kind of flour and one kitchen temperature.
agent: Resting time
"""
LONG = """title: Loaf height after long rests
paper: P1
order: 2
question: Does a loaf fall when the dough rests too long?
why: If a loaf falls again, there is a best resting time, and the paper can name it.
experiment: Loaves rest for up to 8 hours before baking, in two ovens. The heights after 4 and after 8 hours are compared in each oven.
predicts: The height after 8 hours is below the height after 4 hours in both ovens.
plans: PLAN_rest_long
jobs: rest-long-*
agent: Resting time
"""
OVEN = """title: Crust at different oven heats
paper: P2
order: 1
question: How does the thickness of the crust depend on the heat of the oven?
why: Bakers choose the heat by habit. The paper asks how much of the crust this choice explains.
experiment: Three loaves are baked at each of five heats between 180 and 250 degrees, and the crust is measured in the middle of the loaf.
predicts: The crust at 250 degrees is at least twice as thick as the crust at 180 degrees.
plans: PLAN_oven
agent: Oven heat
"""
BACKGROUND = "Dough rises while it rests, because yeast makes gas. The baked loaf is higher when more gas stays in the dough. This paper asks how long dough should rest, and tests it by baking loaves from the same dough after different times.\n"
TERMS = "# Terms explained on the pages\ndough | flour, water, yeast and salt, mixed and not yet baked\nresting time; resting times | the hours between mixing the dough and baking it\n"


def plot(heights):
    """A small drawing of the heights, without any package"""
    X = [90 + 150 * i for i in range(len(heights))]; Y = [330 - 28 * h for h in heights]; text = lambda x, y, s, more='': f'<text x="{x}" y="{y}" text-anchor="middle" {more}>{s}</text>'
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" viewBox="0 0 640 400" font-family="sans-serif" font-size="16"><rect width="640" height="400" fill="#fff"/><path d="M60 30V330H600" fill="none" stroke="#111"/>' + ''.join(f'<path d="M55 {330 - 28 * h}H60" stroke="#111"/>' + text(40, 335 - 28 * h, h) for h in (0, 2, 4, 6, 8, 10))
        + f'<polyline points="{" ".join(f"{x},{y:.0f}" for x, y in zip(X, Y))}" fill="none" stroke="#0b4f8a" stroke-width="2"/>' + ''.join(f'<circle cx="{x}" cy="{y:.0f}" r="5" fill="#0b4f8a"/>' + text(x, 352, i) for i, (x, y) in enumerate(zip(X, Y))) + text(330, 385, 'hours of rest') + text(18, 180, 'height of the loaf (cm)', 'transform="rotate(-90 18 180)"') + '</svg>\n')


def build(folder, jobs='local', session=SESSION):
    """The project in the middle of its work: two papers, seven agents, one of them replaced before, helpers, jobs, a scored study with a failed prediction."""
    x = Example(folder, session)
    r = subprocess.run([sys.executable, os.path.join(REPO, 'agraph'), 'init', x.root, '--name', 'bread', '--paper', 'P1:Rising of dough:how long dough should rest', '--paper', 'P2:Crust:oven heat and crust', '--jobs', jobs, '--program', 'claude_code', '--no-hooks'], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode: raise AssertionError(r.stdout + r.stderr)
    x.write('agraph.toml', x.read('agraph.toml').replace('[context]\n', '[programs.claude_code]\nhome = "claude_home"\n\n[context]\n'))
    subprocess.run(['git', '-C', x.root, 'config', 'user.name', 'example']); subprocess.run(['git', '-C', x.root, 'config', 'user.email', 'example@example.org']); x.write('.gitignore', x.read('.gitignore') + 'claude_home/\n')
    x.say('main', user('Which resting time gives the highest loaf?', side=False), turn(35, 'Bash', side=False)); x.agraph('main', session, ok=0)
    for i, name, order, parent, ago in ((OPS, 'Operations', 'You are the operations agent of a project about bread.', None, 600), (DIR1, 'Director, rising of dough', 'You are the director of the paper about the rising of dough.', None, 590), (DIR2, 'Director, crust', 'You are the director of the paper about crust.', None, 580), (PAGE, 'Page', 'You upload the pages.', None, 570),
            (OLD, 'Resting time', 'You measure how the height of a loaf depends on the resting time.', DIR1, 560), (PROOF, 'Resting time', 'You measure how the height of a loaf depends on the resting time.', DIR1, 200), (CRUST, 'Oven heat', 'You measure how thick the crust gets at different oven heats.', DIR2, 300), (WRITER, 'Writer, rising of dough', 'You take draft 2 through one round.', DIR1, 90), (HELPER, 'Text of draft 2', 'You write draft 2 of the paper about the rising of dough.', WRITER, 40)): x.begin(i, name, order, parent, ago)
    x.say(OLD, turn(64, 'Edit', dict(file_path=x.root + '/agents/resting.md'), ago=210), turn(66, 'SubagentHandback', dict(message='HANDOVER'), ago=205), silent=205)
    x.write('agents/pipeline.json', json.dumps([dict(step='REST-SCORE', needs=['experiments/results/rest_long/heights_2.json'], done='experiments/results/rest_long/SUMMARY.md', say='Rising of dough: the long rests are measured. Resting time: score them once as the plan written beforehand says'), dict(step='CRUST-PLAN', needs=['experiments/results/oven/SUMMARY.md'], done='agents/done/CRUST-PLAN', say='Crust: the oven is measured. Director: decide on the glaze')], indent=1))
    for name, i, plain, does, f in (('Operations (all)', OPS, 'Keeps agents, jobs, notes and pages running', 'alerts, successors, jobs', 'operations'), ('Director (P1)', DIR1, 'Judges the results on rising and decides what to bake and write', 'directs Resting time and the writer', 'director_p1'), ('Director (P2)', DIR2, 'Judges the results on crust and decides what to bake and write', 'directs Oven heat', 'director_p2'),
            ('Resting time (P1)', PROOF, 'Measures how high a loaf gets after different rests', 'heights after 0 to 8 hours, two ovens', 'resting'), ('Writer (P1)', WRITER, 'Takes draft 2 through writing, checks and reviews', 'draft 2', 'writer_p1'), ('Oven heat (P2)', CRUST, 'Measures the crust at different oven heats', 'five heats, three loaves each', 'oven'), ('Page (all)', PAGE, 'Puts these pages on the web', 'uploads', 'page')):
        x.agraph('agent', 'add', name, OLD if i == PROOF else i, '--plain', plain, '--does', does, '--file', f'agents/{f}.md', ok=0); x.write(f'agents/{f}.md', NOTES.format(name, does, f'{iso(time.time())[:16]}Z: at work.', '1. Go on with the plan.', 'None yet.'))
    x.agraph('checks'); x.agraph('draw'); x.agraph('agent', 'replace', 'Resting time (P1)', PROOF, ok=0)          # a handover that has been done
    x.write('agents/resting.md', NOTES.format('Resting time', 'How does the height of a loaf depend on the hours the dough rests? Plan: experiments/plans/PLAN_rest_long.md', 'Short rests are scored. Long rests: rest-long-1 and rest-long-2.', '1. When both jobs have ended: score them once as the plan written beforehand says.', 'FAILED: the height does not grow without end; it falls after about 4 hours (rest_short/SUMMARY.md).'))
    x.write('experiments/plans/PLAN_rest_long.md', '# Long rests\nQuestion: does a loaf fall when the dough rests too long?\nPrediction, stored before baking: the height after 8 hours is below the height after 4 hours in both ovens. Failure: it is not in one of them.\n')
    x.write('experiments/results/rest_short/SUMMARY.md', SHORT_RESULT); x.write('experiments/results/rest_short/SUMMARY.study.md', SHORT); x.write('experiments/results/rest_short/heights.svg', plot([6.0, 8.5, 9.3, 9.7]))
    x.write('experiments/plans/PLAN_rest_long.study.md', LONG); x.write('experiments/plans/PLAN_oven.md', '# Oven heat\nQuestion: how does the crust depend on the heat of the oven?\nPrediction, stored before baking: the crust at 250 degrees is at least twice as thick as at 180 degrees.\n'); x.write('experiments/plans/PLAN_oven.study.md', OVEN)
    x.write('notes/background_p1.md', BACKGROUND); x.write('notes/TERMS.md', TERMS)
    x.write('STATE.md', x.read('STATE.md') + '- Short rests (rest_short/SUMMARY.md): 6.0 to 9.7 cm in 3 hours. FAILED: the growth does slow down.\n'); x.agraph('entered', 'experiments/results/rest_short/SUMMARY.md', ok=0)
    x.write('code/bake.py', BAKE)
    if jobs == 'local': x.write('queue/2_resting.txt', '# agents/resting.md\n# loaves after long rests, first oven\njob rest-long-1 cpu=1 mem=1 : python3 code/bake.py rest_long 1 1\n# second oven\n# after rest-long-1\njob rest-long-2 cpu=1 mem=1 : python3 code/bake.py rest_long 2 1\n')
    # what they are doing now
    x.say(OPS, message(PROOF, 'Your notes are complete, thank you.', ago=30), turn(31, end=True)); x.say(PAGE, turn(12, end=True))
    x.say(DIR1, message(PROOF, 'Bake the long rests next. The claim needs to know whether a loaf falls again.', ago=150), message('main', 'The claim changes: resting helps only up to a point.', ago=100), message(DIR2, 'We both need the second oven on Thursday.', ago=80), turn(48, 'Read'))
    x.say(DIR2, message(CRUST, 'Three loaves for each heat are enough for the first look.', ago=120), turn(27, 'Read')); x.say(PROOF, message(DIR1, 'Short rests are scored: one prediction failed, the growth slows down.', ago=160), turn(41, end=True)); x.say(CRUST, turn(22, 'Bash')); x.say(WRITER, turn(18, end=True)); x.say(HELPER, turn(25, 'Edit'))
    for f in os.listdir(os.path.join(x.root, 'agents')):          # everybody has just written its notes
        if f.endswith('.md'): os.utime(os.path.join(x.root, 'agents', f))
    return x


RESTARTER = aid(20)
def restarter(x):
    """The same project with a Restarter, the agent that starts the successors of all others"""
    x.begin(RESTARTER, 'Restarter', 'You start the next agent when one hands over or stops.', None, 100); x.say(RESTARTER, turn(9, end=True)); x.agraph('agent', 'add', 'Restarter (all)', RESTARTER, '--plain', 'Starts the next agent when one hands over or stops', '--file', 'agents/restarter.md', ok=0)
    x.write('agents/restarter.md', NOTES.format('Restarter\nNow: Waits for an agent that is ready or has stopped.', 'agraph role restarter', 'Resting time was replaced; nobody else is due.', '1. Start `agraph wait restart` again.', 'None')); return x
