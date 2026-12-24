"""Imported first by every test."""
import atexit, os, shutil, tempfile
# no test ever speaks to a real cluster or a real agent program: these names lead to a script that only notes the call
BIN = tempfile.mkdtemp(prefix='agraph_bin_'); atexit.register(shutil.rmtree, BIN, True)
for _n in ('kubectl', 'codex', 'claude'):
    with open(os.path.join(BIN, _n), 'w') as _h: _h.write('#!/bin/sh\necho "$0 $*" >> "$(dirname "$0")/calls"\nexit 1\n')
    os.chmod(os.path.join(BIN, _n), 0o755)
os.environ['PATH'] = BIN + os.pathsep + os.environ['PATH']; os.environ['KUBECONFIG'] = os.devnull
