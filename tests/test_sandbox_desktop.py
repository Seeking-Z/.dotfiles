from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Desktop(unittest.TestCase):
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
local original=io.open
local escape,focus
hl={
    define_submap=function(name,fn) fn() end,
    bind=function(keys,callback) assert(keys=="CTRL + SHIFT + ESCAPE") escape=callback end,
    get_active_window=function() return win end, get_current_submap=function() return current end,
    dispatch=function(value) current=value end, dsp={submap=function(value) return value end},
    on=function(name,callback) focus=callback end, timer=function() end,
}
os.getenv=function() return "/run/user/1000" end
dofile(".config/hypr/modules/sandbox.lua")
io.open=function(path)
    local value
    if path:match("window%-25$") then value=stamp
    else value="25 (weston) S " .. string.rep("0 ",18) .. "12" end
    if value then return {read=function() return value end,close=function() end} end
end
focus() assert(current=="sandbox")
escape() focus() assert(current=="reset")
win=nil focus()
win={pid=25,address="window"} focus() assert(current=="sandbox")
stamp=nil focus() assert(current=="reset")
stamp="13" focus() assert(current=="reset")
''')
