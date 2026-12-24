"""Imported first by every test."""
import atexit, os, shutil, subprocess, tempfile
# no test ever speaks to a real cluster or a real agent program: these names lead to a script that only notes the call
BIN = tempfile.mkdtemp(prefix='agraph_bin_'); atexit.register(shutil.rmtree, BIN, True)
for _n in ('kubectl', 'codex', 'claude'):
    with open(os.path.join(BIN, _n), 'w') as _h: _h.write('#!/bin/sh\necho "$0 $*" >> "$(dirname "$0")/calls"\nexit 1\n')
    os.chmod(os.path.join(BIN, _n), 0o755)
os.environ['PATH'] = BIN + os.pathsep + os.environ['PATH']; os.environ['KUBECONFIG'] = os.devnull
for _n in ('kubectl', 'codex', 'claude'):
    if shutil.which(_n) != os.path.join(BIN, _n): raise SystemExit(f'the tests do not run: {_n} would be the real program, {shutil.which(_n)}')
# git in the tests knows only folders on this disk: no address on the network, no login, none of the user's settings
os.environ.update(GIT_ALLOW_PROTOCOL='file', GIT_TERMINAL_PROMPT='0', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GIT_ASKPASS='true', SSH_ASKPASS='true')
_r = subprocess.run(['git', 'ls-remote', 'https://git.example.org/x'], capture_output=True, text=True)
if _r.returncode == 0 or 'not allowed' not in _r.stderr: raise SystemExit('the tests do not run: git would reach the network: ' + _r.stderr.strip()[-200:])
