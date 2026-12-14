"""Build private QNX policy images, verify H2/H3 or stream a simulation."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess as sp
import sys

from guest import DEST, GuestError, configuration, snapshot, ssh_options, wait_for_guest

ROOT = Path("build/h2").resolve()
LEARN = ROOT / "learn"
SECURE = ROOT / "enforcing"
POLICY = ROOT / "enforcing.txt"
PORT = int(os.getenv("SC_NATIVE_PORT", "2223"))
REMOTE = "/tmp/safecell"
PID = ROOT / "dashboard.pid"


def review():
    # The stock dumper can try to open its console during boot. Never add a
    # permission for that. Any other error, including a SafeCell error, fails.
    for line in (ROOT / "errors.txt").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        if not re.fullmatch(r".+ dumper \(pid:\d+ uid:\d+ type:dumper_t\) failed to access /dev/slog2/std(out|err)", line):
            raise GuestError("Review build/h2/errors.txt before enforcing")
    policy = (ROOT / "policy.txt").read_text()
    fragment = Path("src/qnx/security/safecell.pol").read_text()
    blocks = re.findall(r"(?ms)^# === Rules for type sc_.*?(?=^# === Rules for type |\Z)", policy)
    custom = re.search(r"(?ms)^class safecell \{.*?^\};", policy)
    if not custom or (custom.group() + "\n\n" + "".join(blocks)).strip() != fragment.strip():
        raise GuestError("Generated application rules differ from the reviewed policy")
    print("PASS  SafeCell policy matches the reviewed role rules")
    # The open image does not record the trace ability needed in enforcing mode.
    POLICY.write_text(policy + "\n" + Path("src/qnx/security/tracing.pol").read_text())


def key_path():
    cfg = Path("local/guest.json")
    config = json.loads(cfg.read_text()) if cfg.is_file() else {}
    value = os.getenv("SC_VM_KEY") or config.get("SC_VM_KEY")
    if not value:
        raise GuestError("Set SC_VM_KEY to your private QNX guest SSH key")
    return Path(value).expanduser().resolve(strict=True)


def image(folder, key, policy=POLICY):
    # Never rebuild in an existing directory. mkqnximage owns its entire working tree.
    if folder.exists():
        if not (folder / "output/ifs.bin").is_file():
            raise GuestError(f"Incomplete private image at {folder}. Move it aside first.")
        return
    folder.mkdir(mode=0o700)
    mode = ["--secpol=open"] if folder == LEARN else ["--secpol=secure", f"--policy={policy}"]
    sp.run(["mkqnximage", "--type=qemu", "--arch=x86_64", f"--ssh-ident={key}.pub",
            *mode, "--build"], cwd=folder, check=True, timeout=240)


def deploy(ssh, scp):
    sp.run([*ssh, f"mkdir {REMOTE}"], timeout=15, check=True)
    files = [*sorted((ROOT / "bin").glob("sc-*")), Path("tools/qnx/session.sh")]
    sp.run([*scp, *files, f"{DEST}:{REMOTE}/"], timeout=30, check=True)
    sp.run([*ssh, f"cd {REMOTE} && chmod 700 sc-*"], timeout=10, check=True)


def run(mode):
    if mode == "stop":
        pid = int(PID.read_text())
        proc = Path("/proc") / str(pid)
        # Accept an unbuffered interpreter (-u). The script and mode must still match exactly.
        args = [a for a in (proc / "cmdline").read_bytes().split(b"\0")[1:] if a != b"-u"]
        if ((proc / "cwd").resolve() != Path.cwd() or
                args[:2] not in ([b"tools/qnx/native.py", b"serve"],
                                 [b"tools/qnx/controller.py", b"--serve"])):
            raise GuestError("Cannot verify the SafeCell session. No process stopped")
        os.kill(pid, signal.SIGTERM)
        return
    key = key_path()
    folder = LEARN if mode == "prepare" else SECURE
    if mode == "prepare":
        if SECURE.exists():
            raise GuestError("Secure image exists. Use make test-h2 or move that image aside first")
        image(LEARN, key)
    pub = folder / "local/misc_files/ssh_host_ed25519_key.pub"
    if not pub.is_file():
        raise GuestError("Run make prepare-h2 to create the private policy images")
    hosts = folder / "known_hosts"
    hosts.write_text(f"[127.0.0.1]:{PORT} " + " ".join(pub.read_text().split()[:2]) + "\n")
    os.environ.update(SC_VM_IMAGE_DIR=str(folder / "output"), SC_VM_KNOWN_HOSTS=str(hosts),
                      SC_VM_PORT=str(PORT), SC_VM_KEY=str(key))
    disk, hosts, key, port = configuration()
    opts = ssh_options(hosts, key)
    ssh = ["ssh", "-T", *opts, "-p", str(port), DEST]
    scp = ["scp", "-O", *opts, "-P", str(port)]
    with snapshot(disk, port, native=True) as vm:
        print("Verified guest ", wait_for_guest(vm, ssh), flush=True)
        deploy(ssh, scp)
        cmd = [*ssh, f"cd {REMOTE} && sh session.sh {mode}"]
        observer = [*ssh, f"cd {REMOTE} && on -T sc_netcam_t -p 12 ./sc-fusion"]
        if mode == "fusion":
            sys.path.insert(0, str(Path.cwd()))
            from tests.vision.run import verify
            verify(observer)
            return
        if mode == "serve":
            sys.path.insert(0, str(Path.cwd()))
            from host.api.server import serve
            PID.write_text(str(os.getpid()))
            try:
                serve(cmd, observer)
            finally:
                PID.unlink(missing_ok=True)
            return
        result = sp.run(cmd, timeout=120)
        if mode == "prepare":
            for name in ("policy", "errors"):
                out = sp.check_output([*ssh, "cat /dev/secpolgenerate/" + name], timeout=15)
                (ROOT / (name + ".txt")).write_bytes(out)
        result.check_returncode()
        sp.run([*scp, f"{DEST}:/dev/shmem/sc.kev", ROOT / "session.kev"], check=True, timeout=45)
        sp.run([*scp, f"{DEST}:{REMOTE}/events.jsonl", ROOT / "events.jsonl"], check=True, timeout=30)
    if mode == "prepare":
        review()
        image(SECURE, key)
    from verify_native import verify
    verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "test", "fusion", "serve", "stop"])
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(parser.parse_args().mode)
    except KeyboardInterrupt:
        print("Simulation stopped")
    except (GuestError, OSError, ValueError, sp.SubprocessError) as error:
        sys.exit(f"FAIL  {error}")
