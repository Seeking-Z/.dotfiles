import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib/sandbox"))
import display
import gpu


class Desktop(unittest.TestCase):
    def test_hyprland_startup(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "display").mkdir()
            args, env = [], {}
            with patch.object(gpu, "prepare", return_value="renderD129"), \
                    patch.object(gpu, "mounts", return_value=[]):
                command = display.accelerated(work, args, env, False)
            self.assertEqual(command, ["start-hyprland", "--", "--config", "/desktop.lua"])
            for target, source in (("/desktop.lua", ".config/sandbox/desktop/hyprland.lua"),
                                   ("/appearance.lua", ".config/hypr/modules/look_and_feel.lua"),
                                   ("/tools/Xwayland", ".config/sandbox/desktop/Xwayland")):
                index = args.index(target)
                self.assertEqual(args[index-2:index], ["--ro-bind", ROOT / source])
            self.assertTrue(os.access(ROOT / ".config/sandbox/desktop/Xwayland", os.X_OK))
            self.assertEqual(env["XAUTHORITY"], "/Xauthority")
            self.assertEqual(env["SANDBOX_CHECK"], "0")

    def test_render_node_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ("card2", "../renderD129", "renderD129/../card2", "/dev/dri/renderD129"):
                with self.assertRaises(ValueError):
                    gpu.mounts(work, name)
            metadata = work / "gpu-sys"
            char = metadata / "dev/char"
            char.mkdir(parents=True)
            (char / "226:129").symlink_to("/sys/class/drm/renderD129")
            node = Path("/dev/dri/renderD129")
            with patch.object(Path, "lstat") as device:
                device.return_value.st_mode = stat.S_IFCHR
                device.return_value.st_rdev = os.makedev(226, 129)
                self.assertEqual(gpu.mounts(work, node.name),
                                 ["--dev-bind", node, node, "--ro-bind", metadata, "/sys"])
                with self.assertRaises(ValueError):
                    gpu.mounts(work, "renderD128")
                device.return_value.st_rdev = os.makedev(226, 2)
                with self.assertRaises(ValueError):
                    gpu.mounts(work, node.name)

    def test_session(self):
        desktop = ROOT / ".config/sandbox/desktop"
        config = (desktop / "sway.conf").read_text()
        self.assertNotIn("include ", config)
        self.assertNotIn("exec_always", config)
        self.assertEqual(config.count("workspace number"), 10)
        self.assertIn("xwayland force", config)
        self.assertNotIn("standard_session_servicedirs", (desktop / "session.conf").read_text())
        self.assertNotIn("systemctl", config)

    def test_key_recovery(self):
        subprocess.run(["lua", "-"], cwd=ROOT, check=True, text=True, input=r'''
local current,win="",{pid=25,address="window"}
local stamp="12"
local process="Hyprland"
local escape,focus,timer
hl={
    define_submap=function(name,fn) fn() end,
    bind=function(keys,callback) assert(keys=="CTRL + SHIFT + ESCAPE") escape=callback end,
    get_active_window=function() return win end, get_current_submap=function() return current end,
    dispatch=function(value) current=value end, dsp={submap=function(value) return value end},
    on=function(name,callback) focus=callback end, timer=function(callback) timer=callback end,
}
local verify="1"
os.getenv=function(name)
    if name=="DOTFILES_VERIFY_HYPRLAND" then return verify end
    return "/run/user/1000"
end
dofile(".config/hypr/modules/sandbox.lua")
assert(timer==nil)
verify=nil
dofile(".config/hypr/modules/sandbox.lua")
assert(timer==focus)
io.open=function(path)
    local value
    if path:match("window%-25$") then value=stamp
    else value="25 (" .. process .. ") S " .. string.rep("0 ",18) .. "12" end
    if value then return {read=function() return value end,close=function() end} end
end
focus() assert(current=="sandbox")
escape() focus() assert(current=="reset")
win=nil focus()
win={pid=25,address="window"} focus() assert(current=="sandbox")
process="kitty" focus() assert(current=="reset")
process="weston" focus() assert(current=="sandbox")
stamp=nil timer() assert(current=="reset")
stamp="13" focus() assert(current=="reset")
''')
