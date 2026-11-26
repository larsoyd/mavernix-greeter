import json
import os
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from mavernix_greeter import admin_cli, cli


class AdminCli(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.conf = self.root / "greeter.toml"
        self.state = self.root / "state"
        self.state.mkdir()

    def test_write_and_reload_config(self):
        c = cli.load_config(str(self.conf))
        c["users"]["hidden"] = ["guest"]
        c["users"]["show_list"] = False
        c["sessions"]["default"] = "wayfire"
        c["power"]["show_buttons"] = False
        admin_cli.write_config(self.conf, c)
        self.assertEqual(self.conf.stat().st_mode & 0o777, 0o644)
        loaded = cli.load_config(str(self.conf))
        self.assertEqual(loaded["users"]["hidden"], ["guest"])
        self.assertFalse(loaded["users"]["show_list"])
        self.assertEqual(loaded["sessions"]["default"], "wayfire")
        self.assertFalse(loaded["power"]["show_buttons"])

    def test_set_refuses_non_root(self):
        with unittest.mock.patch("os.geteuid", return_value=1000):
            rc = admin_cli.main(["--config", str(self.conf), "--state", str(self.state), "set", "--show-list", "false"])
        self.assertEqual(rc, 2)
        self.assertFalse(self.conf.exists())

    def test_set_updates_config_as_root_and_rejects_bad_session(self):
        with unittest.mock.patch("os.geteuid", return_value=0):
            rc = admin_cli.main([
                "--config", str(self.conf), "--state", str(self.state),
                "set", "--show-list", "false", "--show-power", "false", "--default-session", "mavernix",
            ])
            self.assertEqual(rc, 0)
            loaded = cli.load_config(str(self.conf))
            self.assertFalse(loaded["users"]["show_list"])
            self.assertFalse(loaded["power"]["show_buttons"])
            self.assertEqual(loaded["sessions"]["default"], "mavernix")

            rc_bad = admin_cli.main([
                "--config", str(self.conf), "--state", str(self.state),
                "set", "--default-session", "../evil",
            ])
            self.assertEqual(rc_bad, 2)

    def test_status_reports_theme_and_config(self):
        cur = self.state / "theme" / "current"
        cur.mkdir(parents=True)
        (cur / "theme.json").write_text(json.dumps({"id": "sea-lion", "name": "Sea Lion"}))
        info = admin_cli.status_info(self.conf, self.state, user="ada", data_dirs=[])
        self.assertEqual(info["installed_theme"], {"id": "sea-lion", "name": "Sea Lion"})
        self.assertTrue(info["config"]["power"]["show_buttons"])
        self.assertFalse(info["sync_enabled"])


if __name__ == "__main__":
    unittest.main()
