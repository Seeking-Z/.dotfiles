import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).resolve().parents[1] / ".local/bin/scripts/restore-wallpaper.py"


class WallpaperRestoreTests(unittest.TestCase):
    def test_missing_shared_and_reconnected_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            internal, external = (Path(tmp) / name for name in ("internal", "external"))
            config = Mock(backend="linux-wallpaperengine", monitors=["eDP-1", "HDMI-A-1"],
                          wallpapers=[internal, external])
            changer = Mock()
            modules = {"waypaper.config": SimpleNamespace(Config=lambda: config),
                       "waypaper.changer": changer}
            layers = {}
            data = {"monitors": [{"name": m} for m in config.monitors], "layers": layers}
            restore = runpy.run_path(str(SCRIPT))["restore"]
            with patch.dict(sys.modules, modules), patch.dict(restore.__globals__, hypr_json=data.__getitem__):
                restore()
                changer.seek_and_destroy.assert_not_called()
                changer.change_with_linux_wallpaperengine.assert_not_called()
                internal.touch()
                restore()
                changer.change_with_linux_wallpaperengine.assert_called_once_with(internal, config, "eDP-1")
                changer.reset_mock()
                for monitor in config.monitors:
                    layers[monitor] = {"levels": {"1": [{"pid": 123, "namespace": "linux-wallpaperengine"}]}}
                restore()
                changer.seek_and_destroy.assert_not_called()
                changer.change_with_linux_wallpaperengine.assert_not_called()
                external.touch()
                restore()
                changer.seek_and_destroy.assert_called_once_with("linux-wallpaperengine")
                self.assertEqual([c.args for c in changer.change_with_linux_wallpaperengine.call_args_list],
                                 [(internal, config, "eDP-1"), (external, config, "HDMI-A-1")])
