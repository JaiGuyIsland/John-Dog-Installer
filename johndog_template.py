#!/usr/bin/env python3
"""
John Dog - a harmless prank. Works on Windows and Linux (needs Python 3 with tkinter).

    python3 johndog_portable.py              first run shows the fake setup, later runs skip it
    python3 johndog_portable.py --setup      force the fake setup wizard
    python3 johndog_portable.py --no-setup   skip the fake setup wizard

Press Ctrl (or Esc) at any time to stop it.

Nothing is installed, changed, uploaded or deleted. The only things it writes are
temporary sound files (removed on exit) and a tiny marker file, ~/.johndog_setup_done,
so the fake setup only shows once. Delete that file to see the setup again.
"""
import atexit
import base64
import math
import os
import random
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import wave

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except ImportError:
    print(
        "John Dog needs tkinter.\n"
        "  Windows: reinstall Python and keep 'tcl/tk and IDLE' ticked\n"
        "  Debian/Ubuntu: sudo apt install python3-tk\n"
        "  Fedora: sudo dnf install python3-tkinter"
    )
    sys.exit(1)

IS_WIN = os.name == "nt"
MARKER = os.path.join(os.path.expanduser("~"), ".johndog_setup_done")
ASSET_DIR = os.path.join(tempfile.gettempdir(), "johndog_%d" % os.getpid())

REQUESTS = [
    "access your files", "access your camera", "access your microphone",
    "access your location", "read your browser history", "view your saved passwords",
    "access your photos", "control your keyboard", "see your screen",
    "access your contacts", "send emails on your behalf", "access your bank details",
    "access your nuclear launch codes", "access your fridge", "adopt your cat",
    "borrow your Wi-Fi", "read your mind", "rearrange your desktop",
    "install more dogs", "eat your homework", "know what you did last summer",
    "pet your actual dog", "download more RAM", "become your best friend",
]

MESSAGES = [
    ("John Dog has detected %s threats on your computer", ["Fix All", "Ignore"]),
    ("Critical Error:\ndog.exe has stopped working", ["OK"]),
    ("Your PC is now 100% dog", ["Nice", "Wow"]),
    ("Warning: your computer has\ntoo few dogs", ["Add dogs"]),
    ("Your files have been\nreplaced with dogs", ["Oh no", "Good"]),
]

SCAN_FILES = [
    "secret_cat_pics", "homework_final_FINAL", "dog.conf", "passwords.txt",
    "bad_boy.log", "definitely_not_taxes", "fetch.exe", "browser_history",
]

TERMINAL_JOBS = [
    "Downloading more dogs", "Uploading your files to dog.cloud",
    "Bypassing cat firewall", "Reticulating treats", "Installing bark.dll",
    "Encrypting your snacks", "Contacting the good boy server",
    "Compiling zoomies", "Extracting fetch.exe",
]

CHAT_REPLIES = [
    "Woof.", "John Dog has noted your concerns.", "Have you tried turning yourself off and on again?",
    "I am not a real doctor, but I am a real dog.", "Please hold. Your call is important to the dog.",
    "That sounds like a cat problem.", "Bark bark. (That means yes.)", "Can I interest you in more dogs?",
    "I'm sorry, I only speak woof.", "Interesting. Tell me more about your treats.",
]

SPEECH = [
    "Your computer is now a dog", "John Dog has entered the chat",
    "Please do not feed the virus", "Woof woof. That means hello",
]

TASKS = [
    "johndog.exe", "bark.exe", "fetch.dll", "zoomies.sys", "treat_scanner.exe",
    "good_boy_service", "tail_wag_helper", "squirrel_detector.exe",
]

ICON_NAMES = ["dog.exe", "totally_not_a_virus", "more_dogs.zip", "free_RAM.exe", "john.dog"]


def alive(w):
    try:
        return bool(w.winfo_exists())
    except tk.TclError:
        return False


def find_tool(*names):
    for n in names:
        if shutil.which(n):
            return n
    return None


# --------------------------------------------------------------------------- sound

RATE = 22050


def _write_wav(name, samples):
    path = os.path.join(ASSET_DIR, name + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 20000)) for s in samples))
    return path, len(samples) / RATE


def _tone(freq, dur, decay=3.0, vol=1.0):
    n = int(RATE * dur)
    return [vol * math.sin(2 * math.pi * freq * i / RATE) * math.exp(-decay * i / n) for i in range(n)]


def _bark(pitch):
    n = int(RATE * 0.28)
    out, phase = [], 0.0
    for i in range(n):
        t = i / n
        phase += 2 * math.pi * pitch * (1.5 - 0.8 * t) / RATE
        env = min(1.0, i / (0.01 * RATE)) * math.exp(-5 * t)
        out.append(env * (math.sin(phase) + 0.5 * math.sin(2 * phase) + 0.3 * random.uniform(-1, 1)))
    return out


def _siren():
    n = int(RATE * 1.6)
    out, phase = [], 0.0
    for i in range(n):
        phase += 2 * math.pi * (700 + 300 * math.sin(2 * math.pi * 1.5 * i / RATE)) / RATE
        out.append(0.6 * math.sin(phase))
    return out


def _dialup():
    out = []
    for _ in range(24):
        f = random.choice([1200, 1500, 1800, 2100, 2400])
        out += [0.5 * s + 0.4 * random.uniform(-1, 1) for s in _tone(f, 0.08, decay=0.5)]
    return out


class Audio:
    def __init__(self):
        self.files = {}
        self.durs = {}
        self.procs = []
        self.live = []
        self.n = 0
        self.last = 0.0
        self.mp3 = os.path.join(ASSET_DIR, "johdogjohn.mp3")
        self.music = None
        self.music_proc = None
        if IS_WIN:
            import ctypes
            self.ctypes = ctypes
            self.mci_send = ctypes.windll.winmm.mciSendStringW
        else:
            self.wav_player = find_tool("paplay", "aplay", "ffplay", "mpv", "play")
            self.mp3_player = find_tool("ffplay", "mpv", "mpg123", "cvlc")
            self.speaker = find_tool("espeak-ng", "espeak", "spd-say")

    def prepare(self):
        os.makedirs(ASSET_DIR, exist_ok=True)
        with open(self.mp3, "wb") as f:
            f.write(base64.b64decode("".join(SOUND_MP3_B64.split())))
        sounds = {
            "bark1": _bark(300), "bark2": _bark(380), "bark3": _bark(240),
            "ding": _tone(880, 0.5),
            "error": _tone(440, 0.18, 1.0) + _tone(330, 0.3, 2.0),
            "chime": _tone(523, 0.15, 1.0) + _tone(659, 0.15, 1.0) + _tone(784, 0.15, 1.0) + _tone(1046, 0.5),
            "siren": _siren(),
            "dialup": _dialup(),
        }
        for name, samples in sounds.items():
            self.files[name], self.durs[name] = _write_wav(name, samples)

    def mci(self, cmd):
        buf = self.ctypes.create_unicode_buffer(128)
        self.mci_send(cmd, buf, 128, None)
        return buf.value

    def start_music(self):
        if IS_WIN:
            self.mci('open "%s" type mpegvideo alias jdmusic' % self.mp3)
            self.mci("play jdmusic repeat")
            self.music = True
            return
        cmds = {
            "ffplay": ["ffplay", "-loglevel", "quiet", "-nodisp", "-loop", "0", self.mp3],
            "mpv": ["mpv", "--no-video", "--really-quiet", "--loop=inf", self.mp3],
            "mpg123": ["mpg123", "-q", "--loop", "-1", self.mp3],
            "cvlc": ["cvlc", "--intf", "dummy", "--loop", self.mp3],
        }
        if self.mp3_player:
            self.music_proc = subprocess.Popen(
                cmds[self.mp3_player], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

    def stop_music(self):
        if IS_WIN and self.music:
            self.mci("close jdmusic")
            self.music = None
        if self.music_proc and self.music_proc.poll() is None:
            self.music_proc.terminate()

    def keepalive(self):
        now = time.monotonic()
        if IS_WIN:
            if self.music and self.mci("status jdmusic mode") == "stopped":
                self.mci("seek jdmusic to start")
                self.mci("play jdmusic")
            for alias, t in list(self.live):
                if now > t:
                    self.mci("close " + alias)
                    self.live.remove((alias, t))
        else:
            self.procs = [p for p in self.procs if p.poll() is None]

    def _spawn(self, cmd):
        try:
            self.procs.append(subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ))
        except OSError:
            pass

    def _play_wav(self, path):
        if IS_WIN:
            self.n += 1
            alias = "e%d" % self.n
            self.mci('open "%s" type waveaudio alias %s' % (path, alias))
            self.mci("play " + alias)
            return alias
        cmds = {
            "paplay": ["paplay", path],
            "aplay": ["aplay", "-q", path],
            "ffplay": ["ffplay", "-loglevel", "quiet", "-nodisp", "-autoexit", path],
            "mpv": ["mpv", "--no-video", "--really-quiet", path],
            "play": ["play", "-q", path],
        }
        if self.wav_player and len(self.procs) < 12:
            self._spawn(cmds[self.wav_player])

    def effect(self, name, throttle=0.25):
        now = time.monotonic()
        if now - self.last < throttle or name not in self.files:
            return
        self.last = now
        alias = self._play_wav(self.files[name])
        if IS_WIN and alias:
            self.live.append((alias, now + self.durs[name] + 0.3))

    def bark(self):
        if random.random() < 0.5:
            self.effect(random.choice(["bark1", "bark2", "bark3"]))
            return
        now = time.monotonic()
        if now - self.last < 0.25:
            return
        self.last = now
        start = random.uniform(0, 9)
        if IS_WIN:
            self.n += 1
            alias = "b%d" % self.n
            self.mci('open "%s" type mpegvideo alias %s' % (self.mp3, alias))
            self.mci("play %s from %d to %d" % (alias, start * 1000, start * 1000 + 700))
            self.live.append((alias, now + 1.2))
        elif self.mp3_player == "ffplay" and len(self.procs) < 12:
            self._spawn(["ffplay", "-loglevel", "quiet", "-nodisp", "-autoexit",
                         "-ss", "%.1f" % start, "-t", "0.7", self.mp3])
        else:
            self.effect(random.choice(["bark1", "bark2", "bark3"]), throttle=0)

    def speak(self, text):
        if IS_WIN:
            script = (
                "Add-Type -AssemblyName System.Speech;"
                "(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('%s')" % text
            )
            try:
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script],
                    creationflags=0x08000000,
                )
            except OSError:
                pass
        elif self.speaker:
            self._spawn([self.speaker, text])

    def shutdown(self):
        self.stop_music()
        if IS_WIN:
            try:
                self.mci("close all")
            except Exception:
                pass
        for p in self.procs:
            if p.poll() is None:
                p.terminate()


# --------------------------------------------------------------------------- images

class Images:
    def __init__(self):
        self.base = tk.PhotoImage(data="".join(DOG_PNG_B64.split()))
        self.cache = {1: self.base}

    def get(self, sub=1):
        if sub not in self.cache:
            self.cache[sub] = self.base.subsample(sub)
        return self.cache[sub]


# --------------------------------------------------------------------------- the prank

class Prank:
    def __init__(self, root, audio):
        self.root = root
        self.audio = audio
        self.img = Images()
        self.start = time.monotonic()
        self.quitting = False
        self.busy = False
        self.stop_flag = False
        self.dialogs = []
        self.pos = {}
        self.floaters = []
        self.cursor_wins = []
        self.history = []
        self.kinds = [
            # builder, weight, shaky, sound
            (self.build_permission, 6, True, "bark"),
            (self.build_message, 4, True, "error"),
            (self.build_scan, 2, True, "ding"),
            (self.build_terminal, 1, False, "ding"),
            (self.build_image, 3, True, "bark"),
            (self.build_chat, 1, False, "ding"),
            (self.build_password, 1, False, "ding"),
            (self.build_clickgame, 1, True, "error"),
            (self.build_countdown, 1, False, "siren"),
            (self.build_taskmgr, 1, False, "ding"),
        ]
        self.events = [
            self.ev_flash, self.ev_rain, self.ev_bounce, self.ev_bsod,
            self.ev_wallpaper, self.ev_icons, self.ev_speech, self.ev_dialup,
        ]

    # -- helpers
    def elapsed(self):
        return time.monotonic() - self.start

    def max_dialogs(self):
        return min(30, 12 + int(self.elapsed() // 10))

    def screen(self):
        return self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def later(self, ms, fn):
        self.root.after(ms, lambda: None if self.quitting else fn())

    def fullscreen_window(self, bg):
        sw, sh = self.screen()
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg=bg)
        w.geometry("%dx%d+0+0" % (sw, sh))
        return w

    # -- startup
    def run(self):
        root = self.root
        root.title("John Dog")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        tk.Label(root, image=self.img.get(1), bd=0).pack()
        sw, sh = self.screen()
        root.geometry("+%d+%d" % ((sw - 225) // 2, (sh - 225) // 2))
        root.bind_all("<KeyPress-Control_L>", self.request_quit)
        root.bind_all("<KeyPress-Control_R>", self.request_quit)
        root.bind_all("<KeyPress-Escape>", self.request_quit)
        signal.signal(signal.SIGINT, lambda *_: setattr(self, "stop_flag", True))
        try:
            signal.signal(signal.SIGTERM, lambda *_: setattr(self, "stop_flag", True))
        except (ValueError, OSError):
            pass
        root.update()
        root.focus_force()

        self.audio.start_music()
        self.tick()
        self.root.after(70, self.shake)
        self.root.after(33, self.move_floaters)
        self.root.after(1500, self.spawn_dialog)
        self.root.after(3000, self.ambient)
        self.root.after(2000, self.setup_cursor_dog)
        self.root.after(random.randint(15000, 25000), self.next_event)

    def tick(self):
        if self.quitting:
            return
        if self.stop_flag:
            self.request_quit()
            return
        if IS_WIN:
            import ctypes
            if ctypes.windll.user32.GetAsyncKeyState(0x11) & 0x8000:
                self.request_quit()
                return
        self.audio.keepalive()
        self.root.after(50, self.tick)

    # -- dialogs
    def spawn_dialog(self):
        if self.quitting:
            return
        if self.busy or len(self.dialogs) >= self.max_dialogs():
            return
        builder, _w, shaky, sound = random.choices(self.kinds, weights=[k[1] for k in self.kinds])[0]

        d = tk.Toplevel(self.root)
        d.title("John Dog")
        d.attributes("-topmost", True)
        d.resizable(False, False)
        if builder == self.build_image:
            d.overrideredirect(True)
            body = tk.Frame(d)
        else:
            body = ttk.Frame(d, padding=16)
        body.pack()
        builder(d, body)

        sw, sh = self.screen()
        x = random.randint(0, max(0, sw - 460))
        y = random.randint(0, max(0, sh - 320))
        d.geometry("+%d+%d" % (x, y))
        self.dialogs.append(d)
        if shaky:
            self.pos[d] = [x, y]
        d.protocol("WM_DELETE_WINDOW", d.destroy)
        d.bind("<Destroy>", lambda e, d=d: self.on_closed(d) if e.widget is d else None)

        if sound == "bark":
            self.audio.bark()
        else:
            self.audio.effect(sound)

    def on_closed(self, d):
        if d in self.dialogs:
            self.dialogs.remove(d)
        self.pos.pop(d, None)
        if not self.quitting:
            for _ in range(2):
                self.later(random.randint(150, 600), self.spawn_dialog)

    def ambient(self):
        if self.quitting:
            return
        self.spawn_dialog()
        self.root.after(max(400, int(3000 - self.elapsed() * 30)), self.ambient)

    def shake(self):
        if self.quitting:
            return
        sw, sh = self.screen()
        for d, p in list(self.pos.items()):
            p[0] = min(max(0, p[0] + random.randint(-2, 2)), sw - 100)
            p[1] = min(max(0, p[1] + random.randint(-2, 2)), sh - 100)
            try:
                d.geometry("+%d+%d" % (p[0], p[1]))
            except tk.TclError:
                pass
        self.root.after(70, self.shake)

    # -- dialog contents
    def build_permission(self, d, body):
        ttk.Label(body, text='"John Dog" would like to\n%s' % random.choice(REQUESTS),
                  justify="center").pack()
        area = tk.Frame(body, width=300, height=100)
        area.pack()
        deny = ttk.Button(area, text="Don't Allow", command=d.destroy)
        allow = ttk.Button(area, text="Allow", command=d.destroy)
        deny.place(x=10, y=30, width=130, height=34)
        allow.place(x=160, y=30, width=130, height=34)
        dodges = [0]

        def dodge(_e):
            if dodges[0] < 6:
                dodges[0] += 1
                deny.place(x=random.randint(0, 170), y=random.randint(0, 64))

        deny.bind("<Enter>", dodge)

    def build_message(self, d, body):
        text, buttons = random.choice(MESSAGES)
        if "%s" in text:
            text = text % random.randint(1000, 99999)
        ttk.Label(body, text=text, justify="center").pack(pady=(0, 14))
        row = ttk.Frame(body)
        row.pack()
        for b in buttons:
            ttk.Button(row, text=b, command=d.destroy).pack(side="left", padx=5)

    def build_scan(self, d, body):
        ttk.Label(body, text="John Dog is scanning your files...").pack(pady=(0, 8))
        bar = ttk.Progressbar(body, length=320, maximum=100)
        bar.pack()
        status = ttk.Label(body, text="")
        status.pack(pady=8)
        ttk.Button(body, text="Cancel", command=d.destroy).pack()

        def tick():
            if self.quitting or not alive(d):
                return
            bar["value"] = min(100, bar["value"] + random.uniform(1, 4))
            if bar["value"] >= 100:
                status.config(text="Scan complete. %d dogs found." % random.randint(1000, 9999))
                return
            status.config(text=random.choice(SCAN_FILES))
            d.after(150, tick)

        d.after(150, tick)

    def build_terminal(self, d, body):
        label = tk.Label(body, bg="black", fg="#33ff33", font=("Courier", 10), justify="left",
                         anchor="nw", width=56, height=12)
        label.pack()
        lines = []
        state = {"job": random.choice(TERMINAL_JOBS), "pct": 0}

        def tick():
            if self.quitting or not alive(d):
                return
            state["pct"] += random.randint(8, 25)
            if state["pct"] >= 100:
                lines.append("%s... [##########] done" % state["job"])
                del lines[:-10]
                state["job"] = random.choice(TERMINAL_JOBS)
                state["pct"] = 0
            n = state["pct"] // 10
            current = "%s... [%s%s] %d%%" % (state["job"], "#" * n, "-" * (10 - n), state["pct"])
            label.config(text="\n".join(lines + [current]))
            d.after(200, tick)

        tick()

    def build_image(self, d, body):
        pic = self.img.get(random.choice([2, 3, 4]))
        lbl = tk.Label(body, image=pic, bd=0)
        lbl.pack()
        lbl.bind("<Button-1>", lambda _e: d.destroy())

    def build_chat(self, d, body):
        d.title("John Dog Assistant")
        log = tk.Text(body, width=46, height=10, state="disabled", wrap="word")
        log.pack()
        entry = ttk.Entry(body, width=46)
        entry.pack(pady=(8, 0))

        def say(who, text):
            log.config(state="normal")
            log.insert("end", "%s: %s\n" % (who, text))
            log.see("end")
            log.config(state="disabled")

        def reply():
            if alive(d):
                say("John Dog", random.choice(CHAT_REPLIES))

        def send(_e=None):
            text = entry.get().strip()
            if text:
                entry.delete(0, "end")
                say("You", text)
                d.after(700, reply)

        entry.bind("<Return>", send)
        say("John Dog", "Hi! I'm the John Dog Assistant. How can I help?")
        say("John Dog", "(This chat is a joke. Nothing you type leaves this window.)")
        entry.focus_set()

    def build_password(self, d, body):
        ttk.Label(body, text="John Dog needs your administrator\npassword to continue.",
                  justify="center").pack()
        entry = ttk.Entry(body, show="*", width=30)
        entry.pack(pady=10)
        status = ttk.Label(body, text="")
        status.pack()
        state = {"failed": False}
        button = ttk.Button(body, text="OK")
        button.pack(pady=(8, 0))

        def submit(_e=None):
            if state["failed"]:
                d.destroy()
                return
            state["failed"] = True
            entry.delete(0, "end")
            status.config(text="Wrong. The password was woof.")
            button.config(text="Fine")
            self.audio.effect("error")

        button.config(command=submit)
        entry.bind("<Return>", submit)
        entry.focus_set()

    def build_clickgame(self, d, body):
        state = {"n": 0, "resets": 0}
        label = ttk.Label(body, text="Click Allow 5 times to stop the virus.\n(0/5)", justify="center")
        label.pack(pady=(0, 14))

        def click():
            state["n"] += 1
            if state["n"] < 5:
                label.config(text="Click Allow 5 times to stop the virus.\n(%d/5)" % state["n"])
            elif state["resets"] < 2:
                state["resets"] += 1
                state["n"] = 0
                label.config(text="Almost! Wrong dog. Starting over...\n(0/5)")
                self.audio.effect("error")
            else:
                label.config(text="Virus stopped!*\n*not really")
                button.config(text="Close", command=d.destroy)

        button = ttk.Button(body, text="Allow", command=click)
        button.pack()

    def build_countdown(self, d, body):
        n = [30]
        title = ttk.Label(body, text="Your PC will become a dog in", justify="center")
        title.pack()
        num = ttk.Label(body, text="30", font=("Helvetica", 36, "bold"))
        num.pack(pady=6)
        cancel = ttk.Button(body, text="Cancel")
        cancel.config(command=lambda: cancel.config(text="Cancel is disabled"))
        cancel.pack()

        def tick():
            if self.quitting or not alive(d):
                return
            n[0] -= 1
            if n[0] > 0:
                num.config(text=str(n[0]))
                if n[0] <= 5:
                    self.audio.effect("ding", throttle=0)
                d.after(1000, tick)
            else:
                num.config(text="WOOF")
                title.config(text="You are now a dog.")
                cancel.config(text="Good boy", command=d.destroy)
                self.audio.bark()
                d.after(3000, lambda: d.destroy() if alive(d) else None)

        d.after(1000, tick)

    def build_taskmgr(self, d, body):
        d.title("John Dog Task Manager")
        tree = ttk.Treeview(body, columns=("cpu", "mem"), height=8)
        tree.heading("#0", text="Process")
        tree.heading("cpu", text="CPU")
        tree.heading("mem", text="Memory")
        tree.column("#0", width=200)
        tree.column("cpu", width=90, anchor="e")
        tree.column("mem", width=110, anchor="e")
        tree.pack()
        ids = [tree.insert("", "end", text=t) for t in TASKS]
        ttk.Button(body, text="End Task", command=lambda: self.audio.effect("error")).pack(pady=(8, 0))

        def tick():
            if self.quitting or not alive(d):
                return
            for i in ids:
                tree.item(i, values=("%d%%" % random.randint(80, 9999), "%d MB" % random.randint(500, 99999)))
            d.after(500, tick)

        tick()

    # -- cursor dog and trail
    def setup_cursor_dog(self):
        if self.quitting:
            return
        for sub in (3, 4, 5, 5):
            w = tk.Toplevel(self.root)
            w.overrideredirect(True)
            w.attributes("-topmost", True)
            lbl = tk.Label(w, image=self.img.get(sub), bd=0)
            lbl.pack()
            self.cursor_wins.append(w)
        self.follow()

    def follow(self):
        if self.quitting:
            return
        x, y = self.root.winfo_pointerxy()
        self.history.append((x, y))
        del self.history[:-40]
        for i, w in enumerate(self.cursor_wins):
            hx, hy = self.history[max(0, len(self.history) - 1 - i * 5)]
            try:
                w.geometry("+%d+%d" % (hx + 16, hy + 16))
            except tk.TclError:
                pass
        self.root.after(30, self.follow)

    # -- floating things (icons, bouncing dog, rain)
    def make_floater(self, image, x, y, vx, vy, ttl, kind, text=None):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        lbl = tk.Label(w, image=image, text=text, compound="top", bd=0)
        lbl.pack()
        lbl.bind("<Button-1>", lambda _e: w.destroy())
        w.geometry("+%d+%d" % (x, y))
        w.update_idletasks()
        self.floaters.append({
            "win": w, "x": x, "y": y, "vx": vx, "vy": vy, "kind": kind,
            "w": w.winfo_reqwidth(), "h": w.winfo_reqheight(), "die": time.monotonic() + ttl,
        })

    def move_floaters(self):
        if self.quitting:
            return
        sw, sh = self.screen()
        now = time.monotonic()
        for f in list(self.floaters):
            if not alive(f["win"]) or now > f["die"]:
                if alive(f["win"]):
                    f["win"].destroy()
                self.floaters.remove(f)
                continue
            f["x"] += f["vx"]
            f["y"] += f["vy"]
            if f["kind"] == "rain":
                if f["y"] > sh:
                    f["win"].destroy()
                    self.floaters.remove(f)
                    continue
            else:
                hit_x = hit_y = False
                if f["x"] <= 0 or f["x"] + f["w"] >= sw:
                    f["vx"] = -f["vx"]
                    f["x"] = max(0, min(f["x"], sw - f["w"]))
                    hit_x = True
                if f["y"] <= 0 or f["y"] + f["h"] >= sh:
                    f["vy"] = -f["vy"]
                    f["y"] = max(0, min(f["y"], sh - f["h"]))
                    hit_y = True
                if f["kind"] == "bounce" and hit_x and hit_y:
                    f["die"] = now + 1.5
                    self.audio.effect("chime", throttle=0)
                    self.flash(cycles=2)
            try:
                f["win"].geometry("+%d+%d" % (f["x"], f["y"]))
            except tk.TclError:
                pass
        self.root.after(33, self.move_floaters)

    # -- random events
    def next_event(self):
        if self.quitting:
            return
        if not self.busy:
            random.choice(self.events)()
        self.root.after(random.randint(20000, 45000), self.next_event)

    def ev_flash(self):
        self.flash(cycles=6, siren=True)

    def flash(self, cycles=6, siren=False):
        if self.busy and siren:
            return
        w = self.fullscreen_window("#cc0000")
        tk.Label(w, text="WARNING!!", fg="white", bg="#cc0000", font=("Helvetica", 80, "bold")).place(
            relx=0.5, rely=0.5, anchor="center")
        if siren:
            self.busy = True
            self.audio.effect("siren", throttle=0)
        state = {"i": 0}

        def toggle():
            if self.quitting or not alive(w):
                return
            state["i"] += 1
            if state["i"] > cycles * 2:
                w.destroy()
                if siren:
                    self.busy = False
                return
            color = "#cc0000" if state["i"] % 2 == 0 else "#550000"
            w.configure(bg=color)
            for child in w.winfo_children():
                child.configure(bg=color)
            w.after(150, toggle)

        w.after(150, toggle)

    def ev_rain(self):
        sw, _sh = self.screen()
        for i in range(20):
            self.later(i * 250, lambda: self.make_floater(
                self.img.get(5), random.randint(0, max(0, sw - 50)), -50,
                0, random.randint(6, 14), 30, "rain"))

    def ev_bounce(self):
        sw, sh = self.screen()
        self.make_floater(self.img.get(2), random.randint(0, sw // 2), random.randint(0, sh // 2),
                          random.choice([-6, 6]), random.choice([-5, 5]), 30, "bounce")

    def ev_icons(self):
        sw, sh = self.screen()
        for name in random.sample(ICON_NAMES, 4):
            self.make_floater(self.img.get(5), random.randint(0, sw - 120), random.randint(0, sh - 120),
                              random.choice([-3, -2, 2, 3]), random.choice([-3, -2, 2, 3]), 25, "icon", text=name)

    def ev_speech(self):
        self.audio.speak(random.choice(SPEECH))

    def ev_dialup(self):
        self.audio.effect("dialup", throttle=0)

    def ev_wallpaper(self):
        self.busy = True
        sw, sh = self.screen()
        w = self.fullscreen_window("black")
        canvas = tk.Canvas(w, width=sw, height=sh, highlightthickness=0, bg="black")
        canvas.pack()
        tile = self.img.get(2)
        for x in range(0, sw, 112):
            for y in range(0, sh, 112):
                canvas.create_image(x, y, image=tile, anchor="nw")
        canvas.create_rectangle(sw // 2 - 260, sh // 2 - 40, sw // 2 + 260, sh // 2 + 40, fill="white")
        canvas.create_text(sw // 2, sh // 2, text="John Dog changed your wallpaper",
                           font=("Helvetica", 22, "bold"))
        self.audio.effect("chime", throttle=0)

        def done():
            if alive(w):
                w.destroy()
            self.busy = False

        self.later(3500, done)

    def ev_bsod(self):
        self.busy = True
        w = self.fullscreen_window("#0078d7")
        tk.Label(w, text=":(", fg="white", bg="#0078d7", font=("Segoe UI", 110)).place(x=120, y=80)
        tk.Label(w, text="Your PC ran into a problem and needs to restart.\n"
                         "We're just collecting some dog info, then we'll restart for you.",
                 fg="white", bg="#0078d7", font=("Segoe UI", 22), justify="left").place(x=120, y=330)
        tk.Label(w, text="Stop code: JOHN_DOG_EXCEPTION", fg="white", bg="#0078d7",
                 font=("Segoe UI", 14)).place(x=120, y=470)
        self.audio.effect("error", throttle=0)

        def done():
            if alive(w):
                w.destroy()
            self.busy = False

        self.later(4000, done)

    # -- quitting
    def request_quit(self, *_):
        if self.quitting:
            return
        self.quitting = True
        self.audio.stop_music()
        for child in list(self.root.winfo_children()):
            try:
                child.destroy()
            except tk.TclError:
                pass
        self.show_exit()

    def show_exit(self):
        root = self.root
        sw, sh = self.screen()
        root.geometry("480x380+%d+%d" % ((sw - 480) // 2, (sh - 380) // 2))
        frame = tk.Frame(root, bg="white", bd=4, relief="ridge")
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="PRANK COMPLETE", bg="white", font=("Helvetica", 24, "bold")).pack(pady=(14, 4))
        tk.Label(frame, image=self.img.get(2), bd=0).pack()
        tk.Label(frame, bg="white", font=("Helvetica", 12), justify="center",
                 text="Gotcha! John Dog was just a joke.\n"
                      "Nothing was installed, deleted or sent anywhere.").pack(pady=8)
        ttk.Button(frame, text="Phew", command=root.destroy).pack()
        self.audio.effect("chime", throttle=0)
        root.bind_all("<Key>", lambda _e: root.destroy())
        root.after(8000, lambda: root.destroy() if alive(root) else None)
        root.after(100, root.focus_force)


# --------------------------------------------------------------------------- fake setup wizard

LICENSE = """JOHN DOG END USER LICENSE AGREEMENT

1. By clicking Next you agree that John Dog is a good boy.

2. You grant John Dog a perpetual, worldwide, royalty-free license to be petted.

3. You agree not to reverse engineer John Dog. He does not like it.

4. John Dog may, at his sole discretion, bark at any time, for any reason, including no reason.

5. You will provide treats upon request. "Treats" is defined as anything on your plate.

6. John Dog is not responsible for any squirrels, mail carriers or vacuum cleaners encountered while using the software.

7. You agree that all of your files are now dog files.

8. This agreement is governed by the laws of the Dog Kingdom, which are mostly about naps.

9. If any part of this agreement is held invalid, the remainder shall be replaced with more dogs.

10. Woof.

(This is a joke. Nothing is actually being installed.)
"""

INSTALL_STEPS = [
    (0, "Copying dogs..."),
    (15, "Registering woofs in the system registry..."),
    (30, "Teaching John Dog to fetch..."),
    (50, "Downloading more RAM..."),
    (70, "Calibrating tail wag sensors..."),
    (90, "Finalizing zoomies..."),
]


class Wizard:
    def __init__(self, audio):
        self.audio = audio
        self.done = False
        self.root = root = tk.Tk()
        root.title("John Dog Setup")
        root.resizable(False, False)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry("620x420+%d+%d" % ((sw - 620) // 2, (sh - 420) // 2))
        self.img = Images()
        root.protocol("WM_DELETE_WINDOW", self.cancel)

        side = tk.Frame(root, bg="#0b2a5b", width=160)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, image=self.img.get(2), bd=0).pack(pady=(30, 10))
        tk.Label(side, text="John Dog\nSetup", fg="white", bg="#0b2a5b",
                 font=("Helvetica", 16, "bold")).pack()

        right = tk.Frame(root)
        right.pack(side="right", fill="both", expand=True)
        bar = ttk.Frame(right, padding=(12, 10))
        bar.pack(side="bottom", fill="x")
        ttk.Separator(right).pack(side="bottom", fill="x")
        self.page = ttk.Frame(right, padding=18)
        self.page.pack(fill="both", expand=True)

        self.cancel_btn = ttk.Button(bar, text="Cancel", command=self.cancel)
        self.cancel_btn.pack(side="right", padx=(8, 0))
        self.next_btn = ttk.Button(bar, text="Next >", command=lambda: self.go(1))
        self.next_btn.pack(side="right")
        self.back_btn = ttk.Button(bar, text="< Back", command=lambda: self.go(-1))
        self.back_btn.pack(side="right", padx=8)

        self.pages = [self.p_welcome, self.p_license, self.p_location,
                      self.p_components, self.p_install, self.p_finish]
        self.i = 0
        self.show()

    def run(self):
        self.root.mainloop()
        return self.done

    def cancel(self):
        messagebox.showinfo("John Dog Setup",
                            "Cancel is not supported.\nJohn Dog has already been installed in your heart.",
                            parent=self.root)

    def go(self, delta):
        self.i = max(0, min(len(self.pages) - 1, self.i + delta))
        self.show()

    def show(self):
        for child in self.page.winfo_children():
            child.destroy()
        self.back_btn.config(state="normal" if self.i not in (0, 4, 5) else "disabled")
        self.next_btn.config(state="normal", text="Next >")
        self.pages[self.i]()

    def heading(self, text):
        ttk.Label(self.page, text=text, font=("Helvetica", 14, "bold")).pack(anchor="w", pady=(0, 10))

    def para(self, text):
        ttk.Label(self.page, text=text, wraplength=380, justify="left").pack(anchor="w", pady=4)

    def p_welcome(self):
        self.heading("Welcome to the John Dog Setup Wizard")
        self.para("This wizard will install John Dog on your computer.")
        self.para("It is recommended that you close all other dogs before continuing.")
        self.para("Click Next to continue.")

    def p_license(self):
        self.heading("License Agreement")
        text = tk.Text(self.page, width=44, height=11, wrap="word")
        text.insert("1.0", LICENSE)
        text.config(state="disabled")
        text.pack()
        var = tk.StringVar(value="yes")
        note = ttk.Label(self.page, text="", foreground="gray")

        def changed(*_):
            if var.get() == "no":
                var.set("yes")
                note.config(text="John Dog has accepted on your behalf.")

        var.trace_add("write", changed)
        ttk.Radiobutton(self.page, text="I accept the agreement", variable=var, value="yes").pack(anchor="w")
        ttk.Radiobutton(self.page, text="I accept the agreement (but louder)", variable=var,
                        value="loud").pack(anchor="w")
        ttk.Radiobutton(self.page, text="I do not accept the agreement", variable=var,
                        value="no").pack(anchor="w")
        note.pack(anchor="w")
        self.var = var

    def p_location(self):
        self.heading("Choose Install Location")
        self.para("Setup will install John Dog in the following folder.")
        row = ttk.Frame(self.page)
        row.pack(anchor="w", pady=6)
        default = r"C:\Program Files\John Dog" if IS_WIN else "/opt/john-dog"
        entry = ttk.Entry(row, width=34)
        entry.insert(0, default)
        entry.pack(side="left")
        ttk.Button(row, text="Browse...", command=lambda: messagebox.showinfo(
            "John Dog Setup", "That folder is full of dogs.", parent=self.root)).pack(side="left", padx=6)
        self.para("Space required: 9,999 GB\nSpace available: probably enough")

    def p_components(self):
        self.heading("Select Components")
        self.para("Choose the components you want to install.")
        note = ttk.Label(self.page, text="", foreground="gray")
        names = ["John Dog Core (required)", "Extra Dogs", "Barkbar Toolbar",
                 "Unlimited Zoomies", "Treat Dispenser Drivers"]
        for name in names:
            var = tk.BooleanVar(value=True)

            def changed(*_, var=var):
                if not var.get():
                    note.config(text="John Dog insists.")
                    self.root.after(400, lambda: var.set(True))

            var.trace_add("write", changed)
            ttk.Checkbutton(self.page, text=name, variable=var).pack(anchor="w", pady=2)
        note.pack(anchor="w", pady=6)
        self.next_btn.config(text="Install")

    def p_install(self):
        self.heading("Installing")
        self.para("Please wait while John Dog is installed.")
        bar = ttk.Progressbar(self.page, length=380, maximum=100)
        bar.pack(pady=10)
        status = ttk.Label(self.page, text="")
        status.pack(anchor="w")
        self.next_btn.config(state="disabled")
        state = {"v": 0}

        def step():
            if not alive(bar):
                return
            if state["v"] == 99 and not state.get("held"):
                state["held"] = True
                status.config(text="Almost there...")
                self.root.after(2500, step)
                return
            state["v"] += 1
            bar["value"] = state["v"]
            for threshold, text in INSTALL_STEPS:
                if state["v"] >= threshold and state["v"] < 99:
                    status.config(text=text)
            if state["v"] >= 100:
                self.audio.effect("chime", throttle=0)
                self.root.after(700, lambda: self.go(1) if alive(bar) else None)
                return
            self.root.after(random.randint(30, 90), step)

        self.root.after(500, step)

    def p_finish(self):
        self.heading("Completing John Dog Setup")
        self.para("John Dog has been installed on your computer.")
        var = tk.BooleanVar(value=True)
        note = ttk.Label(self.page, text="", foreground="gray")

        def changed(*_):
            if not var.get():
                note.config(text="John Dog insists.")
                self.root.after(400, lambda: var.set(True))

        var.trace_add("write", changed)
        ttk.Checkbutton(self.page, text="Launch John Dog", variable=var).pack(anchor="w", pady=10)
        note.pack(anchor="w")
        self.next_btn.config(text="Finish", command=self.finish)

    def finish(self):
        self.done = True
        self.root.destroy()


# --------------------------------------------------------------------------- main

def windows_setup():
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    if "--debug" not in sys.argv:
        try:
            console = ctypes.windll.kernel32.GetConsoleWindow()
            if console:
                ctypes.windll.user32.ShowWindow(console, 0)
        except Exception:
            pass


def main():
    args = sys.argv[1:]
    if IS_WIN:
        windows_setup()

    audio = Audio()
    audio.prepare()
    atexit.register(lambda: (audio.shutdown(), shutil.rmtree(ASSET_DIR, ignore_errors=True)))

    first_run = not os.path.exists(MARKER)
    if "--setup" in args or (first_run and "--no-setup" not in args):
        if not Wizard(audio).run():
            return
        try:
            with open(MARKER, "w") as f:
                f.write("john dog setup was shown\n")
        except OSError:
            pass

    root = tk.Tk()
    Prank(root, audio).run()
    root.mainloop()


# --------------------------------------------------------------------------- embedded assets

DOG_PNG_B64 = """
@@DOG_PNG@@
"""

SOUND_MP3_B64 = """
@@SOUND_MP3@@
"""

if __name__ == "__main__":
    main()
