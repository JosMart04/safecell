#!/usr/bin/env python3
"""Run one replay on a private QNX snapshot. No persistent VM or device access."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time

BIN = Path("build/qnx/sc-replay")
INPUT = Path("build/inputs.csv")
OUTPUT = Path("build/qnx.csv")
DEST = "root@127.0.0.1"


class GuestError(Exception):
    pass


def configuration():
    path = Path("local/guest.json")
    cfg = json.loads(path.read_text()) if path.is_file() else {}
    if not isinstance(cfg, dict):
        raise GuestError("local/guest.json must contain a JSON object")

    def setting(name, default=""):
        return os.environ.get(name) or cfg.get(name, default)

    def required_path(name):
        value = setting(name)
        if not value:
            raise GuestError(f"Set {name} as described in README.md")
        return Path(value).expanduser().resolve(strict=True)

    image = required_path("SC_VM_IMAGE_DIR")
    hosts = required_path("SC_VM_KNOWN_HOSTS")
    key = required_path("SC_VM_KEY")
    port = int(setting("SC_VM_PORT", "2222"))
    if not 1024 <= port <= 65535:
        raise GuestError("Choose an unprivileged TCP port between 1024 and 65535")
    for file in (image / "ifs.bin", image / "disk-qemu.vmdk", image / "disk-qemu", hosts, key):
        if not file.is_file() or not os.access(file, os.R_OK):
            raise GuestError(f"Missing or unreadable file {file.name}")
    if "," in str(image):
        raise GuestError("Use an image directory without commas")
    if key.stat().st_mode & 0o077:
        raise GuestError("SSH private key must be readable only by its owner")
    pinned = subprocess.run(["ssh-keygen", "-F", f"[127.0.0.1]:{port}", "-f", hosts],
                            stdout=subprocess.DEVNULL)
    if pinned.returncode:
        raise GuestError("Pin the guest host key for the configured loopback port first")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            raise GuestError(f"Cannot reserve loopback port {port}. Existing services left alone") from exc
    return image, hosts, key, port


@contextmanager
def snapshot(image, port, *, native=False, uart=None, logs=None):
    # Keep the foreground process handle. Never search for or stop unrelated VMs.
    args = [
        "qemu-system-x86_64", "-name", "safecell-replay",
        "-accel", "tcg", "-cpu", "max,-avx2", "-smp", "2", "-m", "1G",
        "-kernel", str(image / "ifs.bin"),
        "-drive", f"file={image / 'disk-qemu.vmdk'},format=vmdk,if=ide,index=0,snapshot=on",
        "-netdev", f"user,id=n0,restrict=on,hostfwd=tcp:127.0.0.1:{port}-:22",
        "-device", "virtio-net-pci,netdev=n0,mac=52:54:00:57:77:9c",
        "-object", "rng-random,filename=/dev/urandom,id=rng0", "-device", "virtio-rng-pci,rng=rng0",
        "-display", "none", "-monitor", "none", "-serial", "file:build/console.log",
    ]
    if native:
        args[2] = "safecell-native"
        args[-1] = "file:build/h2/console.log"
        if uart:
            args.extend(["-chardev", f"socket,id=board,path={uart},server=on,wait=off",
                         "-serial", "chardev:board"])
        else:
            args.extend(["-serial", "null"])  # Isolated virtual UART for policy test N6.
    if logs:
        args[args.index("-serial")+1] = f"file:{logs}/console.log"
    print(f"Booting a disposable QNX snapshot on loopback port {port}", flush=True)
    log_dir = logs or Path("build/h2" if native else "build")
    with open(log_dir / "qemu.log", "wb") as log:
        vm = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        try:
            yield vm
        finally:
            if vm.poll() is None:
                vm.terminate()
                try:
                    vm.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    vm.kill()
                    vm.wait()
            print("Snapshot VM stopped")


def wait_for_guest(vm, ssh):
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline:
        if vm.poll() is not None:
            raise GuestError("QEMU exited during boot. See build/qemu.log")
        try:
            probe = subprocess.run([*ssh, "uname -a"], capture_output=True, timeout=8)
        except subprocess.TimeoutExpired:
            continue
        if probe.returncode == 0:
            fields = probe.stdout.decode("ascii").split()
            if (len(fields) < 3 or fields[0] != "QNX" or not fields[2].startswith("8.0.")
                    or "x86_64" not in fields):
                raise GuestError("Expected a QNX 8.0 x86_64 guest")
            return f"QNX {fields[2]} x86_64"
        if any(msg in probe.stderr.lower() for msg in
               (b"host key verification failed", b"identification has changed", b"permission denied")):
            raise GuestError("SSH identity verification failed. Check the key pair and trusted host record")
        time.sleep(1)
    raise GuestError("Guest SSH unavailable after 150 seconds. Inspect build/console.log and build/qemu.log")


def ssh_options(hosts, key):
    return [
        "-F", "/dev/null", "-i", str(key),
        "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
        "-o", "StrictHostKeyChecking=yes", "-o", "UpdateHostKeys=no",
        "-o", f'UserKnownHostsFile="{hosts}"', "-o", "GlobalKnownHostsFile=/dev/null",
        "-o", "LogLevel=ERROR",
    ]


def run_guest(image, hosts, key, port):
    common = ssh_options(hosts, key)
    ssh = ["ssh", "-T", *common, "-p", str(port), DEST]
    remote = "/tmp/sc-" + secrets.token_hex(8)
    with snapshot(image, port) as vm:
        target = wait_for_guest(vm, ssh)
        print(f"Verified guest  {target}", flush=True)
        subprocess.run([*ssh, f"mkdir {remote}"], check=True, timeout=15)
        subprocess.run(["scp", "-O", *common, "-P", str(port), BIN, INPUT, f"{DEST}:{remote}/"],
                       check=True, timeout=30)
        result = subprocess.run([*ssh, f"cd {remote} && chmod 700 sc-replay && ./sc-replay inputs.csv"],
                                capture_output=True, timeout=30)
        if result.returncode or result.stderr.strip() != b"rows=72 malformed=0":
            sys.stderr.buffer.write(result.stderr)
            raise GuestError(f"Unexpected replay response (SSH exit {result.returncode})")
        print("Guest replay  rows=72 malformed=0  exit=0")
    OUTPUT.write_bytes(result.stdout)
    Path("build/target.txt").write_text(target + "\n", encoding="ascii")


def stop(signum, frame):
    raise GuestError("Replay interrupted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate private configuration without booting")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, stop)
    try:
        config = configuration()
        if args.check:
            print("PASS  Guest files, pinned host record and available loopback port")
        else:
            run_guest(*config)
    except (GuestError, OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL  {error}")
