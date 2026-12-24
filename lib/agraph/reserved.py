"""Test data that is kept back. The rule: develop, fit and choose on validation data; the test data is opened once, by one job, with a plan stored before.
  agraph.toml    [reserved] files = ["data/test/*"]     (patterns, relative to the project folder; the test data lies in files of its own)
  the plan       a line  Opens reserved data: data/test/heights.json
  the queue      job oven-test cpu=1 : AGRAPH_PLAN=experiments/plans/PLAN_oven.md python3 code/score.py
Every Python program of a job on this machine is watched (in_jobs/sitecustomize.py). One that opens such a file without the plan, or after another job has opened it, is stopped before it has read anything, exit code 13.
Who has opened what: queue/opened/. Alert PLAN: a plan was changed after its test data was opened.
What it is not: a lock. A program started by hand is not watched, nor are jobs on a cluster, unless its job file puts in_jobs/ into PYTHONPATH and sets the three variables (docs/EXPERIMENTS.md)."""
import glob, hashlib, os
from . import util
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'in_jobs')


def environment(p, name):
    """What a job on this machine gets on top of its environment"""
    if not p['reserved.files']: return {}
    f = p.q('reserved.json'); util.save(f, dict(root=p.root, files=p['reserved.files'], opened=p.q('opened')))
    return dict(AGRAPH_RESERVED=f, AGRAPH_JOB=name, PYTHONPATH=os.pathsep.join(x for x in (FOLDER, os.environ.get('PYTHONPATH')) if x))


def alerts(p):
    out = {}
    for f in sorted(glob.glob(glob.escape(p.q('opened')) + '/*.json')):
        r = util.load(f, {}); g = p.at(r.get('plan', '')); now = hashlib.sha256(open(g, 'rb').read()).hexdigest() if os.path.isfile(g) else 'missing'
        if r and now != r['sha256']: out['PLAN ' + r['file']] = (f"PLAN {r['plan']} {'is missing' if now == 'missing' else 'was changed'} after the job {r['job']} opened {r['file']} with it ({r['time']}): bring back the version that was used, and write what was found afterwards somewhere else", 'both')
    return out
