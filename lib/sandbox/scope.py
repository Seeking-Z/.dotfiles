import json
import os
from pathlib import Path
import sys
import signal
import subprocess
import select
from contextlib import nullcontext

sys.path.insert(0, str(Path(__file__).resolve().parent))
from launcher import HERE, PROFILE, check, clean, registry
from display import display

check.limits(json.loads(sys.argv[1]))
work = Path(sys.argv[2])
opts = json.loads((work / "request").read_text())
profile = work / "instance.profile"
includes = [PROFILE, *(PROFILE.with_name(f"sandbox-{flag}.inc") for flag in ("share", "gui") if opts[flag])]
profile.write_text("".join(f"include {path}\n" for path in includes))
command = ["/usr/bin/firejail", "--quiet", f"--profile={profile}", "--",
           "/usr/bin/python3", "-IB", HERE / "environment.py", *sys.argv[2:]]

# Monitor a pinned process identity even if the launcher is killed without a signal handler.
parent = os.pidfd_open(opts["supervisor"])
stopping = False


def stop(*_):
    global stopping
    stopping = True


for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
    signal.signal(sig, stop if sig != signal.SIGINT else lambda *_: None)
try:
    with display(work) if opts["gui"] else nullcontext() as compositor:
        app = subprocess.Popen(command, env=clean())
        while app.poll() is None:
            if (stopping or select.select([parent], [], [], .15)[0] or
                    (compositor is not None and compositor.poll() is not None)):
                app.terminate()
                try:
                    app.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    app.kill()
                    app.wait()
                break
        sys.exit(app.returncode)
finally:
    if select.select([parent], [], [], 0)[0]:
        with registry():
            pass
