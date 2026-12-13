#!/usr/bin/env python3
"""Stands in for kpnx_aio.py in tests; prints what the real builder prints on Linux.
FAKE_MODE: ok | fail | crash | hang.  FAKE_HELP: upstream (default) | full (also --link, --download-tools ...)."""
import os, sys, time
mode = os.environ.get('FAKE_MODE', 'ok'); delay = float(os.environ.get('FAKE_DELAY', '0.03'))
args = sys.argv[1:]
UPSTREAM = ['--data', '--disc', '--out', '--rr', '--no-rr', '--check', '--jobs', '--toolkit', '--exe-dir', '--bundle',
            '--rr-list', '--manifest', '--shim', '--keep-downloads', '--nro-only']
FULL = UPSTREAM + ['--link', '--download-tools', '--repo', '--json-events']
if '--help' in args or '-h' in args:
    flags = FULL if os.environ.get('FAKE_HELP') == 'full' else UPSTREAM
    print('usage: kpnx_aio.py [-h] ' + ' '.join(f'[{f} X]' for f in flags)); print('\nKartPad-NX AIO builder pipeline'); sys.exit(0)
import json
open(os.environ.get('FAKE_ARGS_FILE', '/dev/null'), 'w').write(json.dumps(args))
def say(s=''): print(s, flush=True)
if '--check' in args:
    say('KartPad-NX builder, system check'); say('  cpu      ok       x86_64 (the pinned tools are x86-64)')
    say('  zstd     ok       python 3.14'); say('  toolkit  MISSING  give --bundle KartPadNX-Builder.data')
    say('  pkg-config: system'); say('\nBlockers: toolkit'); sys.exit(1)
say('KartPad-NX AIO builder: data=/x out=/y jobs=4 profiles=base,rr')
say('\n=== Setting up build tools ==='); say('Retro Rewind: newest in the official feed is 6.13.5')
for pct in range(0, 101, 10):
    say(f'  download devkitPro: {pct}%'); time.sleep(delay)
say('\n=== Unpacking the KartPad-NX toolkit ==='); say('  extract toolkit: 100%')
if mode == 'hang':
    say('hanging now'); time.sleep(600)
if mode == 'crash':
    say('Traceback (most recent call last):\n  something broke'); sys.exit(3)
if mode == 'fail':
    say('\nERROR: This is not the supported game version. KartPad-NX needs Mario Kart Wii PAL (RMCP01), revision 0.'); sys.exit(1)
say('\n=== Building the game ===')
for pct in range(0, 101, 20):
    say(f'  compile base: {pct}%'); time.sleep(delay)
say(f'\nDone in 1 min: SD card files in {os.environ.get("FAKE_OUT", "/tmp/out")}')
