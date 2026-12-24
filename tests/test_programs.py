"""Projects whose agents run in other programs: agents that only report themselves, Codex (invented conversations and an invented command), several programs at once; messages, waits, forbidden commands, style."""
import json, os, re, subprocess, sys, tempfile, time, unittest
from unittest import mock
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.join(R, 'tests'), os.path.join(R, 'example'), os.path.join(R, 'lib')]
import nothing_real
import project as E
from agraph import adapters, agents, commands, events, handover, loop, mail, remind, style, table, util, wait
from agraph.config import Project
MAIN, ONE, TWO, SUB = (f'00000000-0000-4000-8000-0000000000{n}' for n in ('a1', 'b1', 'b2', 'c1'))
CLEAN = {k: v for k, v in os.environ.items() if k not in ('AGRAPH_AGENT', 'CODEX_THREAD_ID', 'CODEX_HOME', 'CLAUDECODE', 'CLAUDE_CODE_SESSION_ID', 'AGRAPH_PROJECT')}


class Base(unittest.TestCase):
    programs = ('files',)
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix='agraph_test_', ignore_cleanup_errors=True); self.addCleanup(d.cleanup); self.root = os.path.realpath(d.name) + '/jam'; e = mock.patch.dict(os.environ, CLEAN, clear=True); e.start(); self.addCleanup(e.stop)
        self.sh(sys.executable, R + '/agraph', 'init', self.root, '--name', 'jam', '--paper', 'P1:Setting of jam', '--no-hooks', *(x for n in self.programs for x in ('--program', n))); self.p = Project(self.root)
    def sh(self, *a, **k): r = subprocess.run(a, stdin=subprocess.DEVNULL, capture_output=True, text=True, **k); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); return r.stdout
    def ag(self, *a, code=0, env=None, data=None):
        r = subprocess.run([sys.executable, R + '/agraph', '--project', self.root, *a], input=data or '', capture_output=True, text=True, cwd=self.root, env={**os.environ, **(env or {})}); self.assertEqual((r.returncode, r.stderr), (code, ''), r.stdout); return r.stdout
    def set(self, text): f = self.root + '/agraph.toml'; util.write(f, util.read(f).replace('[context]\n', text + '\n[context]\n')); self.p = Project(self.root)
    def look(self): self.p = Project(self.root); return {x['name'] or x['id']: x for x in agents.look(self.p)[0]['agents']}
    def notes(self, f): util.write(self.root + '/' + f, E.NOTES.format('x', 'cooks', 'The first jam is cooked.', '1. Cook the second jam with less sugar.', 'None'))
    def told(self, what, text, seconds=20):
        """starts a wait, does something, and expects the wait to end with the text"""
        w = subprocess.Popen([sys.executable, R + '/agraph', '--project', self.root, 'wait', *what], stdout=subprocess.PIPE, text=True); end = time.time() + 10
        while not os.path.exists(self.p.q('waits', f'{w.pid}.json')) and time.time() < end: time.sleep(.1)
        yield; o = w.communicate(timeout=seconds)[0]; self.assertIn(text, o)


class ReportsItself(Base):
    def test_from_the_first_row_to_the_successor(self):
        ag = self.ag; ag('report', 'main', 'working'); self.assertIn('baker-1', ag('agent', 'add', 'Baker (P1)', '--plain', 'Cooks jam', '--role', 'science')); self.assertIn('agraph role science P1', util.read(self.root + '/agents/baker_p1.md'))
        self.assertEqual(self.look()['Baker (P1)']['state'], 'UNKNOWN'); t = ag('launch', 'Baker'); self.assertIn('You are "Baker (P1)"', t); self.assertNotIn('successor', t); self.assertIn('report "Baker (P1)" working', t)
        ag('report', 'Baker', 'working'); x = self.look()['Baker (P1)']; self.assertEqual((x['state'], x['context'], x['summaries']), ('WORKS', None, None)); self.assertIn('context unknown', ag('status')); self.assertIn('still there', ag('launch', 'Baker', code=1))
        self.notes('agents/baker_p1.md'); t = ag('report', 'Baker', 'working', '--context', '71'); self.assertIn('71 % full', t); self.assertNotIn('% full', ag('report', 'Baker', 'working', '--context', '72')); time.sleep(1.1); self.notes('agents/baker_p1.md'); ag('handover', 'ready', 'Baker')
        self.assertIn('SUCCESSOR baker-1', loop.collect(self.p)); ag('report', 'Baker', 'done'); self.assertEqual(self.look()['Baker (P1)']['state'], 'ENDED'); t = ag('launch', 'Baker'); self.assertIn('successor of baker-1', t); self.assertEqual(Project(self.root).named('Baker')['id'], 'baker-2'); self.look(); self.assertEqual(handover.requests(self.p), {})
    def test_reminder_about_notes_and_rules_comes_with_a_report(self):
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'x'); self.notes('agents/baker_p1.md'); self.assertNotIn('is behind', self.ag('report', 'Baker', 'working')); self.look(); f = remind.memory(self.p, 'baker-1'); m = util.load(f, {}); m['since'] -= 2400; t = time.time() - 2400; os.utime(self.root + '/agents/baker_p1.md', (t, t)); m['made'] = os.path.getmtime(self.root + '/agents/baker_p1.md'); util.save(f, m)
        self.look(); util.append(self.root + '/AGENTS.md', '\n99. Label every jar.\n'); self.look(); t = self.ag('report', 'Baker', 'working'); self.assertIn('40 min of work since it was written', t.replace('0h40', '40 min')); self.assertIn('Label every jar', t); self.assertNotIn('is behind', self.ag('report', 'Baker', 'working'))
    def test_silence_is_said_as_what_it_is(self):
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'x'); self.ag('report', 'Baker', 'working'); f = self.p.q('reports', 'baker-1.json'); r = util.load(f, {}); r['time'] -= 3 * 3600; util.save(f, r); t = time.time() - 3 * 3600; os.utime(self.root + '/agents/baker_p1.md', (t, t)); b = loop.collect(self.p); self.assertIn('not watched', b['STALLED baker-1'][0])
    def test_limit_with_its_end(self):
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'x'); self.ag('report', 'Baker', 'limit', '--until', time.strftime('%Y-%m-%dT%H:%M', time.gmtime(time.time() + 3600))); D = agents.look(self.p)[0]; self.assertAlmostEqual(D['limit']['resets'], time.time() + 3600, delta=70); self.assertNotIn('LIMIT', loop.collect(self.p)); self.assertIn('LIMIT', loop.collect(self.p, time.time() + 4000)); self.ag('report', 'Baker', 'working'); self.assertIsNone(agents.look(self.p)[0]['limit'])
        self.assertIn('UTC time', self.ag('report', 'Baker', 'limit', '--until', 'soon', code=1))
    def test_message_ends_a_wait(self):
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'x'); self.ag('report', 'Baker', 'waiting'); g = self.told(('files', 'never', '--agent', 'Baker'), 'Message from the main session'); next(g); self.assertEqual(self.look()['Baker (P1)']['state'], 'WAITS'); self.assertIn('who writes', self.ag('tell', 'Baker', 'Less sugar', code=1)); self.assertIn('delivered', self.ag('tell', 'Baker', 'Less sugar', '--from', 'main')); next(g, None)
        self.assertIn('no messages', self.ag('inbox', 'Baker')); self.assertIn('no agent', self.ag('tell', 'Nobody', 'x', '--from', 'main', code=1)); self.ag('tell', 'main', 'Done', env={'AGRAPH_AGENT': 'baker-1'}); self.assertIn('Message from Baker (P1)', self.ag('inbox', 'main'))
    def test_wait_for_a_short_time(self): self.ag('agent', 'add', 'Baker', '--plain', 'x'); self.set('[checks]\nwait_seconds = 0.2\n'); t = time.time(); self.assertIn('Nothing yet', self.ag('wait', 'files', 'never', '--agent', 'Baker', '--minutes', '0.02')); self.assertLess(time.time() - t, 10); self.assertIn('--then-notify needs', self.ag('wait', 'files', 'never', '--agent', 'Baker', '--then-notify', code=1))
    def test_started_and_notified_by_a_command_of_the_project(self):
        self.set('[programs.files]\nstart = "sh {root}/go.sh start {id} {prompt}"\nnotify = "sh {root}/go.sh notify {id} {prompt}"\n'); util.write(self.root + '/go.sh', 'echo "$1 $2 $AGRAPH_AGENT ${CODEX_THREAD_ID:-none}" >> seen.txt; cat "$3" >> seen.txt\n'); seen = lambda: util.read(self.root + '/seen.txt')
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'x'); self.assertIn('now baker-1', self.ag('launch', 'Baker', env={'CODEX_THREAD_ID': ONE})); self.until(lambda: 'You are "Baker (P1)"' in seen()); self.assertIn('start baker-1 baker-1 none', seen()); self.ag('report', 'Baker', 'waiting'); self.assertIn('loop waits', self.ag('wait', 'files', 'jam.txt', '--agent', 'Baker', '--then-notify'))
        S = []; turn = lambda: wait.serve(self.p, agents.look(self.p)[0], S.append); turn(); self.assertEqual(S, []); util.write(self.root + '/jam.txt', 'x'); f = self.p.q('reports', 'baker-1.json'); r = util.load(f, {}); r['time'] -= 400; util.save(f, r); t = time.time() - 400; os.utime(self.root + '/agents/baker_p1.md', (t, t)); util.write(self.p.q('alive'), '1\n'); turn(); self.assertIn('notified baker-1', S[0]); self.until(lambda: 'All here: jam.txt' in seen()); self.assertEqual(self.look()['Baker (P1)']['state'], 'WORKS'); self.assertEqual(wait.later(self.p), {})
    def until(self, f):
        end = time.time() + 15
        while time.time() < end and not f(): time.sleep(.1)
        self.assertTrue(f())
    def test_wait_says_what_is_wrong_and_what_is_there(self):
        self.ag('agent', 'add', 'Baker', '--plain', 'x'); util.write(self.root + '/a.txt', ''); w = lambda *a, code=0: self.ag('wait', *a, '--agent', 'Baker', code=code); self.assertIn('several names', w('files', 'a.txt b.txt', code=1)); self.assertIn('Is the name right', w('jobs', 'nothing', code=1)); t = w('files', 'a.txt', 'no/b.txt', '--any'); self.assertIn('Here: a.txt', t); self.assertIn('FOLDER DOES NOT EXIST', t)
    def test_long_files_in_parts(self): f = self.root + '/long.md'; util.write(f, '# A\none\n## B\ntwo sugar\n## C\nthree\n'); self.assertIn('## C', self.ag('show', f)); t = self.ag('show', f, 'B'); self.assertIn('two', t); self.assertNotIn('three', t); self.assertIn('4: two sugar', self.ag('show', f, '/Sugar')); self.assertIn('no file', self.ag('show', f + 'x', code=1))
    def test_folder_with_its_own_AGENTS_file(self):
        d = os.path.dirname(self.root) + '/old'; util.write(d + '/AGENTS.md', 'mine\n'); t = self.sh(sys.executable, R + '/agraph', 'init', d, '--program', 'files', '--no-hooks'); self.assertEqual(util.read(d + '/AGENTS.md'), 'mine\n'); self.assertEqual(Project(d)['files.rules'], 'agents/RULES.md'); self.assertIn('## Safety', util.read(d + '/agents/RULES.md')); self.assertIn('Add a line', t)
    def test_main_session_reports_too(self): self.ag('report', 'main', 'working', '--context', '66'); self.assertIn('main', handover.requests(self.p)); self.assertIn('66', self.ag('handover', 'show')); self.assertNotIn('no main session', self.ag('check', code=1))
    def test_page_without_knowledge(self):
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'Cooks jam'); self.ag('draw'); D = json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', util.read(self.root + '/pages/agents/index.html'), re.S)[1]); self.assertIsNone(D['agents'][0]['context'])
    def test_reload_is_whole(self): util.write(self.root + '/agents/main_session.md', '# x\n' + 'y ' * 9000 + 'the end'); self.assertIn('the end', self.ag('reload'))
    def test_forbidden(self):
        refused = ['git push', 'cd x && git -C y push origin main', 'kubectl delete job a', 'A=1 kubectl -n x delete pod/b', 'kubectl exec deploy/h -- rm -r /data/x', 'kubectl exec deploy/h -- sh -c "rm /data/x"', 'true; sudo git push', 'x=$(git push)']; fine = ['git commit -m "do not push"', "grep 'git push' notes.md", 'kubectl get jobs', 'kubectl exec deploy/h -- ls /data', 'cat <<E\ngit push\nE', 'git stash']
        for c in refused: self.assertTrue(commands.reason(self.p, c), c)
        for c in fine: self.assertEqual(commands.reason(self.p, c), '', c)
        self.assertIn('not allowed', self.ag('allowed', 'git push', code=1)); self.assertIn('allowed', self.ag('allowed', 'ls')); self.set('[forbidden]\nallow = [\'^git push backup\']\n[[forbidden.refuse]]\ncommand = \'rm\\s+-r\'\nwhy = "deleting folders"\n'); self.assertEqual(commands.reason(self.p, 'git push backup'), ''); self.assertEqual(commands.reason(self.p, 'rm -r x'), 'deleting folders')
    def test_a_push_is_found_afterwards(self):
        g = lambda *a: self.sh('git', '-C', self.root, *a); g('config', 'user.name', 'x'); g('config', 'user.email', 'x@example.org'); g('add', 'STATE.md'); g('commit', '-qm', 'x'); self.assertEqual(commands.found(self.p), {}); g('update-ref', 'refs/remotes/origin/main', 'HEAD'); self.assertIn('PUSH origin/main', commands.found(self.p)); self.ag('allowed', '--accept'); self.assertEqual(commands.found(self.p), {})
    def test_style(self):
        f = self.root + '/experiments/results/set/SUMMARY.study.md'; util.write(f, 'title: How sugar shapes jam\nresult: Sugar plays a pivotal role.\n'); t = self.ag('style', code=1); self.assertIn('begins like a headline', t); self.assertIn('pivotal', t); self.assertTrue([k for k in loop.collect(self.p) if k.startswith('STYLE')]); util.write(f, 'title: Sugar and setting time\nresult: Jam with 60 % sugar set in 8 minutes, jam with 40 % in 20.\n'); self.assertIn('nothing found', self.ag('style'))


CODEX = '''#!PYTHON
import json, os, sys, time
a = sys.argv[1:]; here = os.path.dirname(os.path.abspath(__file__)); text = sys.stdin.read() if a[0] == 'exec' else a[a.index('--message') + 1]
open(here + '/calls', 'a').write(json.dumps([a, text, sorted(k for k in os.environ if k in ('AGRAPH_AGENT', 'CLAUDECODE', 'CODEX_THREAD_ID'))]) + '\\n')
if a[0] == 'exec' and 'resume' not in a: print(json.dumps({'type': 'thread.started', 'thread_id': 'NEW'}), flush=True)
'''


class Codex(Base):
    programs = ('codex',)
    def setUp(self):
        super().setUp(); self.home = os.path.dirname(self.root) + '/codex_home'; self.cmd = os.path.dirname(self.root) + '/codex'; util.write(self.cmd, CODEX.replace('PYTHON', sys.executable).replace('NEW', TWO)); os.chmod(self.cmd, 0o755); self.set(f'[programs.codex]\nhome = "{self.home}"\ncommand = "{self.cmd}"\n')
        self.talk(MAIN); self.ag('main', 'this', env={'CODEX_THREAD_ID': MAIN}); self.assertEqual(self.p.main_ids('codex'), [MAIN])
    def file(self, i): return f'{self.home}/sessions/2030/01/31/rollout-2030-01-31T12-00-00-{i}.jsonl'
    def say(self, i, *L, silent=0):
        os.makedirs(os.path.dirname(self.file(i)), exist_ok=True); util.append(self.file(i), ''.join(json.dumps(dict(timestamp=E.iso(time.time() - 60 * silent), type=k, payload=x)) + '\n' for k, x in L)); t = time.time() - 60 * silent; os.utime(self.file(i), (t, t))
    def talk(self, i, parent=None, **k): self.say(i, ('session_meta', dict(id=i, cwd=self.root, timestamp=E.iso(time.time() - 3600), **({'parent_thread_id': parent} if parent else {}), **k)), ('event_msg', dict(type='task_started', model_context_window=95000)), ('event_msg', dict(type='user_message', message='You cook jam. Go on.')))
    def tokens(self, n, **k): return 'event_msg', dict(type='token_count', info=dict(last_token_usage=dict(total_tokens=n), model_context_window=95000), **k)
    def lock(self, i):
        os.makedirs(self.home + '/thread-writer-locks', exist_ok=True); import fcntl; h = open(f'{self.home}/thread-writer-locks/{i}.lock', 'w'); fcntl.flock(h, fcntl.LOCK_EX); self.addCleanup(h.close); return h
    def calls(self): return [json.loads(l) for l in util.read(os.path.dirname(self.root) + '/calls').splitlines()]
    def test_what_it_sees(self):
        self.talk(ONE); self.say(ONE, self.tokens(45000)); self.talk(SUB, ONE, agent_nickname='Taster'); self.talk(TWO); self.ag('agent', 'add', 'Baker (P1)', ONE, '--plain', 'x'); A = self.look(); self.assertEqual((A['Baker (P1)']['state'], A['Baker (P1)']['context']), ('WORKS', 50)); self.assertEqual(A[SUB]['what'], 'Taster'); self.assertNotIn(TWO, A)          # a thread of something else is not taken in
        self.say(ONE, ('event_msg', dict(type='task_complete')), silent=10); self.say(SUB, ('event_msg', dict(type='task_complete')), silent=10); self.assertEqual(self.look()['Baker (P1)']['state'], 'STALLED'); self.assertIn('not needed', self.ag('report', 'Baker', 'working'))
    def test_reminder_beside_a_result(self):
        self.talk(ONE); self.say(ONE, self.tokens(20000)); self.ag('agent', 'add', 'Baker (P1)', ONE, '--plain', 'x'); self.look(); self.say(ONE, self.tokens(40000)); self.look(); h = lambda i: subprocess.run(['sh', '-c', adapters.first(self.p).hooks.command('tool')], input=json.dumps(dict(session_id=i, hook_event_name='PostToolUse', cwd=self.root)), capture_output=True, text=True).stdout
        self.assertEqual(h(MAIN), ''); self.assertIn('baker_p1.md is behind', h(ONE)); self.assertEqual(h(ONE), '')
    def test_limit(self): self.talk(ONE); self.ag('agent', 'add', 'Baker (P1)', ONE, '--plain', 'x'); t = round(time.time()) + 900; self.say(ONE, self.tokens(100, rate_limits=dict(primary=dict(resets_at=t))), ('event_msg', dict(type='task_complete', error=dict(codex_error_info='usage_limit_exceeded')))); D = agents.look(self.p)[0]; self.assertEqual((D['agents'][0]['state'], D['limit']['resets']), ('LIMIT', t))
    def test_process_gone_in_the_middle(self): self.talk(ONE); self.say(ONE, silent=5); self.ag('agent', 'add', 'Baker', ONE, '--plain', 'x'); os.makedirs(self.home + '/thread-writer-locks'); self.assertEqual(self.look()['Baker']['state'], 'STOPPED'); self.lock(ONE); self.assertEqual(self.look()['Baker']['state'], 'WORKS')
    def test_launch_then_message(self):
        self.ag('agent', 'add', 'Baker (P1)', '--plain', 'x'); self.assertIn(TWO, self.ag('launch', 'Baker', env={'AGRAPH_AGENT': 'x-1', 'CLAUDECODE': '1'})); a, text, env = self.calls()[0]; self.assertEqual(env, []); self.assertIn('--sandbox', a); self.assertIn('You are "Baker (P1)"', text); self.assertNotIn('Nobody sees', text); self.assertEqual(Project(self.root).named('Baker')['id'], TWO)
        self.talk(TWO); self.say(TWO, ('event_msg', dict(type='task_complete')), silent=10); self.ag('tell', 'Baker', 'Less sugar', env={'CODEX_THREAD_ID': MAIN}); S = []; wait.serve(self.p, agents.look(self.p)[0], S.append); self.assertIn('notified ' + TWO, S[0]); a, text, _ = self.calls()[1]; self.assertIn('resume', a); self.assertIn('Message from the main session', text); wait.serve(self.p, agents.look(self.p)[0], S.append); self.assertEqual(len(S), 1)
    def test_open_thread_gets_a_queued_message(self): self.talk(ONE); self.lock(ONE); self.p = Project(self.root); a = adapters.first(self.p); self.assertTrue(a.notify(ONE, 'hello')[0]); self.assertEqual(self.calls()[0][:2], [['queue', '--thread', ONE, '--message', 'hello'], 'hello'])
    def test_the_loop_waits_instead(self):
        self.talk(ONE); self.say(ONE, ('event_msg', dict(type='task_complete')), silent=10); self.ag('agent', 'add', 'Baker', ONE, '--plain', 'x'); self.assertIn('notifies you', self.ag('wait', 'files', 'jam.txt', '--agent', 'Baker', '--then-notify')); util.write(self.p.q('alive'), '1\n'); self.assertEqual(self.look()['Baker']['state'], 'WAITS'); S = []; wait.serve(self.p, agents.look(self.p)[0], S.append); self.assertEqual(S, []); util.write(self.root + '/jam.txt', ''); wait.serve(self.p, agents.look(self.p)[0], S.append); self.assertIn('All here: jam.txt', self.calls()[0][1])
    def test_hooks(self):
        self.ag('hooks', '--install', '--agreed'); f = self.root + '/.codex/hooks.json'; self.assertIn('PreToolUse', util.load(f, {})['hooks']); self.assertIn('all there', self.ag('hooks')); a = adapters.first(self.p); commands.words(self.p)
        def hook(kind, **d): r = subprocess.run(['sh', '-c', a.hooks.command(kind)], input=json.dumps(dict(dict(session_id=MAIN, cwd=self.root, hook_event_name='E'), **d)), capture_output=True, text=True); self.assertEqual((r.returncode, r.stderr), (0, '')); return json.loads(r.stdout)['hookSpecificOutput'] if r.stdout else {}
        self.assertEqual(hook('command', tool_input=dict(command='git push'))['permissionDecision'], 'deny'); self.assertEqual(hook('command', tool_input=dict(command='ls')), {}); self.assertEqual(hook('command', session_id=TWO, tool_input=dict(command='git push')), {}); self.assertIn('git push', util.read(self.p.q('forbidden.log')))
        self.talk(ONE); self.ag('agent', 'add', 'Baker', ONE, '--plain', 'x'); self.ag('tell', 'Baker', 'Less sugar', '--from', 'main'); self.assertEqual(hook('tool'), {}); self.assertIn('Less sugar', hook('tool', session_id=ONE)['additionalContext']); self.assertEqual(hook('tool', session_id=ONE), {}); self.assertIn('jam', hook('session', source='compact')['additionalContext']); self.assertIn('not for something', hook('spawn')['additionalContext'])
        util.write(self.p.q('agents.json'), '{}'); hook('stopped', agent_id=ONE); end = time.time() + 15
        while time.time() < end and util.load(self.p.q('agents.json'), {}) == {}: time.sleep(.1)
        self.assertTrue(util.load(self.p.q('agents.json'), {})['agents']); self.assertEqual(util.read(self.p.q('errors.txt')), '')


class Several(Base):
    programs = ('claude_code', 'codex')
    def test_rules_at_the_start_of_an_agent(self):
        self.ag('main', ONE); p = self.p; C, D = adapters.used(p)[:2]; e = dict(session=ONE, agent=E.aid(9), cwd=self.root)
        with mock.patch.object(events, 'changed'): self.assertIn('## Safety', events.handle(p, C, 'started', e)[1]); self.ag('main', TWO, '--program', 'codex'); self.assertIsNone(events.handle(p, D, 'started', dict(e, session=TWO)))          # Codex shows AGENTS.md by itself
    def test_each_agent_belongs_to_its_program(self):
        self.ag('agent', 'add', 'A', E.aid(1), '--plain', 'x'); self.ag('agent', 'add', 'B', ONE, '--plain', 'x'); self.ag('agent', 'add', 'C', '--plain', 'x'); p = Project(self.root); self.assertEqual([adapters.of(p, r['id']).name for r in p.table()], ['claude_code', 'codex', 'files']); self.assertIn('no id of an agent', self.ag('agent', 'add', 'D', 'what?', '--plain', 'x', code=1))
        t = self.ag('launch', 'C'); self.assertIn('Agent tool', t); self.assertIn('agent replace "C"', t); self.assertIn('not among the programs', self.ag('launch', 'C', '--program', 'other', code=1)); self.assertIn('SendMessage', self.ag('role', 'main', '--program', 'claude_code') + self.ag('programs'))
        self.ag('main', ONE, '--program', 'codex'); self.assertEqual((p.main_ids('codex'), p.main_ids('claude_code')), ([ONE], []))


if __name__ == '__main__': unittest.main()
