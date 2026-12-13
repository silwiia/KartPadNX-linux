"""Tests for sync_builder_scripts: toolkit and checkout may be different versions. Run: python3 aio/linux/tests/test_builder_scripts.py"""
import contextlib, importlib.util, io, sys, tempfile
from pathlib import Path
PIPELINE = Path(__file__).resolve().parents[2] / 'pipeline'
sys.path.insert(0, str(PIPELINE))
import kpnx_aio as k
tmp = Path(tempfile.mkdtemp()); ok = []
def check(name, cond): print(('PASS ' if cond else 'FAIL ') + name); ok.append(bool(cond))
def tree(root, files):
    for name, text in files.items():
        p = Path(root) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)
    return Path(root)
PASSES = {n + '.py': f'# {n} (checkout)\n' for n in k.TRANSFORM_PASSES}
def run(ws, src):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try: added = k.sync_builder_scripts(ws, src); err = None
        except k.Failure as e: added, err = None, str(e)
    return added, err, buf.getvalue()

# the exact situation seen on a real machine: an older toolkit lacks one newer pass
repo = tree(tmp / 'repo/builder', dict(PASSES, **{'link-switch.sh': '#!/bin/sh\n', 'other-tool.py': 'x\n'}))
old = {n: t for n, t in PASSES.items() if n != 'elide-call-lr-stores.py'}
ws = tmp / 'ws1'; tree(ws / 'builder', dict(old, **{'integrate-deko.py': 'toolkit version\n'}))
added, err, out = run(ws, repo)
check('a pass the toolkit lacks is copied from the checkout', (ws / 'builder/elide-call-lr-stores.py').read_text() == '# elide-call-lr-stores (checkout)\n')
check('other scripts the toolkit lacks come along (shell script, helper)', {'link-switch.sh', 'other-tool.py'} <= set(added))
check('a script the toolkit has is never replaced', (ws / 'builder/integrate-deko.py').read_text() == 'toolkit version\n')
check('it says what it added', 'elide-call-lr-stores.py' in out and 'taken from this checkout' in out and err is None)
# differing versions are reported, not overwritten
ws2 = tmp / 'ws2'; tree(ws2 / 'builder', dict(PASSES, **{'inline-leaf-calls.py': '# older toolkit version\n'}))
added, err, out = run(ws2, repo)
check('differing scripts are kept and noted', (ws2 / 'builder/inline-leaf-calls.py').read_text() == '# older toolkit version\n' and 'differ from this checkout' in out and 'inline-leaf-calls.py' in out)
# a second run changes nothing
added, err, out = run(ws, repo)
check('second run adds nothing and does not complain', added == [] and err is None and 'taken from' not in out)
# missing in both places: clear failure naming the script
repo2 = tree(tmp / 'repo2/builder', {n: t for n, t in PASSES.items() if n != 'inline-leaf-calls.py'})
ws3 = tmp / 'ws3'; tree(ws3 / 'builder', {n: t for n, t in PASSES.items() if n not in ('inline-leaf-calls.py',)})
added, err, out = run(ws3, repo2)
check('missing in both places: clear failure naming the script', err and 'inline-leaf-calls.py' in err and 'matches this checkout' in err)
# no checkout builder folder at all
ws4 = tmp / 'ws4'; tree(ws4 / 'builder', PASSES)
added, err, out = run(ws4, tmp / 'nowhere')
check('no checkout folder: nothing to copy, complete toolkit still fine', added == [] and err is None)
ws5 = tmp / 'ws5'; tree(ws5 / 'builder', old)
added, err, out = run(ws5, tmp / 'nowhere')
check('no checkout folder and an incomplete toolkit: clear failure', err and 'elide-call-lr-stores.py' in err)
# toolkit without any builder folder yet
ws6 = tmp / 'ws6'; ws6.mkdir()
added, err, out = run(ws6, repo)
check('toolkit without a builder folder: it is created and filled', err is None and (ws6 / 'builder/elide-call-lr-stores.py').is_file())
# against the real repository checkout
real = PIPELINE.parent.parent / 'builder'
if real.is_dir():
    ws7 = tmp / 'ws7'; tree(ws7 / 'builder', {})
    added, err, out = run(ws7, real)
    check('the real builder/ folder satisfies every pass', err is None and all((ws7 / f'builder/{n}.py').is_file() for n in k.TRANSFORM_PASSES))
print('\n%d/%d passed' % (sum(ok), len(ok))); sys.exit(0 if all(ok) else 1)
