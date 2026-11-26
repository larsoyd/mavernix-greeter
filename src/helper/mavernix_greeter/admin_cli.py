import argparse
import json
import os
import pwd
import subprocess
import sys
import tempfile
from pathlib import Path

from . import cli, sessions, sync_cli

CONFIG = Path(cli.CONFIG)
STATE = sync_cli.STATE


def format_toml(conf):
    hidden = ", ".join(json.dumps(u) for u in conf["users"]["hidden"])
    show_list = "true" if conf["users"]["show_list"] else "false"
    default_session = json.dumps(conf["sessions"]["default"])
    show_buttons = "true" if conf["power"]["show_buttons"] else "false"
    return (
        "# Written by mavernix-greeter-admin\n\n"
        "[users]\n"
        f"hidden = [{hidden}]\n"
        f"show_list = {show_list}\n\n"
        "[sessions]\n"
        f"default = {default_session}\n\n"
        "[power]\n"
        f"show_buttons = {show_buttons}\n"
    )


def write_config(path, conf):
    path = Path(path)
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".greeter.toml.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(format_toml(conf))
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def sync_enabled(user, state=STATE):
    if not user or not sync_cli.USER.fullmatch(user):
        return False
    inbox = Path(state) / "inbox" / user
    if not inbox.is_dir():
        return False
    try:
        r = subprocess.run(
            ["systemctl", "is-enabled", f"mavernix-greeter-sync@{user}.path"],
            capture_output=True, text=True, timeout=5,
        )
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return True


def status_info(config_path, state_path, user=None, data_dirs=None):
    conf = cli.load_config(str(config_path))
    found_sessions = sessions.find(
        data_dirs or cli.DATA_DIRS, cli.PATH, owner=0,
        x11_wrapper=cli.x11_wrapper(), preferred=conf["sessions"]["default"],
    )
    current_theme = {}
    try:
        current_theme = json.loads((Path(state_path) / "theme" / "current" / "theme.json").read_text())
    except (OSError, ValueError):
        pass
    return {
        "config": conf,
        "sessions": [{"id": s["id"], "name": s["name"], "type": s["type"]} for s in found_sessions],
        "sync_enabled": sync_enabled(user, state_path) if user else False,
        "installed_theme": {
            "id": current_theme.get("id", "neutral"),
            "name": current_theme.get("name", "Neutral"),
        },
    }


def parse_bool(value):
    low = str(value).strip().lower()
    if low in ("true", "1", "yes", "on"):
        return True
    if low in ("false", "0", "no", "off"):
        return False
    raise argparse.ArgumentTypeError(f"expected true or false, got {value!r}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mavernix-greeter-admin")
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--state", default=str(STATE))
    sub = ap.add_subparsers(dest="cmd", required=True)

    st = sub.add_parser("status")
    st.add_argument("--user", default=os.environ.get("USER", ""))

    s = sub.add_parser("set")
    s.add_argument("--show-list", type=parse_bool, default=None)
    s.add_argument("--show-power", type=parse_bool, default=None)
    s.add_argument("--default-session", default=None)

    sy = sub.add_parser("sync")
    sy.add_argument("action", choices=["enable", "disable", "reset"])
    sy.add_argument("user", nargs="?")

    args = ap.parse_args(argv)
    if args.cmd == "status":
        json.dump(status_info(args.config, args.state, args.user), sys.stdout)
        print()
        return 0

    if os.geteuid() != 0:
        print("[greeter-admin] refused reason=not_root", file=sys.stderr)
        return 2

    if args.cmd == "sync":
        cli_args = [args.action] + ([args.user] if args.user else [])
        return sync_cli.main(cli_args)

    conf = cli.load_config(args.config)
    if args.show_list is not None:
        conf["users"]["show_list"] = args.show_list
    if args.show_power is not None:
        conf["power"]["show_buttons"] = args.show_power
    if args.default_session is not None:
        if not cli.valid(args.default_session):
            print("[greeter-admin] refused reason=bad_session", file=sys.stderr)
            return 2
        conf["sessions"]["default"] = args.default_session
    write_config(args.config, conf)
    print("[greeter-admin] result=updated", file=sys.stderr)
    return 0
