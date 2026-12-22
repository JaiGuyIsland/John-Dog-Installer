# John Dog

A harmless fake-virus prank based on the TikTok joke. It starts with a fake setup wizard, then fills the screen with fake permission popups, bouncing dogs, fake blue screens and more, with the song playing the whole time.

**It doesn't harm your computer.** Nothing is installed, changed, uploaded or deleted.

## Download and run

Download **`johndog_portable.py`**. It's a single file with the image and song built in, and it runs on Windows and Linux.

You need Python 3 with tkinter:

| System | Setup |
| --- | --- |
| Windows | Install Python from python.org (tkinter is included) |
| Debian / Ubuntu | `sudo apt install python3-tk` |
| Fedora | `sudo dnf install python3-tkinter` |

Then run it:

```
python3 johndog_portable.py     # Linux
py johndog_portable.py          # Windows
```

The first run shows the fake setup wizard. Later runs go straight to the prank.

**Press Ctrl or Esc to stop it.**

| Option | What it does |
| --- | --- |
| `--setup` | Show the fake setup wizard again |
| `--no-setup` | Skip the fake setup wizard |
| `--debug` | Windows only: keep the console window open |

## What's in it

- A fake setup wizard (Cancel doesn't work, and it gets stuck at 99%)
- Fake permission popups where "Don't Allow" runs away from your mouse
- Fake virus scans, a hacker terminal, a Task Manager and error messages
- A fake chat assistant (random canned replies, no AI), a fake password prompt and a countdown
- Floating desktop icons, a bouncing dog, dog rain, a mouse trail, a red warning flash, a fake blue screen and a fake wallpaper takeover
- Barks, sound effects and spoken alerts, getting faster and more chaotic over time

## What it writes

- Temporary sound files, which it deletes when it exits.
- A small marker file, `~/.johndog_setup_done`, so the fake setup only shows once. Delete it to see the setup again.

It doesn't read, save or send anything you type. The chat and password boxes are fake.

## Known limitations

- Mainly tested on Linux (Fedora, GNOME). Windows is untested, so please report any problems.
- macOS isn't supported.
- On Linux, sound needs `ffplay`, `paplay` or `aplay`, and spoken alerts need `espeak-ng`, `espeak` or `spd-say`. It still runs without them, just quieter.
- On Linux under Wayland, the dog that follows your mouse can freeze while the pointer is over native Wayland windows.

Only prank people who'll find it funny, and tell them it's fake if they get upset.

## Building from source

`johndog_portable.py` is generated, so don't edit it directly. Edit `portable/johndog_template.py`, then run:

```
python3 portable/build.py
```

The build needs `ffmpeg` and uses `dog(john).jpg` and `johdogjohn.mp3` from the repo root.

## Licence and credits

The code is MIT licensed, see [LICENSE](LICENSE).

The dog image and song come from the TikTok meme and belong to their original creators. They aren't covered by the MIT licence. If you own them and want them removed, please open an issue.
