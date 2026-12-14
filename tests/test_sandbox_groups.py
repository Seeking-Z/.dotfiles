from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "system/sandbox/network"))
import policy


class Groups(unittest.TestCase):
    def test_allocation(self):
        active = {}
        for name, groups in (("a", ["web"]), ("b", ["web", "db", "db"]), ("c", ["db"]), ("d", ["other"])):
            item = policy.allocate(dict(name=name, group=groups, lan=False, online=False), active)
            active[name] = item
        a, b, c, d = [i["groups"] for i in active.values()]
        self.assertEqual(a["web"]["bridge"], b["web"]["bridge"])
        self.assertNotEqual(a["web"]["addr"], b["web"]["addr"])
        self.assertEqual(c["db"]["subnet"], b["db"]["subnet"])
        self.assertNotEqual(c["db"]["subnet"], a["web"]["subnet"])
        self.assertNotEqual(d["other"]["subnet"], a["web"]["subnet"])
        with self.assertRaises(ValueError):
            policy.allocate(dict(name="a", group=["db"], lan=True, online=False), active)

    def test_untrusted_requests(self):
        base = dict(name="a", group=["lab"], lan=False, online=True)
        for invalid in ({"uid": 0}, {"group": ["../net"]}, {"online": 1}, {"group": list("abcd")},
                        {"name": "A"}, {"dev": "wlan0"}, {"pid": 1}, {"group": None}):
            with self.assertRaises(ValueError):
                policy.validate({**base, **invalid})
