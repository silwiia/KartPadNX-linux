"""Drives the real window under a virtual display against a fake builder.
Run: xvfb-run -a python3 aio/linux/tests/test_gui_window.py   (needs Tk; KPNX_GUI_SHOTS=dir keeps screenshots)"""
import importlib.machinery, importlib.util, json, os, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp())
SHOTS = Path(os.environ.get('KPNX_GUI_SHOTS') or tmp / 'shots'); SHOTS.mkdir(parents=True, exist_ok=True)
os.environ.update(KPNX_GUI_PIPELINE=str(HERE / 'fake_pipeline.py'), FAKE_ARGS_FILE=str(tmp / 'args.json'),
                  FAKE_OUT=str(tmp / 'SD'), XDG_CONFIG_HOME=str(tmp / 'cfg'))
os.environ.pop('FAKE_HELP', None)
loader = importlib.machinery.SourceFileLoader('kgui', str(HERE.parent / 'kartpadnx-gui'))
spec = importlib.util.spec_from_loader('kgui', loader); g = importlib.util.module_from_spec(spec); loader.exec_module(g)
import tkinter as tk
import tkinter.messagebox as mb
from tkinter import ttk
calls = []; answer = {'ask': True}
mb.showinfo = lambda *a, **k: calls.append(('info', a[1] if len(a) > 1 else k.get('message')))
mb.showerror = lambda *a, **k: calls.append(('error', a[1] if len(a) > 1 else k.get('message')))
mb.askyesno = lambda *a, **k: (calls.append(('ask', a[1])), answer['ask'])[1]
ok = []
def check(name, cond): print(('PASS ' if cond else 'FAIL ') + name); ok.append(bool(cond))
def shot(name): subprocess.run(['import', '-window', 'root', str(SHOTS / f'{name}.png')], check=False, stderr=subprocess.DEVNULL)
def widgets(w, cls):
    out = [w] if isinstance(w, cls) else []
    for c in w.winfo_children(): out += widgets(c, cls)
    return out
def texts(w): return [c.cget('text') for c in widgets(w, ttk.Label) + widgets(w, ttk.Checkbutton)]
App = g.make_app_class(); app = App(); app.geometry('800x860+0+0')
def pump(seconds=0.0, until=None, timeout=30):
    end = time.time() + (timeout if until else seconds)
    while time.time() < end:
        app.update()
        if until and until(): return True
        time.sleep(0.02)
    return not until
def args(): return json.loads((tmp / 'args.json').read_text())
disc = tmp / 'mkw pal.wbfs'; disc.write_bytes(b'disc')
bundle = tmp / 'KartPadNX-Builder.data'
with zipfile.ZipFile(bundle, 'w') as z: z.writestr('bundle.json', '{}')
release = tmp / 'KartPadNX-Builder.zip'
with zipfile.ZipFile(release, 'w') as z: z.write(bundle, 'KartPadNX-Builder/KartPadNX-Builder.data'); z.writestr('KartPadNX-Builder/KartPadNX-Builder.exe', 'x')
pump(0.5); shot('1-start')
check('starts ready, Build enabled, Cancel and Open disabled', app.stage_var.get() == 'Ready.' and str(app.b_build['state']) == 'normal' and
      str(app.b_cancel['state']) == 'disabled' and str(app.b_open['state']) == 'disabled')
check('window learned the builder\'s options from --help', '--disc' in app.supported and '--link' not in app.supported)

# ---- validation messages
app.start_build(); check('no disc -> clear error', calls and calls[-1][0] == 'error' and 'disc image' in calls[-1][1])
app.v['disc'].set(str(disc)); app.start_build(); check('no toolkit -> clear error', 'toolkit' in calls[-1][1].lower())
app.v['toolkit'].set(str(tmp / 'missing.data')); app.start_build(); check('missing toolkit file -> clear error', 'does not exist' in calls[-1][1])
app.v['toolkit'].set(str(bundle)); app.v['out'].set(str(tmp / 'w' / 'out')); app.v['data'].set(str(tmp / 'w'))
app.start_build(); check('output inside work folder -> clear error', 'separate folders' in calls[-1][1])
check('nothing started after the validation errors', app.job is None)

# ---- a successful build with the .data
app.v['out'].set(str(tmp / 'SD')); app.v['data'].set(str(tmp / 'work')); app.v['jobs'].set(4)
calls.clear(); os.environ.update(FAKE_MODE='ok', FAKE_DELAY='0.35')
app.start_build(); check('buttons switch to busy', str(app.b_build['state']) == 'disabled' and str(app.b_cancel['state']) == 'normal')
pump(until=lambda: 'Compiling base: 4' in app.detail_var.get() or 'Compiling base: 6' in app.detail_var.get(), timeout=30); shot('2-building'); pump(0.2)
check('shows the stage and a determinate progress bar', app.stage_var.get() == 'Building the game' and str(app.bar.cget('mode')) == 'determinate' and float(app.bar.cget('value')) >= 40)
check('Retro Rewind note shown while building', '6.13.5' in app.rr_var.get())
pump(until=lambda: calls and calls[-1][0] == 'info', timeout=30); pump(0.3); shot('3-done')
check('done: info box names the output folder', calls[-1][0] == 'info' and str(tmp / 'SD') in calls[-1][1])
check('done: status, Open enabled, Build enabled again', app.stage_var.get().startswith('Done') and str(app.b_open['state']) == 'normal' and
      str(app.b_build['state']) == 'normal' and str(app.b_cancel['state']) == 'disabled' and float(app.bar.cget('value')) == 100)
a = args()
check('builder got the right arguments', a[a.index('--disc') + 1] == str(disc) and a[a.index('--bundle') + 1] == str(bundle) and
      a[a.index('--out') + 1] == str(tmp / 'SD') and a[a.index('--jobs') + 1] == '4' and '--json-events' not in a and '--no-rr' not in a)
log = app.log.get('1.0', 'end')
check('log shows stages, progress steps and the done line', '=== Setting up build tools ===' in log and '  download devkitPro: 50%' in log and 'Done in 1 min' in log)
check('settings were saved', json.loads((tmp / 'cfg/kartpadnx-builder/gui.json').read_text())['jobs'] == 4)

# ---- release zip: the .data is unpacked first; Retro Rewind off
calls.clear(); os.environ.update(FAKE_MODE='ok', FAKE_DELAY='0.0')
app.v['toolkit'].set(str(release)); app.v['rr'].set(False)
app.start_build(); pump(until=lambda: calls and calls[-1][0] == 'info', timeout=30)
a = args(); ext = tmp / 'work' / 'toolkit-source' / 'KartPadNX-Builder.data'
check('release zip: .data unpacked into the work folder and used', ext.is_file() and a[a.index('--bundle') + 1] == str(ext))
check('Retro Rewind unticked -> --no-rr', '--no-rr' in a)

# ---- building into a folder that already holds other things asks first
busy = tmp / 'busy-out'; busy.mkdir(); (busy / 'Holiday.jpg').write_text('x')
app.v['out'].set(str(busy)); calls.clear(); answer['ask'] = False; os.environ.update(FAKE_MODE='ok', FAKE_DELAY='0.0')
app.start_build(); pump(0.3)
check('non-empty output folder: asked, answered no -> nothing starts', calls and calls[0][0] == 'ask' and 'not empty' in calls[0][1] and 'Holiday' not in calls[0][1] and app.job is not None and not app.job.running() and str(app.b_build['state']) == 'normal')
calls.clear(); answer['ask'] = True
app.start_build(); pump(until=lambda: any(c[0] == 'info' for c in calls), timeout=30)
check('non-empty output folder: answered yes -> builds', calls[0][0] == 'ask' and calls[-1][0] == 'info')
app.v['out'].set(str(tmp / 'SD'))

# ---- a failing build
calls.clear(); os.environ['FAKE_MODE'] = 'fail'
app.start_build(); pump(until=lambda: calls and calls[-1][0] == 'error', timeout=30); pump(0.3); shot('4-failed')
check('failure: the builder\'s own message is shown', 'not the supported game version' in calls[-1][1])
check('failure: status Failed, retry possible', app.stage_var.get() == 'Failed.' and str(app.b_build['state']) == 'normal' and str(app.b_open['state']) == 'disabled')

# ---- a crash with no ERROR line
calls.clear(); os.environ['FAKE_MODE'] = 'crash'
app.start_build(); pump(until=lambda: calls and calls[-1][0] == 'error', timeout=30)
check('crash: exit code and the last line of output are reported', 'exit code 3' in calls[-1][1] and 'Last message: something broke' in calls[-1][1])
calls.clear(); os.environ['FAKE_MODE'] = 'ok'
app.start_build(); pump(until=lambda: calls and calls[-1][0] == 'info', timeout=30)
check('a failed build does not leave an old error behind', calls[-1][0] == 'info' and app.stage_var.get().startswith('Done'))

# ---- cancel
calls.clear(); os.environ['FAKE_MODE'] = 'hang'
app.start_build(); pump(until=lambda: 'hanging now' in app.log.get('1.0', 'end'), timeout=20)
t0 = time.time(); app.cancel(); pump(until=lambda: app.stage_var.get() == 'Cancelled.', timeout=15)
check('cancel: asks first, then the build stops', calls[0][0] == 'ask' and app.stage_var.get() == 'Cancelled.' and time.time() - t0 < 8)
check('cancel: no failure box, buttons back', not any(c[0] == 'error' for c in calls) and str(app.b_build['state']) == 'normal')
calls.clear(); answer['ask'] = False; os.environ['FAKE_MODE'] = 'hang'
app.start_build(); pump(until=lambda: 'hanging now' in app.log.get('1.0', 'end'), timeout=20)
app.cancel(); pump(0.5); check('cancel answered "no" keeps building', app.job.running())
answer['ask'] = True; app.cancel(); pump(until=lambda: not app.job.running(), timeout=10)

# ---- check system, advanced panel
pump(0.3); app.start_check(); pump(until=lambda: 'Blockers: toolkit' in app.log.get('1.0', 'end'), timeout=20); pump(0.5)
a = args(); check('check system: runs --check with the chosen disc and shows the report', '--check' in a and '--disc' in a and 'system check' in app.log.get('1.0', 'end'))
check('check system: buttons back, no error box', str(app.b_build['state']) == 'normal' and not any(c[0] == 'error' for c in calls[-1:]))
app.toggle_adv(); app.update(); shot('5-advanced'); check('advanced panel opens', app.adv_open and app.adv.winfo_ismapped())
adv = texts(app.adv)
check('advanced panel (upstream options): jobs, keep downloads, launcher only; no linker', 'Parallel jobs (0 = automatic)' in adv and
      any('Keep the downloaded files' in x for x in adv) and any('Only build the launcher' in x for x in adv) and 'Linker' not in adv and
      not any('pinned downloads' in x for x in adv))
app.toggle_adv(); app.update(); check('advanced panel closes', not app.adv.winfo_ismapped())

# ---- a builder that supports more options gets more controls
app.on_close()
os.environ['FAKE_HELP'] = 'full'; os.environ['FAKE_MODE'] = 'ok'; os.environ['FAKE_DELAY'] = '0.0'
app = App(); app.geometry('800x860+0+0'); pump(0.3)
app.v['disc'].set(str(disc)); app.v['toolkit'].set(str(bundle)); app.v['out'].set(str(tmp / 'SD2')); app.v['data'].set(str(tmp / 'work2'))
app.toggle_adv(); app.update(); adv = texts(app.adv); shot('6-advanced-full')
check('fuller builder: Linker and pinned-downloads controls appear', 'Linker' in adv and any('pinned downloads' in x for x in adv))
app.v['link'].set('lld'); app.v['download_tools'].set(True); calls.clear()
app.start_build(); pump(until=lambda: calls and calls[-1][0] == 'info', timeout=30); a = args()
check('fuller builder: --link and --download-tools are passed', a[a.index('--link') + 1] == 'lld' and '--download-tools' in a)
check('closing the window saves the settings', (app.on_close() or True) and json.loads((tmp / 'cfg/kartpadnx-builder/gui.json').read_text())['link'] == 'lld')
print('\n%d/%d passed' % (sum(ok), len(ok))); sys.exit(0 if all(ok) else 1)
