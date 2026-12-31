"""Elevated launcher entry point for AegisRecover backend service.

Invoked via Windows UAC ``ShellExecuteW(..., "runas", ...)`` so the elevated
process always starts with the right working directory, ``sys.path``, and
startup diagnostic logging (``System32`` CWD cannot break ``src`` imports).
"""

from __future__ import annotations

import datetime
import os
import sys
import traceback
from pathlib import Path


def _log(log_path: Path, message: str) -> None:
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"[{ts}] {message}\n")
    except Exception:
        pass


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    log_path = repo_root / ".tmp" / "elevated_server.log"
    _log(
        log_path,
        f"run_elevated_service starting (pid={os.getpid()}, exe={sys.executable}, "
        f"cwd_before={os.getcwd()}, repo_root={repo_root})",
    )
    try:
        os.chdir(repo_root)
        repo_str = str(repo_root)
        if repo_str not in sys.path:
            sys.path.insert(0, repo_str)

        _log(log_path, "Importing scan_trace...")
        from src.service.scan_trace import is_process_elevated

        _log(log_path, f"scan_trace ok (elevated={is_process_elevated()}); importing server...")
        from src.service.server import run_server

        _log(log_path, "Imported server module; signaling takeover")
        takeover_flag = repo_root / ".tmp" / "elevated_takeover.flag"
        try:
            takeover_flag.write_text(str(os.getpid()), encoding="utf-8")
        except Exception:
            pass
        if "--wait-for-restart" not in sys.argv:
            sys.argv.append("--wait-for-restart")
        run_server()
    except BaseException:
        _log(log_path, "FATAL:\n" + traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
