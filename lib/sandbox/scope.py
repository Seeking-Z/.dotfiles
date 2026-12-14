import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from launcher import HERE, PROFILE, check, clean

check.limits(json.loads(sys.argv[1]))
work = Path(sys.argv[2])
opts = json.loads((work / "request").read_text())
profile = work / "instance.profile"
includes = [PROFILE, *(PROFILE.with_name(f"sandbox-{flag}.inc") for flag in ("share", "gui") if opts[flag])]
profile.write_text("".join(f"include {path}\n" for path in includes))
command = ["/usr/bin/firejail", "--quiet", f"--profile={profile}", "--",
           "/usr/bin/python3", "-IB", HERE / "environment.py", *sys.argv[2:]]
if opts["gui"]:
    from display import display
    sys.exit(display(work, command))
os.execve(command[0], command, clean())
