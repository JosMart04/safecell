"""Exercise a simulated ESP32 through the second QEMU UART in an enforcing image.

With --board, the dashboard relays the same UART to a USB serial device instead of the
simulator. The fault suite never runs against a physical board."""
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


def prepare(supervised=False):
    ROOT.mkdir(exist_ok=True)
    policy = POLICY.read_text() + "\n" + Path("src/qnx/security/link.pol").read_text()
    folder, rules = FOLDER, RULES
    if supervised:
        folder, rules = ROOT / "supervised", ROOT / "supervised.txt"
        policy = policy.replace("class safecell {", "class safecell {\n    observation", 1)
        policy += "\n" + Path("src/qnx/security/vision.pol").read_text()
    if folder.exists() and rules.read_text() != policy:
        raise RuntimeError("Policy changed. Move the private H4 image aside before rebuilding")
    rules.write_text(policy)
    image(folder, key_path(), rules)
    return folder


def run(dashboard, device=None, manual=False, supervised=False):
    if supervised and (device or manual or not dashboard):
        raise ValueError("Supervised demonstration requires the simulator dashboard")
    sys.path.insert(0, str(Path.cwd()))
    if device:
        from host.board.serial_link import describe
        problem = describe(device)
        if problem:
            raise SystemExit(problem)
    folder = prepare(supervised)
    pub = folder / "local/misc_files/ssh_host_ed25519_key.pub"
    hosts = folder / "known_hosts"
    hosts.write_text(f"[127.0.0.1]:{PORT} " + " ".join(pub.read_text().split()[:2]) + "\n")
    os.environ.update(SC_VM_IMAGE_DIR=str(folder / "output"), SC_VM_KNOWN_HOSTS=str(hosts),
                      SC_VM_PORT=str(PORT), SC_VM_KEY=str(key_path()))
    disk, hosts, key, port = configuration()
    opts = ssh_options(hosts, key)
    ssh = ["ssh", "-T", *opts, "-p", str(port), DEST]
    scp = ["scp", "-O", *opts, "-P", str(port)]
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        uart = Path(temp) / "uart"
        with snapshot(disk, port, native=True, uart=uart) as vm:
            print("Verified guest", wait_for_guest(vm, ssh), flush=True)
            deploy(ssh, scp)
            if dashboard:
                from firmware.simulator.bridge import bridge
                from host.board.serial_link import serial_bridge
                from host.api.server import serve
                link = serial_bridge(uart, device) if device else bridge(uart)
                if device:
                    print("Relaying the guest UART to", device, "· no fault injection", flush=True)
                with link as board:
                    PID.write_text(str(os.getpid()))
                    try:
                        scenario = "supervised" if supervised else "bench" if manual else "board"
                        guard = None
                        if supervised:
                            from host.api.supervised import Supervised
                            from host.api.lab import FaultLab
                            guard = Supervised(
                                [*ssh, f"cd {REMOTE} && on -T sc_guard_t -p 12 ./sc-fusion --guard"],
                                [*ssh, f"cd {REMOTE} && on -T sc_operator_t ./sc-ctl"], lab=FaultLab(),
                                relink=[*ssh, f"cd {REMOTE} && sh session.sh relink"])
                        serve([*ssh, f"cd {REMOTE} && sh session.sh {scenario}"],
                              [*ssh, f"cd {REMOTE} && on -T sc_netcam_t -p 12 ./sc-fusion"],
                              board=board, guard=guard)
                    finally:
                        PID.unlink(missing_ok=True)
            else:
                from tests.controller.faults import verify
                verify(ssh, vm, uart)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--supervised", action="store_true", help="Camera-driven simulator only")
    parser.add_argument("--board", help="USB serial device for the dashboard, e.g. /dev/ttyUSB0")
    parser.add_argument("--manual", action="store_true",
                        help="Arm nothing automatically. Use tools/esp32/operate.py for each action")
    args = parser.parse_args()
    if args.supervised and (args.board or args.manual or not (args.serve or args.prepare)):
        parser.error("--supervised is simulator-only. Use --serve or --prepare without --board or --manual")
    if (args.board or args.manual) and not args.serve:
        parser.error("--board and --manual need --serve. Fault tests use the simulator")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if args.prepare:
        prepare(args.supervised)
    else:
        try:
            run(args.serve, args.board, args.manual, args.supervised)
        except KeyboardInterrupt:
            print("Controller simulation stopped")
