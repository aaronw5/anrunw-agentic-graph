"""Runs the invented example: python3 example/run.py <empty folder> [--keep]
Sets the project up, starts the loop, lets two small jobs run on this machine, and draws the pages. With --keep the loop stays on (end it with: <folder>/agraph end).
The page of the draft needs tectonic or latexmk, and poppler; without them it shows the source only. To edit it: <folder>/agraph serve, with the loop on."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import project as E


def main(folder, keep=False):
    if os.path.exists(folder) and os.listdir(folder): sys.exit(f'{folder} is not empty')
    x = E.restarter(E.build(folder)); x.paper(); x.write('agraph.toml', x.read('agraph.toml').replace('[context]', '[checks]\nturn_seconds = 5\n\n[context]').replace('at_once = 2', 'at_once = 1'))
    W = [x.background('wait', 'ops'), x.background('wait', 'main'), x.background('wait', 'jobs', 'rest-long-1', 'rest-long-2', '--agent', 'agents/resting.md'), x.background('wait', 'restart')]; time.sleep(1)
    print(x.agraph('start', ok=0).strip()); end = time.time() + 90
    while W[2].poll() is None and time.time() < end: time.sleep(.5)
    print('the waiting agent was notified:', W[2].communicate()[0].strip() if W[2].poll() is not None else 'NO'); time.sleep(7)
    print(x.agraph('status')); print(x.agraph('queue')); print('pages:', ', '.join(os.path.join(x.root, 'pages', n, 'index.html') for n in ('agents', 'experiments-p1', 'experiments-p2', 'draft-p1')))
    if not keep:
        print(x.agraph('end').strip())
        for w in W: w.poll() is None and w.terminate()


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(sys.argv[1], '--keep' in sys.argv)
