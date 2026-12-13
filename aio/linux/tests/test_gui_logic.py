"""Tests for everything in kartpadnx-gui that is not the window. Run: python3 aio/linux/tests/test_gui_logic.py"""
import importlib.machinery, importlib.util, os, queue, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
GUI = HERE.parent / 'kartpadnx-gui'
REAL = HERE.parents[1] / 'pipeline' / 'kpnx_aio.py'            # the repository's own builder
FAKE = HERE / 'fake_pipeline.py'
os.environ['KPNX_GUI_PIPELINE'] = str(FAKE)
loader = importlib.machinery.SourceFileLoader('kgui', str(GUI))
spec = importlib.util.spec_from_loader('kgui', loader); g = importlib.util.module_from_spec(spec); loader.exec_module(g)
tmp = Path(tempfile.mkdtemp()); ok = []
def check(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name); ok.append(bool(cond))
def mkzip(name, members):
    p = tmp / name
    with zipfile.ZipFile(p, 'w') as z:
        for n, d in members.items(): z.writestr(n, d)
    return p

# ---- recognising the toolkit file
check('bundle (.data) recognised', g.classify_toolkit(mkzip('a.data', {'bundle.json': '{}', 'toolkit/aio-toolkit.json': '{}'})) == 'bundle')
check('toolkit zip recognised (root)', g.classify_toolkit(mkzip('t1.zip', {'aio-toolkit.json': '{}', 'x': 'y'})) == 'toolkit')
check('toolkit zip recognised (wrapped in a folder)', g.classify_toolkit(mkzip('t2.zip', {'KartPadNX-Toolkit/aio-toolkit.json': '{}'})) == 'toolkit')
check('release zip recognised', g.classify_toolkit(mkzip('r.zip', {'KartPadNX-Builder/KartPadNX-Builder.exe': 'x', 'KartPadNX-Builder/KartPadNX-Builder.data': 'zzz'})) == 'release')
(tmp / 'x.bin').write_bytes(b'hello')
for name, path, text in (('not a zip', tmp / 'x.bin', 'not a zip'), ('unrelated zip', mkzip('u.zip', {'readme.txt': 'hi'}), 'does not contain'),
                         ('missing file', tmp / 'nope.data', 'does not exist')):
    try: g.classify_toolkit(path); check('rejects ' + name, False)
    except ValueError as e: check('rejects ' + name + ' with a clear message', text in str(e))

# ---- unpacking the .data from the release zip, and reuse
inner = os.urandom(300000)
rel = mkzip('rel.zip', {'KartPadNX-Builder/KartPadNX-Builder.exe': 'exe', 'KartPadNX-Builder/KartPadNX-Builder.data': inner})
seen = []
out = g.extract_data_from_release(rel, tmp / 'ts', lambda d, t: seen.append((d, t)))
check('extracted .data is identical', out.read_bytes() == inner and out.name == 'KartPadNX-Builder.data')
check('progress reported up to the full size', seen and seen[-1] == (len(inner), len(inner)))
mt = out.stat().st_mtime_ns; time.sleep(0.02)
check('second extraction reuses the file', g.extract_data_from_release(rel, tmp / 'ts') == out and out.stat().st_mtime_ns == mt)
check('no .part file left behind', not list((tmp / 'ts').glob('*.part')))

# ---- which options the builder supports
os.environ.pop('FAKE_HELP', None)
up = g.supported_flags()
check('upstream-style --help: basic options found, --link and --json-events absent', {'--disc', '--out', '--no-rr', '--jobs', '--nro-only'} <= up and '--link' not in up and '--json-events' not in up)
os.environ['FAKE_HELP'] = 'full'; full = g.supported_flags(); os.environ.pop('FAKE_HELP')
check('fuller --help: --link and --download-tools found', {'--link', '--download-tools'} <= full)
real = g.supported_flags.__wrapped__ if hasattr(g.supported_flags, '__wrapped__') else None
if REAL.is_file():
    g.PIPELINE = REAL; rf = g.supported_flags(); g.PIPELINE = FAKE
    check('the repository\'s real builder: its options are found', {'--disc', '--out', '--data', '--no-rr', '--jobs'} <= rf)
g.PIPELINE = tmp / 'does-not-exist.py'; fb = g.supported_flags(); g.PIPELINE = FAKE
check('an unreadable builder falls back to a safe minimum', '--disc' in fb and '--link' not in fb)

# ---- command line
s = dict(g.DEFAULTS, disc='/d/mkw.wbfs', out='/o', data='/w', rr=True, link='auto', jobs=0)
cmd = g.build_command(s, '--bundle', '/t.data', up, python='py')
check('build command: basics', cmd[:2] == ['py', str(FAKE)] and cmd[cmd.index('--disc') + 1] == '/d/mkw.wbfs' and
      cmd[cmd.index('--bundle') + 1] == '/t.data' and cmd[cmd.index('--out') + 1] == '/o' and cmd[cmd.index('--data') + 1] == '/w')
check('build command: never asks for JSON events (the builder prints text)', '--json-events' not in cmd)
check('build command: defaults add no optional flags', not any(f in cmd for f in ('--no-rr', '--link', '--jobs', '--download-tools', '--nro-only', '--keep-downloads')))
want = dict(s, rr=False, link='lld', jobs=6, download_tools=True, nro_only=True, keep_downloads=True)
cmd = g.build_command(want, '--toolkit', '/t.zip', up, python='py')
check('build command: upstream options used, unsupported ones left out', all(f in cmd for f in ('--no-rr', '--nro-only', '--keep-downloads')) and
      cmd[cmd.index('--jobs') + 1] == '6' and cmd[cmd.index('--toolkit') + 1] == '/t.zip' and '--link' not in cmd and '--download-tools' not in cmd)
cmd = g.build_command(want, '--bundle', '/t.data', full, python='py')
check('build command: --link and --download-tools passed when supported', cmd[cmd.index('--link') + 1] == 'lld' and '--download-tools' in cmd)
cmd = g.build_command(s, '--bundle', None, up, python='py', check=True)
check('check command: --check, no toolkit flag when none', '--check' in cmd and '--bundle' not in cmd)
cmd = g.build_command(dict(want, disc='/my games/mkw wii.wbfs'), '--bundle', '/t.data', up, python='py', check=True)
check('check command: no build-only flags; paths with spaces stay one argument', '--nro-only' not in cmd and '--keep-downloads' not in cmd and cmd[cmd.index('--disc') + 1] == '/my games/mkw wii.wbfs')

# ---- reading the builder's output
P = g.parse_line
check('stage line', P('=== Setting up build tools ===\n') == ('stage', 'Setting up build tools'))
check('progress step (upstream format)', P('  download devkitPro: 40%\n') == ('progress', ('download', 'devkitPro', 40)))
check('progress step with a size after it (older format)', P('  download devkitPro: 40%  120/300 MB') == ('progress', ('download', 'devkitPro', 40)))
check('progress item with spaces and colons', P('  compile base profile: 7%') == ('progress', ('compile', 'base profile', 7)))
check('done line gives the output folder', P('Done in 23 min: SD card files in /home/me/My SD/KartPadNX-SD\n') == ('done', '/home/me/My SD/KartPadNX-SD'))
check('error line', P('ERROR: This is not the supported game version.\n') == ('error', 'This is not the supported game version.'))
check('Retro Rewind note', P('Retro Rewind: newest in the official feed is 6.13.5') == ('rr', 'Retro Rewind: newest in the official feed is 6.13.5'))
check('plain lines stay log lines', P('KartPad-NX AIO builder: data=/x out=/y')[0] == 'log' and P('')[0] == 'log' and P('  something indented')[0] == 'log')
check('"Done in" in the middle of a line is not the done line', P('Note: Done in a hurry')[0] == 'log')
check('a percent figure outside the step format is not progress', P('free space: 40%')[0] == 'log' and P('  40% done')[0] == 'log')
check('progress text', g.describe_progress('download', 'devkitPro', 40) == 'Downloading devkitPro: 40%' and g.describe_progress('compile', 'base', 100) == 'Compiling base: 100%'
      and g.describe_progress('weird', 'x', 5) == 'Weird x: 5%')

# ---- running a real process
def run(mode, extra=None, wait=20, cmd=None):
    env = dict(os.environ, FAKE_MODE=mode, FAKE_OUT='/tmp/outdir', FAKE_DELAY='0.01', **(extra or {})); q = queue.Queue()
    j = g.Job(cmd or [sys.executable, str(FAKE), '--disc', 'x'], q, env=env); j.start()
    got, code = [], None; end = time.time() + wait
    while time.time() < end and code is None:
        try: kind, v = q.get(timeout=0.2)
        except queue.Empty: continue
        if kind == 'line': got.append(P(v))
        elif kind == 'exit': code = v
    return j, got, code
kinds = lambda got: [k for k, _ in got]
j, got, code = run('ok')
check('ok run: exit 0, stages, progress, rr note and done line arrive', code == 0 and {'stage', 'progress', 'rr', 'done'} <= set(kinds(got)))
check('ok run: done line names the output folder', ('done', '/tmp/outdir') in got)
check('ok run: stage order', [v for k, v in got if k == 'stage'] == ['Setting up build tools', 'Unpacking the KartPad-NX toolkit', 'Building the game'])
check('ok run: progress reaches 100%', ('progress', ('compile', 'base', 100)) in got)
j, got, code = run('fail')
check('fail run: error message and exit 1', code == 1 and any(k == 'error' and 'not the supported game version' in v for k, v in got))
j, got, code = run('crash')
check('crash run: exit code passed on, no done line', code == 3 and 'done' not in kinds(got))
q = queue.Queue(); env = dict(os.environ, FAKE_MODE='hang')
j = g.Job([sys.executable, str(FAKE), 'x'], q, env=env); j.start(); t0 = time.time()
while time.time() - t0 < 10:
    try:
        kind, v = q.get(timeout=0.2)
        if kind == 'line' and 'hanging now' in v: break
    except queue.Empty: pass
check('hang run reached the hang', j.running())
j.cancel(); t0 = time.time()
while j.running() and time.time() - t0 < 10: time.sleep(0.1)
check('cancel stops the process quickly', not j.running() and time.time() - t0 < 5 and j.cancelled)
sh = tmp / 'spawn.sh'; sh.write_text('#!/bin/sh\nsleep 300 &\necho child=$!\nwait\n'); sh.chmod(0o755)
q = queue.Queue(); j = g.Job([str(sh)], q); j.start(); child = None; t0 = time.time()
while child is None and time.time() - t0 < 10:
    try:
        kind, v = q.get(timeout=0.2)
        if kind == 'line' and v.startswith('child='): child = int(v.split('=')[1])
    except queue.Empty: pass
j.cancel(); time.sleep(1.2)
def alive(pid):
    try: os.kill(pid, 0); return Path(f'/proc/{pid}/stat').read_text().split()[2] != 'Z'
    except (ProcessLookupError, FileNotFoundError): return False
check('cancel also stops the build\'s child processes', child is not None and not alive(child))

# ---- the repository's real builder: its own --check output goes through the same reader
if REAL.is_file():
    j, got, code = run('ok', cmd=[sys.executable, str(REAL), '--check'])
    text = ' '.join(v if isinstance(v, str) else '' for k, v in got)
    check('real builder --check runs and prints its report', code in (0, 1) and 'system check' in text and ('Nothing blocks a build' in text or 'Blockers' in text))
    check('real builder --check shows no spurious progress/done/error lines', not ({'done', 'error', 'progress'} & set(kinds(got))))

# ---- warning about a non-empty output folder
check('missing output folder: no warning', g.output_warning(tmp / 'no-such-folder') is None)
(tmp / 'empty').mkdir(); check('empty output folder: no warning', g.output_warning(tmp / 'empty') is None)
busy = tmp / 'busy'; busy.mkdir(); (busy / 'a.txt').write_text('x'); (busy / 'b').mkdir()
w = g.output_warning(busy)
check('non-empty output folder: asks, with the count and the path', w and '2 items' in w and str(busy) in w and w.rstrip().endswith('Use it anyway?'))
(busy / 'switch' / 'kartpad').mkdir(parents=True)
check('a folder from an earlier KartPad-NX build: no warning', g.output_warning(busy) is None)
(tmp / 'afile').write_text('x'); check('output path that is a file: no crash, no warning', g.output_warning(tmp / 'afile') is None)

# ---- settings
g.CONFIG_FILE = tmp / 'cfg' / 'gui.json'
g.save_settings(dict(g.DEFAULTS, disc='/x.iso', jobs=3, rr=False, keep_downloads=True))
st = g.load_settings()
check('settings round-trip', st['disc'] == '/x.iso' and st['jobs'] == 3 and st['rr'] is False and st['keep_downloads'] is True and st['link'] == 'auto')
g.CONFIG_FILE.write_text('{broken'); check('broken settings file falls back to defaults', g.load_settings() == g.DEFAULTS)
print('\n%d/%d passed' % (sum(ok), len(ok))); sys.exit(0 if all(ok) else 1)
