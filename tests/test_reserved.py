"""Test data that is kept back: a job without a plan is stopped before it reads, a job with a plan written beforehand opens it once, a plan changed afterwards is said. Real small jobs on this machine."""
import json, os, sys, time, unittest
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.join(R, 'tests')]
import test_all as T
from test_all import jobqueue, loop, util
from agraph.config import Project
tearDownModule = T.tearDownModule
SCORE = 'import json, sys\nprint("found", json.load(open(sys.argv[1]))["height"])\n'
PLAN = 'experiments/plans/PLAN_oven.md'


class Reserved(T.Base):
    def setUp(self):
        super().setUp(); x, _ = self.project(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]\n', '[reserved]\nfiles = ["data/test/*"]\n\n[context]\n')); self.p = Project(x.root); x.write('data/test/oven.json', '{"height": 9}'); x.write('data/fit/oven.json', '{"height": 7}'); x.write('code/score.py', SCORE); x.write('queue/2_resting.txt', '')
        x.write(PLAN, x.read(PLAN) + 'Opens reserved data: data/test/oven.json\n')
    def job(self, name, cmd):
        """runs one job of the queue -> (how it ended, its log)"""
        self.x.write('queue/3_oven.txt', self.x.read('queue/3_oven.txt') + f'job {name} : {cmd}\n'); end = time.time() + 40; s = lambda: util.load(self.p.q('state.json'), {}).get(name)
        while time.time() < end and s() not in ('ok', 'failed', 'refused'): jobqueue.turn(self.p); time.sleep(.2)
        return s(), self.x.read(f'queue/logs/{name}.log')
    def test_without_a_plan_nothing_is_read(self):
        how, t = self.job('oven-a', f'{sys.executable} code/score.py data/test/oven.json'); self.assertEqual(how, 'failed'); self.assertIn('without a plan', t); self.assertIn('exit 13', t); self.assertNotIn('found 9', t); self.assertFalse(os.path.isdir(self.p.q('opened')))
        self.assertIn('found 7', self.job('oven-b', f'{sys.executable} code/score.py data/fit/oven.json')[1])          # other data is free
    def test_once_with_a_plan(self):
        run = f'AGRAPH_PLAN={PLAN} {sys.executable} code/score.py data/test/oven.json'; how, t = self.job('oven-a', f'{run} && {run}'); self.assertEqual((how, t.count('found 9')), ('ok', 2)); r = json.loads(self.x.read('queue/opened/data_test_oven.json.json')); self.assertEqual((r['job'], r['plan']), ('oven-a', PLAN)); self.assertEqual(os.listdir(self.p.q('opened')), ['data_test_oven.json.json'])
        how, t = self.job('oven-b', run); self.assertEqual(how, 'failed'); self.assertIn('opened already', t); self.assertIn('by the job oven-a', t); self.assertNotIn('found 9', t)
        self.hasnot(self.check(), 'PLAN'); old = self.x.read(PLAN); self.x.write(PLAN, old + 'Prediction: something else.\n'); self.has(self.check(), 'PLAN data/test/oven.json'); self.x.write(PLAN, old); self.hasnot(self.check(), 'PLAN')
    def test_a_plan_that_does_not_name_the_file(self): self.x.write('data/test/rest.json', '{"height": 9}'); how, t = self.job('oven-a', f'AGRAPH_PLAN={PLAN} {sys.executable} code/score.py data/test/rest.json'); self.assertEqual(how, 'failed'); self.assertIn('does not name data/test/rest.json', t); self.assertNotIn('found', t)
    def test_not_caught_by_the_program_and_seen_in_its_children(self):
        self.x.write('code/hide.py', 'import subprocess, sys\ntry: open("data/test/oven.json")\nexcept BaseException: pass\nprint("went on")\n'); self.assertNotIn('went on', self.job('oven-a', f'{sys.executable} code/hide.py')[1])
        self.x.write('code/child.py', f'import subprocess, sys\nprint("child", subprocess.run([sys.executable, "code/score.py", "data/fit/../test/oven.json"]).returncode)\n'); self.assertIn('child 13', self.job('oven-b', f'{sys.executable} code/child.py')[1])
    def test_a_sitecustomize_of_the_installation_still_runs(self): self.x.write('own/sitecustomize.py', 'import builtins; builtins.OWN = "own part"\n'); self.assertIn('own part', self.job('oven-a', f'PYTHONPATH=$PYTHONPATH:own {sys.executable} -c "print(OWN)"')[1])
    def test_nothing_is_set_without_reserved_files(self): self.x.write('agraph.toml', self.x.read('agraph.toml').replace('files = ["data/test/*"]', 'files = []', 1)); self.p = Project(self.x.root); self.assertIn('none', self.job('oven-a', 'echo ${AGRAPH_RESERVED:-none}')[1])


if __name__ == '__main__': unittest.main()
