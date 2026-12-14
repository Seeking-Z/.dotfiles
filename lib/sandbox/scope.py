import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from launcher import HERE, PROFILE, check, clean

check.limits(json.loads(sys.argv[1]))
profile = PROFILE
if json.loads((Path(sys.argv[2]) / "request").read_text())["share"]:
    profile = Path(sys.argv[2]) / "share.profile"
    profile.write_text(f"include {PROFILE}\ninclude {PROFILE.with_name('sandbox-share.inc')}\n")
os.execve("/usr/bin/firejail", ["firejail", "--quiet", f"--profile={profile}", "--",
          "/usr/bin/python3", "-IB", HERE / "environment.py", *sys.argv[2:]], clean())
