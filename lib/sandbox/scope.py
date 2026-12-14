import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from launcher import HERE, PROFILE, check, clean

check.limits(json.loads(sys.argv[1]))
os.execve("/usr/bin/firejail", ["firejail", "--quiet", f"--profile={PROFILE}", "--",
          "/usr/bin/python3", "-IB", HERE / "environment.py", *sys.argv[2:]], clean())
