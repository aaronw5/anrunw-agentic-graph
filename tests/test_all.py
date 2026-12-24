"""python3 -m unittest discover tests     The example project from an empty folder to the pages; every alert raised once and solved once; pause and resume; no jobs, local jobs,
a cluster that is only a script; hooks; handover; usage limit; commits and backup; two projects side by side. Uses temporary folders, no Claude Code, no network."""
import json, os, re, subprocess, sys, tempfile, time, unittest
from unittest import mock
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.join(R, 'tests'), os.path.join(R, 'example'), os.path.join(R, 'lib')]
import nothing_real
import project as E
from agraph import adapters, agents, alerts, clean, agent_list, graph, handover, jobqueue, jobs, loop, steps, studies, util, wait, web
from agraph.adapters import claude_code
from agraph.config import Project
OPEN = []


def fresh(kind='local', **k):
    d = tempfile.TemporaryDirectory(prefix='agraph_test_', ignore_cleanup_errors=True); OPEN.append(d); return E.build(os.path.join(d.name, 'bread'), kind, **k)
def tearDownModule():
    for d in OPEN: d.cleanup()
def when(minutes): return time.time() + 60 * minutes


class Base(unittest.TestCase):
    def setUp(self): self.W = []; self.addCleanup(self.stop)
    def stop(self):
        for w in self.W:
            if w.poll() is None: w.kill()
            if not w.stdout.closed: w.communicate()
    def project(self, kind='local', **k): self.x = fresh(kind, **k); self.p = Project(self.x.root); return self.x, self.p
    def wait(self, *a):
        w = self.x.background('wait', *a); self.W.append(w); end = time.time() + 15; n = a[0] if a[0] in ('ops', 'main', 'restart', 'page') else str(w.pid)
        while not os.path.exists(self.p.q('waits', n + '.json')) and time.time() < end and w.poll() is None: time.sleep(.1)
        return w
    def check(self, now=None): bad = loop.collect(self.p, now); alerts.update(self.p, bad, now); return bad
    def has(self, bad, key): self.assertTrue(any(k.startswith(key) for k in bad), f'{key} is not in {sorted(bad)}')
    def hasnot(self, bad, key): self.assertFalse(any(k.startswith(key) for k in bad), f'{key} is in {sorted(bad)}')
    def said(self): return self.x.read('queue/alerts.txt') + self.x.read('queue/alerts_main.txt')
    def solved(self, key, make, repair):
        """The problem is not there; it comes and is said; it is repaired, and the log says SOLVED."""
        self.hasnot(self.check(), key); make(); self.has(self.check(), key); self.check(time.time() + 1); self.assertIn(key.split()[0], self.said()); repair(); self.hasnot(self.check(), key); self.assertIn('SOLVED ' + key.split()[0], self.x.read('queue/log.txt').replace('(', ''))


class SetUp(Base):
    def test_second_run_changes_nothing(self):
        x, p = self.project(); F = ('agraph.toml', 'STATE.md', 'AGENTS.md', 'agents/AGENT_TABLE.md', 'agents/DECISIONS.md'); before = [x.read(f) for f in F]
        r = subprocess.run([sys.executable, R + '/agraph', 'init', x.root, '--no-hooks'], stdin=subprocess.DEVNULL, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('nothing, all was there', r.stdout); self.assertEqual(before, [x.read(f) for f in F])
    def test_check_names_what_is_missing(self):
        x, p = self.project(); t = x.agraph('check'); self.assertIn('hooks missing', t); self.assertIn('loop is not running', t); os.rename(x.root + '/STATE.md', x.root + '/S'); self.assertIn('STATE.md is missing', x.agraph('check')); x.write('agraph.toml', x.read('agraph.toml') + '\n[wrong]\na = 1\n'); self.assertIn('unknown setting wrong', x.agraph('check'))
    def test_short_name_of_two_agents_is_refused(self):
        x, p = self.project(); before = x.read('agents/AGENT_TABLE.md')
        for c in (('launch', 'Director'), ('prompt', 'director'), ('agent', 'remove', 'Director'), ('tell', 'Director', 'x', '--from', 'main')): t = x.agraph(*c, ok=1); self.assertIn('"Director (P1)", "Director (P2)"', t); self.assertNotIn('Traceback', t)
        self.assertEqual(x.read('agents/AGENT_TABLE.md'), before); self.assertIn('director_p2.md', x.agraph('prompt', 'Director (P2)', ok=0)); self.assertIn('Resting', x.agraph('prompt', 'Resting time', ok=0))
        f = 'experiments/plans/PLAN_oven.study.md'; x.write(f, x.read(f).replace('agent: Oven heat', 'agent: Director')); x.agraph('draw', ok=0); self.assertIn('"agent": ["Director (P2)"', x.read('pages/experiments-p2/data/study/plan-oven.json'))
    def test_help_and_roles_read_well(self):
        x, p = self.project(); self.assertIn('--anyway', x.agraph('help')); self.assertIn('--anyway', x.agraph('launch', ok=1))
        for a in ('files', 'claude_code', 'codex'): x.write('agraph.toml', x.read('agraph.toml').replace('use = ["claude_code"]', 'use = ["claude_code", "codex", "files"]')); t = x.agraph('role', 'main', '--program', a, ok=0); self.assertRegex(t, r'\. Jobs went on meanwhile'); self.assertNotIn('..', t.replace('...', ''))
    def test_writer_under_its_old_and_new_name(self):
        x, p = self.project(); T = x.read('agents/AGENT_TABLE.md'); self.assertIn('| Writer (P1) |', T); names = ('Writer (P1)', 'writer', 'Writer of Rising of dough', 'Writer of Rising of dough (P1)', 'Lead (P1)', 'lead')
        for row in ('Writer (P1)', 'Lead (P1)'):
            x.write('agents/AGENT_TABLE.md', T.replace('| Writer (P1) |', f'| {row} |')); r = p.named(row); self.assertEqual((r['name'], r['row'], p.kind(r), p.boss(r)), ('Writer of Rising of dough (P1)', row, 'writer', 'Director (P1)')); self.assertTrue(all(p.named(n)['id'] == E.WRITER for n in names))
            self.assertIn('Writer of Rising of dough (P1)', x.agraph('status', ok=0)); x.agraph('agent', 'replace', names[2], E.aid(90), ok=0); self.assertIn(f'| {row} | {E.aid(90)} |', x.read('agents/AGENT_TABLE.md')); x.agraph('agent', 'remove', 'Lead (P1)', ok=0); self.assertNotIn('riter (P1) |', x.read('agents/AGENT_TABLE.md'))
        x.write('agents/AGENT_TABLE.md', T + f'| Lead (P2) | {E.aid(91)} | a | b | agents/l.md | |\n| Writer (P2) | {E.aid(92)} | a | b | agents/w.md | |\n| Writer of the appendix (P1) | {E.aid(93)} | a | b | agents/a.md | |\n'); K = {r['id']: p.kind(r) for r in p.table()}; self.assertEqual((K[E.aid(91)], K[E.aid(92)], K[E.aid(93)], K[E.WRITER]), ('writer', '', '', 'writer'))
        self.assertEqual(p.named('Writer (P2)')['id'], E.aid(92)); self.assertEqual(x.agraph('role', 'lead', 'P1', ok=0), x.agraph('role', 'writer', 'P1', ok=0)); self.assertIn('in charge of the draft', x.agraph('role', 'writer', 'P1')); self.assertIn('Helper of the writer', x.agraph('role', 'writing_helper', 'P1'))
        x.write('agents/roles/lead.md', 'Own words.'); self.assertIn('Own words.', x.agraph('role', 'writer', 'P1'))
    def test_every_role_can_be_read(self):
        x, p = self.project()
        for r in sorted(os.listdir(R + '/roles')): t = x.agraph('role', r[:-3], 'P1', ok=0); self.assertNotIn('{{', t); self.assertIn(x.root, t)
    def test_hooks_ask_first(self):
        x, p = self.project(); f = x.root + '/.claude/settings.json'; x.write('.claude/settings.json', json.dumps({'env': {'A': '1'}, 'hooks': {'PostToolUse': [{'matcher': 'Edit', 'hooks': [{'type': 'command', 'command': 'true'}]}]}})); old = util.read(f)
        t = x.agraph('hooks', '--install', data='', ok=1); self.assertIn('PostToolUse', t); self.assertEqual(old, util.read(f)); x.agraph('hooks', '--install', data='y\n', ok=0); d = util.load(f, {}); self.assertEqual(d['env'], {'A': '1'}); self.assertEqual(len(d['hooks']['PostToolUse']), 3); self.assertIn('already', x.agraph('hooks', '--install', data=''))
    def test_table_by_command(self):
        x, p = self.project(); n = E.aid(77); x.agraph('agent', 'add', 'Glaze (P2)', n, '--plain', 'Tries glazes', ok=0); self.assertFalse(handover.missing(x.read('agents/glaze_p2.md')))
        self.assertIn('already', x.agraph('agent', 'add', 'Glaze (P2)', n)); x.agraph('agent', 'replace', 'Glaze', E.aid(78), ok=0); self.assertEqual([r['id'] for r in p.table() if r['short'] == 'Glaze'], [E.aid(78)]); x.agraph('agent', 'remove', 'Glaze', ok=0); self.assertNotIn('Glaze', x.read('agents/AGENT_TABLE.md'))


class Alerts(Base):
    """Each kind of alert once raised and once solved."""
    def setUp(self):
        super().setUp(); self.project(); util.write(self.p.q('alive'), '1\n'); self.wait('main'); self.wait('ops'); self.wait('files', 'never', '--agent', 'agents/resting.md'); self.wait('page')
    def quiet(self, i, minutes): f = self.x.file(i); t = time.time() - 60 * minutes; os.utime(f, (t, t))
    def touch(self, f, minutes=0): t = time.time() - 60 * minutes; os.utime(os.path.join(self.x.root, f), (t, t))
    def new(self, name, n): self.x.begin(E.aid(n), name, 'You go on.', None, 1); self.x.say(E.aid(n), E.turn(5, 'Read')); self.x.agraph('agent', 'replace', name, E.aid(n), ok=0)
    def test_nothing_wrong_at_first(self): self.assertEqual({k: v[0] for k, v in self.check().items()}, {})
    def test_stalled_in_a_turn(self): self.solved('STALLED ' + E.CRUST, lambda: self.quiet(E.CRUST, 45), lambda: self.x.say(E.CRUST, E.turn(23, 'Bash')))
    def test_stalled_without_a_wait(self): self.solved('STALLED ' + E.CRUST, lambda: self.x.say(E.CRUST, E.turn(23, end=True), silent=10), lambda: self.x.say(E.CRUST, E.user()))
    def test_stalled_operations_goes_to_main(self): self.W[1].kill(); self.W[1].wait(); self.quiet(E.OPS, 10); self.assertEqual(self.check()['STALLED ' + E.OPS][1], 'main'); self.assertIn('STALLED', self.x.read('queue/alerts_main.txt'))
    def test_jobs_ended(self):
        w = dict(id='b2', age=600, jobs=['oven-1'], agent=None); x = self.x; x.say(E.CRUST, dict(type='user', isSidechain=True, timestamp=E.iso(time.time()), message=dict(role='user', content='Command running in background with ID: b2')), E.turn(23, end=True), silent=10); util.save(self.p.q('state.json'), {'oven-1': 'submitted'})
        with mock.patch.object(claude_code.Adapter, 'background', lambda self, names: [w]): self.solved('JOBS_ENDED ' + E.CRUST, lambda: util.save(self.p.q('state.json'), {'oven-1': 'ok'}), lambda: x.say(E.CRUST, E.user()))
    def test_stopped(self): self.solved('STOPPED ' + E.CRUST, lambda: self.x.say(E.CRUST, E.interrupted(), silent=5), lambda: self.x.say(E.CRUST, E.user())); self.assertIn('STOPPED', self.x.read('queue/alerts_main.txt'))
    def test_limit(self):
        x = self.x; self.check(); t = time.time(); I = (E.OPS, E.DIR1, E.CRUST)
        for i in I: x.say(i, E.limit(round(t + 1800)))
        b = self.check(); self.hasnot(b, 'LIMIT'); self.hasnot(b, 'STALLED'); b = self.check(t + 2400); self.assertIn('3 agents', b['LIMIT'][0]); self.assertIn('LIMIT', x.read('queue/alerts_main.txt')); self.assertEqual([l.split()[0] for l in x.agraph('notify').splitlines()], list(I))          # operations first, then directors, then the others
        for i in I: x.say(i, E.user())
        self.hasnot(self.check(t + 2500), 'LIMIT'); self.assertIn('nobody', x.agraph('notify'))
    def test_lost(self): self.x.say(E.DIR2, E.turn(20, 'SubagentHandback', dict(message='HANDOVER'))); b = self.check(); self.assertEqual(b['ENDED ' + E.DIR2][1], 'main'); b = self.check(when(16)); self.has(b, 'NO_SUCCESSOR ' + E.DIR2); self.hasnot(b, 'ENDED')
    def test_back(self): self.solved('ENDED ' + E.CRUST, lambda: self.x.say(E.CRUST, E.turn(66, 'SubagentHandback', dict(message='HANDOVER'))), lambda: self.new('Oven heat (P2)', 40))
    def test_prepare_late_ready_successor(self):
        x = self.x; self.touch('agents/oven.md', 5); self.hasnot(self.check(), 'PREPARE'); x.say(E.CRUST, E.turn(63, 'Bash')); self.has(self.check(), 'PREPARE ' + E.CRUST); f = handover.file(self.p, E.CRUST); r = util.load(f, {}); r['told'] = time.time(); util.save(f, r); self.hasnot(self.check(), 'PREPARE'); self.has(self.check(when(31)), 'LATE ' + E.CRUST)
        self.assertIn('has not been changed since', x.agraph('handover', 'ready', 'Oven heat (P2)')); x.agraph('handover', 'later', 'Oven heat (P2)', 'in the middle of a scoring', ok=0); self.hasnot(self.check(when(32)), 'LATE')
        time.sleep(1.1); self.touch('agents/oven.md'); x.agraph('handover', 'ready', 'Oven heat (P2)', ok=0); self.has(self.check(), 'SUCCESSOR ' + E.CRUST); self.assertIn('SUCCESSOR', self.said()); self.new('Oven heat (P2)', 41); self.hasnot(self.check(), 'SUCCESSOR'); self.assertEqual(handover.requests(self.p), {})
    def test_incomplete_file_cannot_be_ready(self): self.x.write('agents/oven.md', '# x\n## Task\n'); self.assertIn('no section', self.x.agraph('handover', 'ready', 'Oven heat'))
    def test_orphan(self):
        w = dict(id='b1', age=7200, jobs=[], agent=None); x = self.x; x.begin(E.aid(50), 'Left over', 'You did something.', None, 300); x.say(E.aid(50), dict(type='user', isSidechain=True, timestamp=E.iso(time.time() - 9000), message=dict(role='user', content='Command running in background with ID: b1')), E.turn(9, 'SubagentHandback', {}), silent=120); self.hasnot(self.check(), 'ORPHAN')
        with mock.patch.object(claude_code.Adapter, 'background', lambda self, names: [w]): self.has(self.check(), 'ORPHAN')
        self.hasnot(self.check(), 'ORPHAN')
    def test_missing(self): self.solved('MISSING agents/oven.md', lambda: os.rename(self.x.root + '/agents/oven.md', self.x.root + '/o'), lambda: os.rename(self.x.root + '/o', self.x.root + '/agents/oven.md'))
    def test_layout(self): t = self.x.read('agents/oven.md'); self.solved('LAYOUT', lambda: self.x.write('agents/oven.md', t.replace('## Next', '## Later')), lambda: self.x.write('agents/oven.md', t))
    def test_old(self): self.solved('OLD agents/oven.md', lambda: self.touch('agents/oven.md', 240), lambda: self.touch('agents/oven.md'))
    def test_not_old_while_only_waiting(self): self.touch('agents/resting.md', 540); self.quiet(E.PROOF, 535); self.hasnot(self.check(), 'OLD agents/resting.md')
    def test_extra(self): self.solved('EXTRA', lambda: self.x.write('agents/old_thing.md', 'x'), lambda: os.rename(self.x.root + '/agents/old_thing.md', self.x.root + '/archive/old_thing.md'))
    def test_draft(self): self.x.write('agraph.toml', self.x.read('agraph.toml').replace('draft = "p1/main.pdf"', 'draft = "p1/main.pdf"\npage = "pages/p1/index.html"', 1)); self.p = Project(self.x.root); self.solved('DRAFT', lambda: self.x.write('p1/main.pdf', 'x'), lambda: self.x.write('pages/p1/index.html', 'x', when(1)))
    def test_ready(self): self.solved('READY REST-SCORE', lambda: self.x.write('experiments/results/rest_long/heights_2.json', '[]'), lambda: self.x.write('experiments/results/rest_long/SUMMARY.md', '# Long rests\n')); self.assertIn('READY REST-SCORE', self.x.read('queue/alerts_main.txt'))
    def test_broken_pipeline(self): t = self.x.read('agents/pipeline.json'); self.solved('READY PIPELINE', lambda: self.x.write('agents/pipeline.json', t + ']'), lambda: self.x.write('agents/pipeline.json', t))
    def test_record(self):
        x = self.x; f = 'experiments/results/oven/SUMMARY.md'
        def enter(): self.assertIn('does not name', x.agraph('entered', f, ok=1)); x.write('STATE.md', x.read('STATE.md') + '- Oven (oven/SUMMARY.md): FAILED\n'); x.agraph('entered', f, ok=0)
        self.solved('RECORD ' + f, lambda: x.write(f, '# Oven\n'), enter); x.write(f, '# Oven, corrected\n'); self.has(self.check(), 'RECORD ' + f)
    def test_failed_and_never(self):
        x = self.x; x.write('queue/3_oven.txt', 'job oven-a : exit 3\n# after oven-a\njob oven-b : true\n'); x.write('queue/2_resting.txt', ''); self.hasnot(self.check(), 'FAILED'); end = time.time() + 40
        while time.time() < end and util.load(self.p.q('state.json'), {}).get('oven-a') != 'failed': jobqueue.turn(self.p); time.sleep(.3)
        b = self.check(); self.has(b, 'FAILED oven-a'); self.has(b, 'NEVER oven-b'); x.agraph('settled', 'oven-a', ok=0); x.write('queue/3_oven.txt', x.read('queue/3_oven.txt') + '# dropped oven-b\n'); b = self.check(); self.hasnot(b, 'FAILED'); self.hasnot(b, 'NEVER')
    def test_line(self): self.solved('LINE', lambda: self.x.write('queue/4_x.txt', 'jbo wrong : true\n'), lambda: self.x.write('queue/4_x.txt', ''))
    def test_idle_and_quiet(self):
        r = [dict(name='j', mark='IDLE QUIET', age=90, gpu=0, cpu='0', quiet=80, last='')]; ok = [dict(r[0], mark='ok')]; self.hasnot(self.check(), 'IDLE')
        with mock.patch.object(jobs, 'look', lambda p: (r, ['x'])): b = self.check(); self.has(b, 'IDLE j'); self.has(b, 'QUIET j'); self.assertNotIn('IDLE', self.said()); self.check(when(1)); self.assertIn('IDLE', self.said())          # only when seen twice
        with mock.patch.object(jobs, 'look', lambda p: (ok, ['x'])): self.hasnot(self.check(), 'IDLE')
        self.assertIn('SOLVED IDLE', self.x.read('queue/log.txt'))
    def test_page(self):
        self.check(); self.x.agraph('draw'); f = self.p.q('page_agents.json'); self.assertIn('behind', util.load(f, {})); self.hasnot(self.check(), 'PAGE'); self.has(self.check(when(20)), 'PAGE agents'); web.tell(self.p, 'agents'); self.x.agraph('uploaded', 'agents', 'v1', ok=0); self.hasnot(self.check(when(20)), 'PAGE agents'); self.check(); self.x.agraph('draw'); self.assertNotIn('behind', util.load(f, {}))
    def test_refused_page(self):
        x = self.x; x.agraph('draw'); old = x.read('pages/agents/index.html'); g = x.read('agents/oven.md'); x.write('agents/oven.md', g.replace('None yet', 'token gh' + 'p_' + 'a' * 36)); x.agraph('draw'); self.assertEqual(old, x.read('pages/agents/index.html')); self.has(self.check(), 'REFUSED agents'); x.write('agents/oven.md', g); x.agraph('draw'); self.hasnot(self.check(), 'REFUSED')
    def test_main_not_waiting(self): self.W[0].kill(); self.W[0].wait(); self.touch('queue/waits/main.json', 9); self.has(self.check(), 'NOT_WAITING main'); self.wait('main'); time.sleep(1); self.hasnot(self.check(), 'NOT_WAITING')
    def test_main_session_full(self):
        x = self.x; x.say('main', E.turn(64, side=False, end=True)); self.check(); self.assertEqual(self.W[0].wait(20), 0); self.assertIn('main session is 64 % full', self.W[0].communicate()[0]); x.say('main', dict(type='system', subtype='compact_boundary', timestamp=E.iso(time.time()), compactMetadata=dict(preTokens=350000))); self.check(); self.assertEqual(handover.requests(self.p), {}); self.assertEqual(util.load(self.p.q('agents.json'), {})['main']['summaries'], 1)
    def test_check_that_breaks(self):
        self.hasnot(self.check(), 'CHECK')
        with mock.patch.object(steps, 'look', side_effect=ValueError('x')): self.has(self.check(), 'CHECK steps')
        self.hasnot(self.check(), 'CHECK')
    def test_repeated_and_escalated(self):
        t = time.time(); a = lambda m: alerts.update(self.p, {'X 1': ('X one', 'ops')}, t + 60 * m); n = lambda f: self.x.read(f'queue/{f}.txt').count('X one'); a(0); a(15); self.assertEqual(n('alerts'), 1); a(60); self.assertEqual((n('alerts'), n('alerts_main')), (2, 0)); a(121); self.assertEqual((n('alerts'), n('alerts_main')), (3, 1))
    def test_git_and_copy(self):
        x = self.x; g = self.p.q('git.json'); self.touch('STATE.md', 2); self.solved('GIT', lambda: util.save(g, dict(since=time.time() - 5 * 3600, error='x')), lambda: x.agraph('save')); backup(x, 'copy'); self.p = Project(x.root); s = util.load(g, {}); s['since'] = time.time() - 3 * 86400; util.save(g, s); self.has(self.check(), 'COPY'); x.agraph('backup', ok=0); self.hasnot(self.check(), 'COPY')
    def test_large_and_secret(self):
        x = self.x; old = time.time() - 100; x.write('data/big.csv', 'x' * 1_200_000, old); x.write('code/key.py', 'k = "gh' + 'p_' + 'b' * 36 + '"', old); x.agraph('save'); b = self.check(); self.has(b, 'LARGE data/big.csv'); self.has(b, 'SECRET code/key.py'); t = subprocess.run(['git', '-C', x.root, 'ls-files'], capture_output=True, text=True).stdout; self.assertNotIn('key.py', t); self.assertNotIn('big.csv', t)
        x.write('git_left_out.txt', 'data/big.csv\n'); x.write('code/key.py', 'k = 1\n', old); x.agraph('save'); b = self.check(); self.hasnot(b, 'LARGE'); self.hasnot(b, 'SECRET')


def backup(x, place): x.write('agraph.toml', x.read('agraph.toml').replace('kind = "none"                 # "folder"', 'kind = "folder" #').replace('place = ""', f'place = "{place}"'))


class Hooks(Base):
    def hook(self, event, kind=None, session=E.SESSION, **d):
        kind = kind or {'PostToolUse': 'tool', 'SessionStart': 'session', 'UserPromptSubmit': 'prompt', 'PreToolUse': 'command'}[event]
        r = subprocess.run(['sh', '-c', adapters.first(self.p).hooks.command(kind)], input=json.dumps(dict(dict(session_id=session, hook_event_name=event, cwd=self.x.root), **d)), capture_output=True, text=True); self.assertEqual((r.returncode, r.stderr), (0, '')); return json.loads(r.stdout)['hookSpecificOutput']['additionalContext'] if r.stdout.strip() else ''
    def test_request_reaches_the_agent_itself(self):
        x, p = self.project(); self.assertEqual(self.hook('PostToolUse', agent_id=E.CRUST), ''); x.say(E.CRUST, E.turn(63, 'Bash')); agents.look(p); self.assertEqual(self.hook('PostToolUse', agent_id=E.DIR1), ''); self.assertEqual(self.hook('PostToolUse'), ''); t = self.hook('PostToolUse', agent_id=E.CRUST)
        self.assertIn('63 % full', t); self.assertIn('agents/oven.md', t); self.assertEqual(self.hook('PostToolUse', agent_id=E.CRUST), ''); self.hasnot(loop.collect(p), 'PREPARE')          # once, not at every tool call
    def test_push_is_refused_also_before_the_loop_has_run(self):
        x, p = self.project(); d = lambda c: subprocess.run(['sh', '-c', adapters.first(p).hooks.command('command')], input=json.dumps(dict(session_id=E.SESSION, hook_event_name='PreToolUse', cwd=x.root, tool_name='Bash', tool_input=dict(command=c))), capture_output=True, text=True).stdout
        if os.path.exists(p.q('forbidden.words')): os.remove(p.q('forbidden.words'))
        for _ in range(2): self.assertIn('"permissionDecision": "deny"', d('git push')); self.assertEqual(d('ls -l'), ''); loop.main(p, once=True); self.assertTrue(os.path.exists(p.q('forbidden.words')))
    def test_after_compaction(self): x, p = self.project(); self.assertIn('You are the main session of bread', self.hook('SessionStart', source='compact')); self.assertEqual(self.hook('SessionStart', session='other', source='compact'), '')
    def test_long_notes_file_says_that_it_is_cut(self): x, p = self.project(); x.write('agents/main_session.md', '# x\n' + 'y ' * 9000); t = self.hook('SessionStart', source='compact'); self.assertLess(len(t), 10000); self.assertIn('read the rest', t)
    def test_after_a_limit(self): x, p = self.project(); agents.look(p); self.assertEqual(self.hook('UserPromptSubmit', prompt='x'), ''); x.say(E.DIR1, E.limit(round(time.time()) - 5)); agents.look(p); self.assertIn(E.DIR1, self.hook('UserPromptSubmit', prompt='go on'))


class Loop(Base):
    def state(self, n, p=None): return util.load((p or self.p).q('state.json'), {}).get(n)
    def until(self, f, s=40):
        end = time.time() + s
        while time.time() < end and not f(): time.sleep(.4)
        self.assertTrue(f())
    def test_whole_example(self):
        x, p = self.project(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]', '[checks]\nturn_seconds = 3\n\n[context]').replace('at_once = 2', 'at_once = 1')); w = self.wait('jobs', 'rest-long-1', 'rest-long-2', '--agent', 'agents/resting.md'); m = self.wait('main')
        x.agraph('start', ok=0); self.addCleanup(x.agraph, 'end'); self.assertIn('already running', x.agraph('start')); self.assertEqual(w.wait(60), 0); self.assertIn('rest-long-2 ok', w.communicate()[0]); self.assertTrue(x.read('experiments/results/rest_long/heights_2.json'))
        for n in ('agents', 'experiments-p1', 'experiments-p2'): self.until(lambda: '<html' in x.read(f'pages/{n}/index.html'), 15); self.assertEqual(clean.bad(p, x.read(f'pages/{n}/index.html')), []); self.assertNotIn('error page', x.read('queue/log.txt'))
        x.agraph('pause', ok=0); m = m if m.poll() is None else self.wait('main'); x.write('queue/1_new.txt', 'job new-1 : echo hello\n'); os.utime(x.root + '/agents/oven.md', (1, 1)); time.sleep(6); self.assertIsNone(self.state('new-1')); self.assertNotIn('OLD', x.read('queue/alerts.txt')); self.assertIn('PAUSED', x.agraph('status'))
        x.agraph('resume', ok=0); self.assertIn("user's switch", m.communicate(timeout=20)[0]); self.until(lambda: self.state('new-1') == 'ok'); self.assertIn('hello', x.read('queue/logs/new-1.log')); self.assertNotIn('error', x.read('queue/log.txt')); x.agraph('end', ok=0); self.assertIn('was not running', x.agraph('end'))
    def test_loads_itself_again(self):
        x, p = self.project(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]', '[checks]\nturn_seconds = 3\n\n[context]')); x.agraph('start', ok=0); self.addCleanup(x.agraph, 'end'); time.sleep(2); t = x.read('agraph.toml'); x.write('agraph.toml', t.replace('share = 60', 'share = 55')); self.until(lambda: 'loaded again' in x.read('queue/log.txt')); x.write('agraph.toml', t + '\n[[[ broken'); self.until(lambda: 'old ones go on' in x.read('queue/log.txt')); x.write('agraph.toml', t); self.assertIn('loop running', x.agraph('status'))
    def test_pause_in_the_middle_of_a_turn(self):
        x, p = self.project(); real = agents.look
        def look(*a): r = real(*a); x.agraph('pause', ok=0); return r          # the user pauses while the loop looks at the agents
        with mock.patch.object(agents, 'look', look): loop.turn(p, time.time(), print)
        self.assertIsNone(self.state('rest-long-1')); x.agraph('resume', ok=0); loop.turn(p, time.time(), print); self.assertEqual(self.state('rest-long-1'), 'submitted')
    def test_no_jobs_at_all(self):
        x, p = self.project('none'); loop.main(p, once=True); self.assertNotIn('error', x.read('queue/log.txt')); self.assertIn('<html', x.read('pages/agents/index.html')); x.write('queue/1_a.txt', 'job a : true\n'); self.has(loop.collect(p), 'NOJOBS'); jobqueue.turn(p); self.assertIsNone(self.state('a'))
    def test_two_projects_side_by_side(self):
        x, p = self.project(); y = fresh(session='00000000-0000-4000-8000-000000000002'); q = Project(y.root); y.say(E.CRUST, E.turn(70, 'Bash')); self.hasnot(loop.collect(p), 'PREPARE'); self.has(loop.collect(q), 'PREPARE ' + E.CRUST)
        for z in (x, y): z.agraph('start', ok=0); self.addCleanup(z.agraph, 'end')
        x.agraph('pause'); self.assertIn('PAUSED', x.agraph('status')); self.assertNotIn('PAUSED', y.agraph('status')); x.agraph('end', ok=0); self.assertIn('loop running', y.agraph('status'))
    def test_two_projects_in_one_session_folder(self):
        x, p = self.project(); d = os.path.join(os.path.dirname(x.root), 'second'); subprocess.run([sys.executable, R + '/agraph', 'init', d, '--program', 'files', '--session-folder', x.root, '--no-hooks'], stdin=subprocess.DEVNULL, check=True, capture_output=True); f = d + '/agraph.toml'; util.write(f, util.read(f).replace('use = ["files"]', 'use = ["claude_code"]').replace('[context]\n', f'[programs.claude_code]\nhome = "{x.claude}"\n\n[context]\n')); q = Project(d); C, D = adapters.first(p), adapters.first(q); self.assertEqual(C.folder(), D.folder()); util.write(q.file('main_id'), 'another\n'); self.assertEqual(agent_list.AgentList(q).agents(), [])
        self.assertEqual((C.hooks.install(True)[0], D.hooks.install(True)[0]), (0, 0)); self.assertEqual(len(util.load(C.hooks.file(), {})['hooks']['PostToolUse']), 4)


class Jobs(Base):
    def test_a_killed_job_is_noticed(self):
        x, p = self.project(); x.write('queue/1_k.txt', 'job sleeper : sleep 60\n'); jobqueue.turn(p); r = util.load(jobs.record(p, 'sleeper'), {}); time.sleep(1); self.assertTrue(jobs.look(p)[0]); os.killpg(r['pid'], 9); time.sleep(5.2); jobqueue.turn(p); self.assertEqual(util.load(p.q('state.json'), {})['sleeper'], 'failed'); self.assertIn('KILLED', x.read('queue/log.txt'))
    def test_order_priority_and_room(self): x, p = self.project(); x.write('queue/1_a.txt', 'job a1 : sleep 3\njob a2 : sleep 3\njob a3 : true\n'); jobqueue.turn(p); self.assertEqual(util.load(p.q('state.json'), {}), {'a1': 'submitted', 'a2': 'submitted'})
    def test_own_launcher(self):
        x, p = self.project(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]', '[[jobs.launcher]]\npattern = \'^(?:A=1 )?\\./go\\.sh (?P<name>[a-z0-9-]+) .+$\'\nfolder = "code"\n\n[context]')); x.write('code/go.sh', '#!/bin/sh\n[ -e full ] && echo "10 jobs already running" && exit 1\necho "job $1 created"\n'); os.chmod(x.root + '/code/go.sh', 0o755); x.write('queue/1_o.txt', "A=1 ./go.sh mine 'x'\n"); p = Project(x.root); x.write('code/full', ''); jobqueue.turn(p); self.assertNotIn('mine', util.load(p.q('state.json'), {})); os.rename(x.root + '/code/full', x.root + '/code/empty'); jobqueue.turn(p); self.assertEqual(util.load(p.q('state.json'), {})['mine'], 'submitted')
    def test_nothing_is_said_to_a_cluster_before_the_settings_are_complete(self):
        """Without a label the jobs of other people would be taken for ours."""
        x, p = self.project('kubernetes'); calls = os.path.join(nothing_real.BIN, 'calls'); before = util.read(calls); x.write('queue/1_c.txt', 'job c1 : true\n'); x.agraph('check'); x.agraph('checks'); jobqueue.turn(p); jobs.look(p); x.agraph('shell', 'start', 'a'); self.assertEqual(util.read(calls), before)
        t = x.read('agraph.toml')
        for lack in ('namespace', 'prefix', 'label'): x.write('agraph.toml', t + '\n[jobs.kubernetes]\n' + ''.join(f'{k} = "{v}"\n' for k, v in (('namespace', 'kitchen'), ('prefix', 'bread-'), ('label', 'study=bread')) if k != lack)); q = Project(x.root); self.assertEqual(jobs.incomplete(q), ['jobs.kubernetes.' + lack]); self.assertIn('nothing was sent', jobs.kube(q, 'get', 'pods')[2]); t2 = x.agraph('check'); self.assertIn(lack + ' is missing', t2); self.assertEqual(t2.count('jobs.kubernetes.' + lack), 1)
        self.assertEqual(util.read(calls), before)
    def test_backup_through_the_cluster_asks_first(self):
        x, p = self.cluster(); x.write('agraph.toml', x.read('agraph.toml').replace('kind = "none"                 # "folder"', 'kind = "kubernetes" #').replace('place = ""', 'place = "/copy"')); old = time.time() - 100; os.utime(x.root + '/STATE.md', (old, old)); x.agraph('save'); end = time.time() + 20; t = x.agraph('backup')
        while 'already running' in t and time.time() < end: time.sleep(.3); t = x.agraph('backup')          # the save has started one itself
        self.assertIn('helper is empty', t); self.assertNotIn(' exec ', x.read('cluster_state/calls'))
    def test_the_loop_does_not_start_without_a_label(self):
        x, p = self.project('kubernetes'); x.write('agraph.toml', x.read('agraph.toml') + '\n[jobs.kubernetes]\nnamespace = "kitchen"\nprefix = "bread-"\n')
        for c in ('start', '_loop', '_turn', '_dry'): t = x.agraph(c, ok=1); self.assertIn('jobs.kubernetes.label is empty', t); self.assertNotIn('Traceback', t)
        self.assertIsNone(util.age(p.q('alive'))); x.agraph('status', ok=0)
    def test_a_pod_is_entered_only_with_our_name_and_our_label(self):
        x, p = self.cluster(); calls = lambda: [l for l in x.read('cluster_state/calls').splitlines() if ' exec ' in l or ' top ' in l or ' logs ' in l]
        for n, label in (('bread-mine-abcde', 'study=bread'), ('bread-theirs-abcde', 'study=soup'), ('bread-bare-abcde', ''), ('other-pod-abcde', 'study=bread')): x.write(f'cluster_state/{n}.pod', label)
        for n in ('bread-theirs-abcde', 'bread-bare-abcde', 'other-pod-abcde', 'bread-gone-abcde', '--all'):
            for c in (('exec', n, '--', 'ls'), ('exec', '-i', n, '--', 'ls'), ('top', 'pod', n), ('logs', n)): self.assertEqual(jobs.kube(p, *c)[0], 1, (n, c)); self.assertIn('nothing was sent', jobs.kube(p, *c)[2])
        self.assertEqual(calls(), []); self.assertIn('never sends', jobs.kube(p, 'delete', 'pod', 'bread-mine-abcde')[2]); self.assertEqual(jobs.kube(p, 'exec', 'bread-mine-abcde', '--', 'ls')[0], 0); self.assertEqual(len(calls()), 1); self.assertNotIn('delete', x.read('cluster_state/calls'))
    def cluster(self):
        x, p = self.project('kubernetes'); k = x.root + '/kubectl'; x.write('kubectl', KUBECTL.replace('PYTHON', sys.executable)); os.chmod(k, 0o755); x.write('agraph.toml', x.read('agraph.toml') + f'\n[jobs.kubernetes]\nkubectl = "{k}"\nprefix = "bread-"\nlabel = "study=bread"\nnamespace = "kitchen"\n'); os.makedirs(x.root + '/cluster_state'); return x, Project(x.root)
    def test_cluster(self):
        """kubectl is a script that keeps jobs in a folder."""
        x, p = self.project('kubernetes'); k = x.root + '/kubectl'; x.write('kubectl', KUBECTL.replace('PYTHON', sys.executable)); os.chmod(k, 0o755); x.write('agraph.toml', x.read('agraph.toml').replace('at_once = 2', 'at_once = 2\nsettle_seconds = 0') + f'\n[jobs.kubernetes]\nkubectl = "{k}"\nprefix = "bread-"\nlabel = "study=bread"\nnamespace = "kitchen"\n'); p = Project(x.root); os.makedirs(x.root + '/cluster_state'); S = lambda: util.load(p.q('state.json'), {})
        x.write('queue/1_c.txt', "job c1 cpu=2 mem=8 gpu=1 : python3 bake.py 'a b' --x \"1\"\njob c2 : true\njob c3 : true\n"); jobqueue.turn(p); self.assertEqual(S(), {'c1': 'submitted', 'c2': 'submitted'}); m = x.read('cluster_state/bread-c1.yaml'); self.assertIn('nvidia.com/gpu: "1"', m); self.assertNotIn('{{', m); self.assertIn(json.dumps("python3 bake.py 'a b' --x \"1\""), m); self.assertNotIn('nvidia', x.read('cluster_state/bread-c2.yaml'))
        self.assertEqual({j['name'] for j in jobs.look(p)[0]}, {'c1', 'c2'}); x.write('cluster_state/bread-c1.done', 'succeeded'); x.write('cluster_state/bread-c2.done', 'failed'); jobqueue.turn(p); self.assertEqual(S(), {'c1': 'ok', 'c2': 'failed', 'c3': 'submitted'}); self.has(jobqueue.alerts(p), 'FAILED c2'); self.assertNotIn('delete', x.read('cluster_state/calls')); self.assertIn('bread-i-a', x.agraph('shell', 'start', 'a')); self.assertIn('generateName: bread-i-a-', x.read('cluster_state/pod.yaml'))


KUBECTL = '''#!PYTHON
import glob, json, os, re, sys, time
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cluster_state'); a = sys.argv[1:]; open(d + '/calls', 'a').write(' '.join(a) + '\\n'); assert a[:2] == ['-n', 'kitchen']; a = a[2:]
N = sorted(os.path.basename(f)[:-5] for f in glob.glob(d + '/bread-*.yaml')); done = lambda n: open(f'{d}/{n}.done').read() if os.path.exists(f'{d}/{n}.done') else ''
if a[0] == 'create':
    t = sys.stdin.read()
    if 'kind: Pod' in t: open(d + '/pod.yaml', 'w').write(t); print('pod/bread-i-a-x created'); sys.exit()
    n = re.search(r'name: (bread-\\S+)', t)[1]
    if n in N: sys.exit('already exists')
    open(f'{d}/{n}.yaml', 'w').write(t); print(f'job.batch/{n} created')
elif a[:2] == ['get', 'jobs']: print(json.dumps(dict(items=[dict(metadata=dict(name=n), spec={}, status={done(n): 1} if done(n) else dict(active=1)) for n in N])))
elif a[:2] == ['get', 'pods']: print(json.dumps(dict(items=[] if 'interactive' in a[3] else [dict(metadata=dict(name=n + '-abcde', creationTimestamp=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), labels={'job-name': n, 'study': 'bread'}), status=dict(phase='Running'), spec=dict(containers=[{}])) for n in N if not done(n)])))
elif a[0] == 'get':
    f = f'{d}/{a[2]}.pod'; label = open(f).read() if os.path.exists(f) else 'study=bread' if a[2] in N or a[2][:-6] in N else sys.exit('NotFound'); print(json.dumps(dict(metadata=dict(name=a[2], labels=dict([label.split('=')] if label else [])))))
elif a[0] == 'top': print(a[2], '900m', '10Mi')
elif a[0] == 'logs': print('2030-01-01T00:00:00Z a line')
'''


class Copies(Base):
    def test_backup_before_the_first_commit(self): x, p = self.project('none'); backup(x, '../copy'); self.assertIn('nothing has been committed', x.agraph('backup', ok=0))
    def test_commit_and_backup_can_be_restored(self):
        x, p = self.project('none'); backup(x, '../copy'); old = time.time() - 100
        for d, _, fs in os.walk(x.root):
            for f in fs: '/.git' not in d and os.utime(os.path.join(d, f), (old, old))
        self.assertIn('files saved', x.agraph('save')); g = lambda *a: subprocess.run(['git', '-C', x.root, *a], capture_output=True, text=True).stdout; self.assertIn('agents/oven.md', g('ls-files')); self.assertNotIn('queue/', g('ls-files')); self.assertEqual(g('remote'), ''); time.sleep(3); c = os.path.join(os.path.dirname(x.root), 'copy'); x.agraph('backup'); x.write('notes/new.md', 'new', old); x.agraph('save'); time.sleep(1.1); x.agraph('backup', ok=0); B = sorted(os.listdir(c)); self.assertEqual(len(B), 2); self.assertIn('_full_', B[0])
        r = os.path.dirname(x.root) + '/restored'; subprocess.run(['git', 'clone', '-q', '-b', 'main', os.path.join(c, B[0]), r], check=True, capture_output=True); subprocess.run(['git', '-C', r, 'pull', '-q', '--ff-only', os.path.join(c, B[1]), 'main'], check=True, capture_output=True); self.assertEqual(util.read(r + '/notes/new.md'), 'new'); self.assertIn('nothing new', x.agraph('backup'))


class Pages(Base):
    def shown(self, page='experiments-p1'): return json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', self.x.read(f'pages/{page}/index.html'), re.S)[1])
    def test_experiments_page(self):
        x, p = self.project(); x.agraph('draw'); D = self.shown()['studies']; self.assertEqual(set(D), {'rest-short', 'plan-rest-long'}); self.assertEqual(set(self.shown('experiments-p2')['studies']), {'plan-oven'})
        s = D['rest-short']; self.assertEqual((s['state'], s['title'], len(s['table']), len(s['failed']), len(s['held'])), ('scored', 'Loaf height after short rests', 5, 1, 1)); self.assertIn('9.7 cm', s['result']); self.assertTrue(os.path.exists(f"{x.root}/pages/experiments-p1/{s['figs'][0]['file']}")); self.assertEqual(s['agent'], ['Resting time (P1)', E.PROOF])
        l = D['plan-rest-long']; self.assertEqual((l['state'], l['result'], l['time'], len(l['predicts'])), ('queued', '', None, 1)); h = x.read('pages/experiments-p1/index.html'); self.assertNotRegex(h, '__[A-Z]+__'); self.assertEqual(clean.bad(p, h), []); self.assertIn('yeast makes gas', h)
        self.assertEqual(json.loads(x.read('pages/experiments-p1/data/study/rest-short.json')), s); self.assertIn('experiments-p1/index.html', x.read('pages/agents/index.html')); self.assertEqual(studies.undescribed(p), [])
    def test_plan_becomes_result(self):
        x, p = self.project(); f = 'experiments/results/rest_long/SUMMARY.md'; x.write(f, '# Long rests\nPlan: PLAN_rest_long. After 8 hours 9.1 cm.\n'); x.agraph('draw'); D = self.shown()['studies']; self.assertEqual(set(D), {'rest-short', 'rest-long'}); s = D['rest-long']
        self.assertEqual((s['state'], s['title'], s['result'], len(s['predicts'])), ('result', 'Loaf height after long rests', '', 1)); self.has(studies.undescribed(p), 'STUDY experiments/results/rest_long/SUMMARY.study.md')
        x.write(f[:-3] + '.study.md', 'title: Loaf height after long rests\npaper: P1 and P2\nwhy_P2: The crust too.\nresult: After 8 hours 9.4 cm.\nfigure: ../../../../outside.png | no\nfigure: gone.png\n'); L = studies.undescribed(p); self.has(L, 'NUMBER'); self.assertIn('9.4', ' '.join(L)); self.assertEqual(sum(l.startswith('FIGURE') for l in L), 2)
        x.agraph('draw'); self.assertEqual(self.shown()['studies']['rest-long']['state'], 'scored'); self.assertEqual(self.shown('experiments-p2')['studies']['rest-long']['why'], 'The crust too.')
    def test_closed_results_are_not_shown(self):
        x, p = self.project(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]\n', '[files]\nclosed = ["experiments/results/secret_*"]\n\n[context]\n', 1)); x.write('experiments/results/secret_test/SUMMARY.md', '# Kept back\nPLAN_rest_long gives 7.7\n'); x.agraph('draw')
        self.assertEqual(set(self.shown()['studies']), {'rest-short', 'plan-rest-long'}); self.assertNotIn('Kept back', x.read('pages/experiments-p1/index.html')); self.assertEqual(studies.undescribed(Project(x.root)), [])
    def test_only_changes_are_uploaded(self):
        x, p = self.project(); x.agraph('draw'); n = 'experiments-p1'; F = lambda: next((sorted(f) for q, _, f, _ in web.behind(p) if q == n), []); at = lambda *a: [f'pages/{n}/{k}' for k in a]
        self.assertEqual(F(), at('data/info.json', 'data/study/plan-rest-long.json', 'data/study/rest-short.json', 'figures/rest-short-heights.svg', 'index.html')); web.tell(p, n); x.agraph('uploaded', n, 'v1', ok=0); x.agraph('draw'); self.assertEqual(F(), [])
        w = 'experiments/results/rest_short/SUMMARY.study.md'; x.write(w, x.read(w).replace('8.5', '8.50').replace('result: Loaves', 'result: All loaves')); x.agraph('draw'); self.assertEqual(F(), at('data/info.json', 'data/study/rest-short.json'))
        web.tell(p, n); x.write(w, x.read(w).replace('All loaves', 'Both loaves')); x.agraph('draw'); x.agraph('uploaded', n, 'v2', ok=0); x.agraph('draw'); self.assertEqual(F(), at('data/info.json', 'data/study/rest-short.json'))          # changed while it was being uploaded
    def data(self): return json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', self.x.read('pages/agents/index.html'), re.S)[1])
    def test_agents_page(self):
        x, p = self.project(); agents.look(p); x.agraph('draw'); D = self.data(); A = {a['id']: a for a in D['agents']}; self.assertEqual((A[E.HELPER]['boss'], A[E.WRITER]['boss'], A[E.DIR1]['boss']), (E.WRITER, E.DIR1, 'main')); self.assertEqual(A[E.PROOF]['before'], [E.OLD]); self.assertNotIn('kept back', json.dumps(D)); self.assertEqual([r['at'] for r in D['rounds']], [['writer'], ['director']])
    def test_writer_is_always_shown(self):
        x, p = self.project(); agents.look(p); x.agraph('draw'); A = {a['name']: a for a in self.data()['agents']}; w = A['Writer of Rising of dough']; self.assertEqual((w['id'], w['waits'], A['Helper: text']['boss']), (E.WRITER, 'Waits for its helpers: text.', E.WRITER)); self.assertIn('writes it with helpers', w['plain'])
        c = A['Writer of Crust']; self.assertEqual(c['state'], 'NOBODY'); self.assertIn('Waits for the director', c['waits']); S = json.loads(x.read('agents/pipeline.json')); S.append(dict(step='CRUST-DRAFT', needs=['experiments/results/oven/SUMMARY.md'], done='agents/done/x', say='Crust: a writer can begin')); x.write('agents/pipeline.json', json.dumps(S)); x.agraph('draw'); A = {a['name']: a for a in self.data()['agents']}; self.assertIn('Waits for experiments/results/oven/SUMMARY.md.', A['Writer of Crust']['waits'])
        for name, shown in (('Figures of draft 2', 'Helper: figures'), ('Appendix', 'Helper: appendix'), ('Style of draft 2', 'Helper: style'), ('Section on results', 'Helper: text'), ('Check of numbers', 'Check of numbers'), ('External review', 'External review')): self.assertEqual(graph.helper(name), shown)
    def test_no_personal_data(self):
        x, p = self.project(); u = os.path.expanduser('~'); x.write('agents/oven.md', x.read('agents/oven.md').replace('None yet.', f'{u}/secret/place and somebody{chr(64)}mail.invalid and {x.root}/notes/a.md')); agents.look(p); x.agraph('draw'); h = x.read('pages/agents/index.html'); self.assertNotIn(u, h); self.assertNotIn('mail.invalid', h); self.assertIn('notes/a.md', h); self.assertEqual(clean.bad(p, h), [])
    def test_one_paper_three_papers_none(self):
        x, p = self.project(); t = x.read('agraph.toml').split('[[paper]]')[0]
        for n in (0, 1, 3): x.write('agraph.toml', t + ''.join(f'\n[[paper]]\nkey = "P{i + 1}"\ntitle = "T{i + 1}"\n' for i in range(n))); agents.look(Project(x.root)); self.assertIn('drawn', x.agraph('draw')); self.assertEqual(len(self.data()['papers']), n + 1); self.assertEqual(self.shown('experiments-p1' if n else 'experiments')['info']['links'][-1][0], 'Agents')


if __name__ == '__main__': unittest.main()
