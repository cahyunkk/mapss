"""Optional headless Paper server smoke test on a disposable world copy."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

if __package__ in {None, ""}:  # Allow direct script execution.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.validator import validate_world


def run_server_test(
    world: str | Path,
    jar: str | Path,
    java: str = "java",
    timeout: int = 120,
    accept_eula: bool = False,
    runtime_dir: str | Path | None = None,
) -> dict[str, object]:
    """Start Paper on a copy, wait for Done/error, and always stop the process."""
    world_path = Path(world).resolve()
    jar_path = Path(jar).resolve()
    java_path = shutil.which(java)
    if not accept_eula:
        return {"status": "skipped", "passed": False, "reason": "EULA not accepted; rerun with --accept-eula for a disposable test copy"}
    if not java_path:
        return {"status": "skipped", "passed": False, "reason": f"Java executable not found: {java}"}
    if not jar_path.is_file():
        return {"status": "skipped", "passed": False, "reason": f"server JAR not found: {jar_path}"}
    if not world_path.is_dir():
        return {"status": "failed", "passed": False, "reason": f"world folder not found: {world_path}"}
    if runtime_dir is not None and not Path(runtime_dir).is_dir():
        return {"status": "failed", "passed": False, "reason": f"runtime directory not found: {runtime_dir}"}
    with tempfile.TemporaryDirectory(prefix="aeria-server-test-") as temporary:
        run_dir = Path(temporary)
        copied_world = run_dir / "world"
        shutil.copytree(world_path, copied_world)
        if runtime_dir is not None:
            # Paperclip needs its original download cache and extracted
            # libraries before it can apply patches without network access.
            # Copy only runtime inputs; the world and all server mutations stay
            # in the disposable directory.
            runtime_path = Path(runtime_dir).resolve()
            for name in ("cache", "libraries", "plugins"):
                source = runtime_path / name
                if source.is_dir():
                    shutil.copytree(source, run_dir / name)
        # These files belong only to the disposable server directory, never to
        # the user's world or a persistent server installation.
        (run_dir / "eula.txt").write_text("eula=true\n", encoding="utf-8")
        (run_dir / "server.properties").write_text(
            "level-name=world\n"
            "online-mode=false\n"
            "region-file-compression=deflate\n"
            "spawn-protection=0\n"
            "max-tick-time=-1\n"
            "sync-chunk-writes=false\n",
            encoding="utf-8",
        )
        log_path = run_dir / "server.log"
        command = [java_path, "-Xmx2G", "-jar", str(jar_path), "nogui"]
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(command, cwd=run_dir, stdout=log, stderr=subprocess.STDOUT)
            deadline = time.time() + timeout
            status = "timeout"
            try:
                while time.time() < deadline:
                    if process.poll() is not None:
                        status = "exited"
                        break
                    text = log_path.read_text(encoding="utf-8", errors="replace")
                    if "Done (" in text:
                        status = "started"
                        break
                    if "Failed to start" in text or "Exception in thread" in text:
                        status = "error"
                        break
                    time.sleep(1)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        validation = validate_world(copied_world)
        passed = status == "started" and validation["passed"]
        return {
            "status": status,
            "passed": passed,
            "world_validation": validation,
            "log_tail": log_text[-6000:],
            "note": "A started server is only a smoke test; in-game lighting/mob behavior still needs manual review.",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", help="world folder; a disposable copy will be made")
    parser.add_argument("--jar", help="Paper 1.21 server JAR")
    parser.add_argument("--java", default="java")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--accept-eula", action="store_true", help="accept the EULA only in the disposable test directory")
    parser.add_argument("--runtime-dir", help="prepared Paperclip directory containing cache/libraries/plugins to copy")
    args = parser.parse_args()
    if not args.world or not args.jar:
        report = {"status": "skipped", "passed": False, "reason": "supply --world and --jar; no server was started"}
    else:
        report = run_server_test(args.world, args.jar, args.java, args.timeout, args.accept_eula, args.runtime_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    # Skipped is intentionally a successful command outcome for offline builds;
    # the JSON status and reason make the missing verification explicit.
    if report.get("status") == "failed" or (report.get("status") in {"started", "error", "exited", "timeout"} and not report.get("passed")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
