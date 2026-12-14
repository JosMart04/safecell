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


def prepare():
    ROOT.mkdir(exist_ok=True)
    policy = POLICY.read_text() + "\n" + Path("src/qnx/security/link.pol").read_text()
    if FOLDER.exists() and RULES.read_text() != policy:
        raise RuntimeError("Policy changed. Move the private H4 image aside before rebuilding")
    RULES.write_text(policy)
    image(FOLDER, key_path(), RULES)


def run(dashboard, device=None, manual=False):
    sys.path.insert(0, str(Path.cwd()))
    if device:
        from host.board.serial_link import describe
        problem = describe(device)
        if problem:
            raise SystemExit(problem)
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
                        scenario = "bench" if manual else "board"
                        serve([*ssh, f"cd {REMOTE} && sh session.sh {scenario}"],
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
    parser.add_argument("--board", help="USB serial device for the dashboard, e.g. /dev/ttyUSB0")
    parser.add_argument("--manual", action="store_true",
                        help="Arm nothing automatically. Use tools/esp32/operate.py for each action")
    args = parser.parse_args()
    if (args.board or args.manual) and not args.serve:
        parser.error("--board and --manual need --serve. Fault tests use the simulator")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if args.prepare:
        prepare()
    else:
        try:
            run(args.serve, args.board, args.manual)
        except KeyboardInterrupt:
            print("Controller simulation stopped")
