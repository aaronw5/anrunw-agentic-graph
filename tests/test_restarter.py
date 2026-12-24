"""The restart of agents: who gets which alert when the table has a Restarter, its wait, "agraph agent later", reminders about notes and changed rules, the snapshot before a compaction. Invented conversations, no Claude Code, no network."""
import json, os, stat, subprocess, sys, time, unittest
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.join(R, 'tests')]
import test_all as T
from test_all import E, adapters, agents, alerts, handover, loop, util
from agraph import remind, snapshot
from agraph.config import Project
tearDownModule = T.tearDownModule
RE, OTHER = E.RESTARTER, E.aid(21)


class Base(T.Base):
    restarter = True
    def setUp(self):
        super().setUp(); x, _ = self.project(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]\n', '[checks]\nwait_seconds = 0.2\n\n[context]\n')); self.p = Project(x.root); util.write(self.p.q('alive'), '1\n')
        if self.restarter: E.restarter(x)
        agents.look(self.p)
    def full(self, i, n=63, **k): self.x.say(i, E.turn(n, 'Bash', **k))
    def end(self, i): self.x.say(i, E.turn(60, 'SubagentHandback', dict(message='HANDOVER')))
    def to(self, key, now=None): b = self.check(now); self.has(b, key); return next(v[1] for k, v in b.items() if k.startswith(key))
    def older(self, f, minutes): t = time.time() - 60 * minutes; os.utime(os.path.join(self.x.root, f), (t, t))
    def hook(self, kind, env=None, session=E.SESSION, **d):
        r = subprocess.run(['sh', '-c', adapters.first(self.p).hooks.command(kind)], input=json.dumps(dict(dict(session_id=session, hook_event_name='PostToolUse', cwd=self.x.root), **d)), capture_output=True, text=True, env={**os.environ, **(env or {})}); self.assertEqual((r.returncode, r.stderr), (0, ''))
        return json.loads(r.stdout)['hookSpecificOutput']['additionalContext'] if r.stdout.strip() else ''


class Receivers(Base):
    def test_handover_goes_to_the_restarter(self):
        x = self.x; self.wait('restart'); self.older('agents/oven.md', 5); self.full(E.CRUST); self.assertEqual(self.to('PREPARE ' + E.CRUST), 'restart'); self.assertEqual(self.to('LATE ' + E.CRUST, T.when(31)) if self.told(E.CRUST) else '', 'restart')
        time.sleep(1.1); x.write('agents/oven.md', x.read('agents/oven.md') + '- ready\n'); x.agraph('handover', 'ready', 'Oven heat (P2)', ok=0); self.assertEqual(self.to('SUCCESSOR ' + E.CRUST), 'restart'); own = x.read('queue/alerts_restart.txt')
        for w in ('PREPARE', 'LATE', 'SUCCESSOR'): self.assertIn(w, own); self.assertNotIn(w, self.said())
    def told(self, i): f = handover.file(self.p, i); r = util.load(f, {}); r['told'] = time.time(); util.save(f, r); return True
    def test_operations_and_directors_too(self):
        for i in (E.OPS, E.DIR1): self.end(i); self.assertEqual(self.to('ENDED ' + i), 'restart')
    def test_nobody_has_followed(self):
        self.end(E.DIR2); self.assertEqual(self.to('ENDED ' + E.DIR2), 'restart'); self.assertNotIn('ENDED', self.said()); b = self.check(T.when(16)); self.assertEqual(b['NO_SUCCESSOR ' + E.DIR2][1], 'restart+main'); self.hasnot(b, 'ENDED'); self.assertIn('NO_SUCCESSOR', self.x.read('queue/alerts_main.txt')); self.assertIn('NO_SUCCESSOR', self.x.read('queue/alerts_restart.txt'))
    def test_its_own_successor_comes_from_the_main_session(self):
        self.full(RE); self.assertEqual(self.to('PREPARE ' + RE), 'main'); self.end(RE); self.assertEqual(self.to('ENDED ' + RE), 'main'); self.assertEqual(self.to('NO_SUCCESSOR ' + RE, T.when(16)), 'main'); self.assertEqual(self.x.read('queue/alerts_restart.txt'), '')
    def test_stopped_and_limit(self):
        x = self.x; x.say(E.CRUST, E.interrupted(), silent=5); self.assertEqual(self.to('STOPPED ' + E.CRUST), 'restart'); x.say(E.CRUST, E.user()); x.say(RE, E.interrupted(), silent=5); self.assertEqual(self.to('STOPPED ' + RE), 'main'); x.say(RE, E.turn(9, end=True)); self.wait('restart'); t = time.time()
        for i in (E.DIR1, E.CRUST): x.say(i, E.limit(round(t + 600)))
        self.assertEqual(self.to('LIMIT', t + 1200), 'restart'); x.say(RE, E.limit(round(t + 600))); self.assertEqual(self.to('LIMIT', t + 1200), 'main')          # stopped itself, it can notify nobody
    def test_restarter_that_does_not_wait(self): self.x.say(RE, E.turn(9, end=True), silent=10); self.assertEqual(self.to('STALLED ' + RE), 'main')
    def test_full_helper_is_no_matter_of_the_restarter(self): self.full(E.HELPER, 70); self.assertEqual(self.to('HELPER ' + E.HELPER), 'ops')
    def test_who_works_for_whom(self): t = self.x.agraph('prompt', 'Oven heat (P2)', ok=0); self.assertIn('You work for Director (P2), whoever started you', t); self.assertIn('You work for the main session', self.x.agraph('prompt', 'Director (P2)', ok=0))


class Wait(Base):
    def test_what_came_between_two_waits(self):
        a = lambda k: alerts.update(self.p, {f'X {k}': (f'X {k} for the Restarter', 'restart')}); w = self.wait('restart'); a('one'); self.assertEqual(w.wait(15), 0); t = w.communicate()[0]; self.assertIn('X one', t); a('two'); w = self.x.background('wait', 'restart'); self.W.append(w); self.assertEqual(w.wait(15), 0); t = w.communicate()[0]; self.assertIn('X two', t); self.assertNotIn('X one', t)
        w = self.wait('restart'); time.sleep(1); self.assertIsNone(w.poll())          # nothing new: it goes on waiting
    def test_what_is_for_others_does_not_end_it(self): w = self.wait('restart'); alerts.update(self.p, {'X 1': ('X one', 'ops+main')}); time.sleep(4); self.assertIsNone(w.poll())


class Later(Base):
    def test_files(self):
        x = self.x; self.assertIn('oven.txt', x.agraph('agent', 'later', 'Oven heat (P2)', 'files', 'oven.txt', ok=0)); self.end(E.CRUST); b = self.check(T.when(30)); self.hasnot(b, 'ENDED ' + E.CRUST); self.hasnot(b, 'NO_SUCCESSOR ' + E.CRUST); self.hasnot(b, 'START'); self.assertIn('its next agent starts after files oven.txt', x.agraph('status'))
        x.write('oven.txt', 'x'); self.assertEqual(self.to('START ' + E.CRUST), 'restart'); self.hasnot(self.check(), 'ENDED ' + E.CRUST); x.begin(OTHER, 'Oven heat', 'You go on.', None, 1); self.full(OTHER, 5); x.agraph('agent', 'replace', 'Oven heat (P2)', OTHER, ok=0); b = self.check(); self.hasnot(b, 'START'); self.hasnot(b, 'ENDED')
    def test_jobs(self):
        x = self.x; self.assertIn('Is the name right', x.agraph('agent', 'later', 'Oven heat', 'jobs', 'oven-1', ok=1)); util.save(self.p.q('state.json'), {'oven-1': 'submitted', 'oven-2': 'ok'}); x.agraph('agent', 'later', 'Oven heat', 'jobs', 'oven-1', 'oven-2', ok=0); self.end(E.CRUST); self.hasnot(self.check(), 'START')
        util.save(self.p.q('state.json'), {'oven-1': 'failed', 'oven-2': 'ok'}); b = self.check(); self.assertIn('oven-1 failed', b['START ' + E.CRUST][0])          # a failed job has ended too
    def test_not_while_the_agent_is_still_at_work(self): x = self.x; x.write('oven.txt', 'x'); x.agraph('agent', 'later', 'Oven heat', 'files', 'oven.txt', ok=0); self.full(E.CRUST, 20); self.hasnot(self.check(), 'START')
    def test_ready_needs_a_first_step(self):
        x = self.x; N = lambda state, step: x.write('agents/oven.md', E.NOTES.format('Oven', 'heat', state, step, 'None')); r = lambda ok: x.agraph('handover', 'ready', 'Oven heat (P2)', ok=ok); N('Three loaves are baked.', ''); self.assertIn('no first step under Next', r(1)); N('', '1. Bake the loaves at 250 degrees.'); self.assertIn('nothing under State', r(1)); N('Three loaves are baked.', '1. Bake the loaves at 250 degrees.'); r(0)


class Reminders(Base):
    """Notes that are behind, changed rules, the request to hand over: said beside the next tool result of the agent concerned, to nobody else."""
    def look(self, minutes=0): return agents.look(self.p, T.when(minutes))
    def waiting(self, i): return util.load(remind.file(self.p, i), {})
    def test_request_comes_again_with_its_number(self):
        self.full(E.CRUST); self.look(); t = self.hook('tool', agent_id=E.CRUST); self.assertIn('63 % full', t); self.assertNotIn('Reminder', t); self.assertEqual(self.hook('tool', agent_id=E.CRUST), ''); f = handover.file(self.p, E.CRUST); r = util.load(f, {}); r['told'] -= 601; util.save(f, r); self.assertIn('Reminder 2.', self.hook('tool', agent_id=E.CRUST))
        self.x.agraph('handover', 'later', 'Oven heat (P2)', 'a scoring', ok=0); r = util.load(f, {}); r['told'] -= 601; util.save(f, r); self.assertEqual(self.hook('tool', agent_id=E.CRUST), '')          # it has said that it needs time
    def test_notes_behind_by_share(self):
        self.look(); self.full(E.CRUST, 31); self.look(); self.assertEqual(self.waiting(E.CRUST), {}); self.full(E.CRUST, 33); self.look(); self.assertEqual(self.hook('tool', agent_id=E.DIR1), ''); t = self.hook('tool', agent_id=E.CRUST); self.assertIn('agents/oven.md is behind (11 % of your context used', t); self.assertIn('oven_details.md', t); self.assertIn('no handover', t)
        self.look(); self.assertEqual(self.hook('tool', agent_id=E.CRUST), ''); self.look(11); self.assertIn('is behind', self.hook('tool', agent_id=E.CRUST))          # again after remind_minutes
        time.sleep(1.1); self.x.write('agents/oven.md', self.x.read('agents/oven.md') + '- more\n'); self.look(25); self.assertEqual(self.waiting(E.CRUST), {})
    def test_a_reminder_not_yet_said_goes_when_the_file_is_written(self): self.look(); self.full(E.CRUST, 40); self.look(); self.assertIn('notes', self.waiting(E.CRUST)); time.sleep(1.1); self.x.write('agents/oven.md', self.x.read('agents/oven.md') + '- more\n'); self.look(); self.assertEqual(self.waiting(E.CRUST), {})
    def test_notes_behind_by_time(self): self.look(); self.full(E.CRUST, 24); self.look(31); self.assertEqual(self.waiting(E.CRUST), {}); self.full(E.CRUST, 26); self.look(31); self.assertIn('of work since', self.waiting(E.CRUST)['notes'])          # time alone is not enough: hardly anything was done
    def test_above_the_share_only_the_request(self): self.look(); self.full(E.CRUST, 64); self.look(); self.assertEqual(self.waiting(E.CRUST), {}); self.assertIn('hand over', self.hook('tool', agent_id=E.CRUST))
    def test_main_session_behind_the_words_of_the_user(self):
        x = self.x; self.older('agents/main_session.md', 5); x.say('main', E.user('Use rye flour as well.', side=False)); self.look(); self.assertEqual(self.waiting('main'), {}); self.look(31); self.assertEqual(self.hook('tool', agent_id=E.CRUST), ''); t = self.hook('tool'); self.assertIn('messages of the user since it was written: 2', t); self.assertIn('main_session.md is behind', t)
        self.look(60); self.assertIn('notes', self.waiting('main')); x.write('agents/main_session.md', x.read('agents/main_session.md') + '- rye\n', time.time() + 5); self.look(62); self.assertEqual(self.waiting('main'), {})
    def test_changed_rule_once_to_each_running_agent(self):
        x = self.x; self.look(); f = 'AGENTS.md'; t = x.read(f); x.write(f, t + '\n99. Weigh the flour twice.\n'); self.look(); self.assertIn('rules', self.waiting(E.DIR1)); a = self.hook('tool', agent_id=E.CRUST); self.assertIn('99. Weigh the flour twice.', a); self.assertEqual(len(a.splitlines()), 2); self.assertIn('Weigh', self.hook('tool')); self.look(); self.assertEqual(self.hook('tool', agent_id=E.CRUST), ''); self.assertIn('Weigh', self.hook('tool', agent_id=E.DIR1))
        x.write(f, t + '\n98. Weigh the flour twice.\n'); self.look(); self.assertEqual({i for i in (E.CRUST, E.DIR1, 'main') if self.waiting(i)}, set())          # a new number is no change
    def test_new_agent_has_the_rules_from_its_start(self):
        x = self.x; self.look(); x.write('AGENTS.md', x.read('AGENTS.md') + '\n99. Weigh the flour twice.\n'); x.begin(OTHER, 'Oven heat', 'You go on.', None, 1); self.full(OTHER, 5); x.agraph('agent', 'replace', 'Oven heat (P2)', OTHER, ok=0); self.assertIn('Weigh', self.hook('started', agent_id=OTHER)); self.look(); self.assertEqual(self.waiting(OTHER), {}); self.assertIn('rules', self.waiting(E.DIR1))
    def test_python_starts_only_for_the_agent_concerned(self):
        d = self.x.root + '/bin'; self.x.write('bin/python3', f'#!/bin/sh\necho x >> "{d}/calls"\nexec "{sys.executable}" "$@"\n'); os.chmod(d + '/python3', stat.S_IRWXU); env = dict(PATH=d + ':' + os.environ['PATH']); n = lambda: self.x.read('bin/calls').count('x'); go = lambda **k: self.hook('tool', env, **k); go(agent_id=E.CRUST); go(); self.assertEqual(n(), 0)
        self.look(); self.full(E.CRUST, 40); self.look(); go(agent_id=E.DIR1); go(); self.assertEqual(n(), 0); self.assertIn('is behind', go(agent_id=E.CRUST)); self.assertEqual(n(), 1); go(agent_id=E.CRUST); self.assertEqual(n(), 1)
    def test_paused(self): self.look(); self.x.agraph('pause', ok=0); self.full(E.CRUST, 40); self.look(); self.assertEqual(self.waiting(E.CRUST), {})


class Snapshot(Base):
    def test_before_a_compaction_and_after_it(self):
        x = self.x; self.older('agents/main_session.md', 5); x.say('main', E.user('Use rye flour as well, key ' + 'gh' + 'p_' + 'c' * 36, side=False), E.turn(50, 'SendMessage', dict(to=E.DIR1, message='The user wants rye flour.'), side=False)); os.makedirs(self.p.q(), exist_ok=True)
        if os.path.exists(snapshot.file(self.p)): os.remove(snapshot.file(self.p))
        self.assertEqual(self.hook('compact', agent_id=E.CRUST), ''); self.assertFalse(os.path.exists(snapshot.file(self.p))); self.assertEqual(self.hook('compact'), ''); s = x.read('queue/main_snapshot.md'); self.assertIn('* ', s); self.assertIn('Use rye flour as well', s); self.assertNotIn('ccccc', s); self.assertIn('The user wants rye flour.', s); self.assertIn('Oven heat (P2)', s); self.assertIn('messages of the user since then: 2', s)
        a, b = self.hook('session', source='compact'), self.hook('snapshot', source='compact'); self.assertIn('You are the main session of bread', a); self.assertEqual(b.strip().splitlines()[1:], s.strip().splitlines()[1:]); self.assertEqual(self.hook('snapshot', agent_id=E.CRUST, source='compact'), '')
    def test_long_messages_stay_below_what_a_hook_may_print(self): self.x.say('main', *[E.user(f'Message {n}. ' + 'flour ' * 180, side=False) for n in range(20)]); self.hook('compact'); t = self.hook('snapshot', source='compact'); self.assertLess(len(t), 10000); self.assertIn('Message 19.', t); self.assertIn('## Agents', t)
    def test_the_loop_writes_it_too(self): loop.main(self.p, once=True); self.assertIn('Which resting time', self.x.read('queue/main_snapshot.md'))


class Without(Base):
    """Agents nobody can watch: the reminder comes with their own report or at the end of a wait."""
    restarter = False
    def test_at_the_end_of_a_wait(self): self.full(E.CRUST, 22); agents.look(self.p); w = self.wait('files', 'x.txt', '--agent', 'Oven heat (P2)'); self.full(E.CRUST, 40); agents.look(self.p); time.sleep(1); self.assertIsNone(w.poll()); self.x.write('x.txt', ''); self.assertEqual(w.wait(15), 0); t = w.communicate()[0]; self.assertIn('All here: x.txt', t); self.assertIn('is behind', t)
    def test_without_a_restarter_the_main_session_gets_it(self): self.end(E.CRUST); self.assertEqual(self.to('ENDED ' + E.CRUST), 'main'); self.assertEqual(self.x.read('queue/alerts_restart.txt'), '')


if __name__ == '__main__': unittest.main()
