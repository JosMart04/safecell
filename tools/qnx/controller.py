"""Exercise a simulated ESP32 through the second QEMU UART in an enforcing image."""
import argparse
import os
import signal
from pathlib import Path
import tempfile
import sys

from guest import DEST, configuration, snapshot, ssh_options, wait_for_guest
from native import deploy, key_path, image, POLICY, PORT, PID, REMOTE

ROOT = Path("build/h4").resolve()
FOLDER = ROOT / "enforcing"
RULES = ROOT / "controller.txt"


def prepare():
    ROOT.mkdir(exist_ok=True)
    policy = POLICY.read_text() + "\n" + Path("src/qnx/security/link.pol").read_text()
    if FOLDER.exists() and RULES.read_text() != policy:
        raise RuntimeError("Policy changed. Move the private H4 image aside before rebuilding")
    RULES.write_text(policy)
    image(FOLDER, key_path(), RULES)


def run(dashboard):
    prepare()
    pub = FOLDER / "local/misc_files/ssh_host_ed25519_key.pub"
    hosts = FOLDER / "known_hosts"
    hosts.write_text(f"[127.0.0.1]:{PORT} " + " ".join(pub.read_text().split()[:2]) + "\n")
    os.environ.update(SC_VM_IMAGE_DIR=str(FOLDER / "output"), SC_VM_KNOWN_HOSTS=str(hosts),
                      SC_VM_PORT=str(PORT), SC_VM_KEY=str(key_path()))
    disk, hosts, key, port = configuration()
    opts = ssh_options(hosts, key)
    ssh = ["ssh", "-T", *opts, "-p", str(port), DEST]
    scp = ["scp", "-O", *opts, "-P", str(port)]
    sys.path.insert(0, str(Path.cwd()))
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        uart = Path(temp) / "uart"
        with snapshot(disk, port, native=True, uart=uart) as vm:
            print("Verified guest", wait_for_guest(vm, ssh), flush=True)
            deploy(ssh, scp)
            if dashboard:
                from firmware.simulator.bridge import bridge
                from host.api.server import serve
                with bridge(uart) as board:
                    PID.write_text(str(os.getpid()))
                    try:
                        serve([*ssh, f"cd {REMOTE} && sh session.sh board"],
                              [*ssh, f"cd {REMOTE} && on -T sc_netcam_t -p 12 ./sc-fusion"],
                              board=board)
                    finally:
                        PID.unlink(missing_ok=True)
            else:
                from tests.controller.faults import verify
                verify(ssh, vm, uart)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if args.prepare:
        prepare()
    else:
        try:
            run(args.serve)
        except KeyboardInterrupt:
            print("Controller simulation stopped")
