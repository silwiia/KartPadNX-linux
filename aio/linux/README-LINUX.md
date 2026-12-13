# KartPadNX builder for Linux

A command-line version of the Windows AIO builder: the same pipeline (`aio/pipeline/kpnx_aio.py`)
turns your own Mario Kart Wii disc image (PAL, RMCP01, revision 0) into the SD card folder for the
KartPadNX launcher.

One full build (base game and Retro Rewind) has completed on Fedora with Python 3.14. Other
distributions are untested; please report results.

## What you need

- A git checkout of KartPadNX. The builder runs from it and takes `builder/link-switch.sh`, which the
  toolkit lacks, from it.
- x86-64 Linux with glibc (devkitPro's host programs are glibc builds, so not Alpine)
- 8 GB RAM, about 15 GB free for the work folder and 5 GB for the SD card folder
- Python 3.9 or newer, and the `zstd` program unless it is Python 3.14
- Your disc image: `.iso`, `.wbfs`, `.rvz`, `.wia`, `.ciso` or `.gcz`
- The toolkit: `KartPadNX-Builder.data` from `KartPadNX-Builder.zip` on the
  [releases page](https://github.com/KawaiiBunga/KartPadNX/releases). Only its `toolkit/` part is
  used; its Windows tools are ignored.

The build tools are pinned, hash-checked downloads (`aio/manifest/tools-linux.json`, about 1.7 GB,
mostly LLVM), and devkitPro comes from the same pinned Docker Hub layer as on Windows (about 365 MB).

## Use

download the AppImage (https://github.com/silwiia/KartPadNX-linux/releases) or you can clone the repo and use the CLI tool
instruction to use the CLI tool:

```
cd aio/linux (the folder where you find this read me)
chmod +x kartpadnx-builder
./kartpadnx-builder --check --bundle ~/KartPadNX-Builder.data --disc ~/RMCP01.wbfs
./kartpadnx-builder         --bundle ~/KartPadNX-Builder.data --disc ~/RMCP01.wbfs
```

`--check` lists what is missing. The first build takes 30 to 60 minutes. Then copy everything in
`./KartPadNX-SD` to the root of the SD card and start **MKW Launcher** from the Homebrew Menu.

| Option | Meaning |
| --- | --- |
| `--bundle FILE` / `--toolkit ZIP` | where the toolkit comes from |
| `--out DIR` | SD card folder (default `./KartPadNX-SD`) |
| `--data DIR` | work folder (default `~/.local/share/kartpadnx-builder`) |
| `--no-rr` | base game only (Retro Rewind is built by default) |
| `--jobs N` | parallel jobs (default: from CPU count and RAM) |

Builds resume: after an error or Ctrl-C, run the same command again. Logs are in `<data>/logs`.
When Retro Rewind updates, build again and copy the whole `KartPadNX-SD` folder over again.

## Graphical window

```
aio/linux/kartpadnx-gui
```

A small window around the same builder: choose the disc image, the toolkit (`KartPadNX-Builder.data`,
or the `KartPadNX-Builder.zip` it comes in, which is unpacked for you) and the output folder, then press
**Build**. It shows the current step and progress, and the full log; **Check system** runs `--check`;
**Cancel** stops the build and everything it started. It offers the same options as the builder
(the Advanced panel follows what `kpnx_aio.py --help` lists), and remembers your choices in
`~/.config/kartpadnx-builder/gui.json`.

It needs Python 3.9+ with Tk and nothing else from pip (`sudo dnf install python3-tkinter`, or
`sudo apt install python3-tk`); the builder itself still needs Python 3.14 or the `zstd` program.
`kartpadnx-gui --selftest` checks what is missing, without a display.

## AppImage

`aio/linux/appimage/build-appimage.sh` builds `KartPad-NX-Builder-x86_64.AppImage` from your checkout: the
window, the builder and its own Python 3.14 (with Tk and zstd) in one file, so nothing has to be installed
to run it. The two downloads it needs (a Python AppImage and appimagetool) are pinned by SHA-256.

```
aio/linux/appimage/build-appimage.sh                          # builds aio/linux/appimage/out/KartPad-NX-Builder-x86_64.AppImage
./KartPad-NX-Builder-x86_64.AppImage                          # the window
./KartPad-NX-Builder-x86_64.AppImage --selftest               # what is missing, if something does not work
./KartPad-NX-Builder-x86_64.AppImage --cli --check --bundle KartPadNX-Builder.data   # the command-line builder
```

An AppImage needs FUSE 2 (`fuse-libs` on Fedora, `libfuse2` on Debian/Ubuntu); without it, run it with
`APPIMAGE_EXTRACT_AND_RUN=1`. The build and window tests are `aio/linux/tests/test_gui_logic.py` and
`xvfb-run python3 aio/linux/tests/test_gui_window.py`.

## What differs from Windows

- devkitPro's own Linux host programs are used: the `aarch64-none-elf-g++` driver links with GNU ld,
  as the Docker build does (Windows links with LLVM lld through `nxtools.py`). `nxtools.py` stands in
  only for a host program the layer lacks, and for `pkg-config` when the system has none.
- No GUI and no `nxshim.exe`; progress is printed as plain text.
- File modes and symlinks are kept when unpacking.

Offline checks of these paths: `python3 aio/linux/test_linux_port.py`.
