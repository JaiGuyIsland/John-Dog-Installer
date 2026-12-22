#!/usr/bin/env python3
"""Builds ../johndog_portable.py by embedding the dog image and the song into the template."""
import base64
import os
import subprocess
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def b64_lines(data):
    return "\n".join(textwrap.wrap(base64.b64encode(data).decode(), 100))


with tempfile.TemporaryDirectory() as tmp:
    png = os.path.join(tmp, "dog.png")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(ROOT, "dog(john).jpg"), png],
        check=True,
    )
    dog = open(png, "rb").read()

mp3 = open(os.path.join(ROOT, "johdogjohn.mp3"), "rb").read()
template = open(os.path.join(HERE, "johndog_template.py")).read()
out = template.replace("@@DOG_PNG@@", b64_lines(dog)).replace("@@SOUND_MP3@@", b64_lines(mp3))
target = os.path.join(ROOT, "johndog_portable.py")
open(target, "w").write(out)
os.chmod(target, 0o755)
print("wrote", target, "(%d KB)" % (len(out) // 1024))
