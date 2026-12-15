# ESP32 LED bench

Start with the [hardware contract, schematic and acceptance record](hardware-handoff.md).

This guide moves the [controller exercise](controller.md) from the simulator to an ESP32 DevKit V1 on a desk. The standard LED exercise uses one indicator LED. The JQ24-35H440A motor, any relay, mains power and cutting tools stay disconnected. Motor and relay stages need the team's separate review of supply, relay rating, independent cutoff and power-loss state. SafeCell is an educational prototype. It must never be used to protect people or operate machinery.

The whole procedure can be rehearsed without a board. `make test-serial` runs the serial relay, preflight and wire codec against the C board core behind a pseudo-terminal. With the dashboard stopped, `make rehearse-esp32` boots the enforcing guest in manual mode and plays R1–R7 below through QNX against the same pseudo-terminal board, checking that nothing relights before reset and start. Run it once before connecting hardware.

## Optional alarm fixture

GPIO26 remains a stop input. A standalone sketch that drives D26 is incompatible with this protocol. Do not connect the older D26 relay circuit or send protocol bytes to that sketch. ASCII digits in unrelated packets may be interpreted as commands. The separate CONFIG_SC_ALARM_BENCH flag is off by default and depends on the LED bench. It reserves GPIO33 as an active-high **logic indication** for an independently reviewed low-voltage buffer. Never drive a load directly from a GPIO. No motor or relay control is implemented.

The shared controller emits a 1.5 s indication on a normal transition out of ACTIVE, including lease expiry, revoke and local stop. Boot stays silent. Re-entering ACTIVE clears it. Loss of power or a watchdog reset can silence it. This signal cannot certify a physical stop. The latest optional indicator build was compiled with the example timing values. Use `make firmware-led SC_REPLY_MS=150 SC_LEASE_MS=250 SC_ALARM=1` for that compile check. Verify the final sdkconfig before any hardware session. This is not a hardware test. The real board profile remains separate from the supervised simulator.

## 1 · Wiring

| ESP32 pin | Connect | Behavior |
| --- | --- | --- |
| GPIO25 | 330 Ω resistor in series with an LED to GND | On only while the board holds a valid lease |
| GPIO26 | Normally closed push button to GND | Pressing it, or a loose wire, opens the circuit and asserts stop |
| GPIO27 | Normally open push button to GND, as a stand-in for the optical reference | Pressed reads as beam active (active low) |
| USB | Data cable to the laptop | Power and UART0 at 115200 8N1 |

Both inputs use the internal pull-up. Do not wire the real photoelectric sensor until its output type and voltage are confirmed. Only an open-collector NPN output with no pull-up above 3.3 V, or an optocoupler or level shifter, may reach a GPIO. A PNP or 12–24 V output can destroy the pin. Avoid the strapping pins GPIO0, 2, 5, 12 and 15.

## 2 · Attach the USB serial adapter to WSL

The board's USB bridge (usually CP210x or CH340) must appear inside WSL. Install [usbipd-win](https://github.com/dorssel/usbipd-win) (GPL-3.0) on Windows. In an administrator PowerShell, find the board's bus ID and share it once.

```powershell
usbipd list
usbipd bind --busid <BUSID>
usbipd attach --wsl --busid <BUSID>
```

In WSL, load the driver if needed and grant your user access until the next replug. Group changes need a WSL restart, which would stop a running dashboard.

```bash
sudo modprobe cp210x || sudo modprobe ch341
ls -l /dev/ttyUSB*
sudo setfacl -m u:"$USER":rw /dev/ttyUSB0
```

Close any Windows serial monitor first. The port is exclusive. Repeat `usbipd attach` after every replug.

## 3 · Build, flash and preflight

Use the private ESP-IDF v5.5.2 environment described in the [controller guide](controller.md). Flash the standard build first. It has no GPIO output and holds stop asserted. That checks the cable, the attachment and the protocol with nothing that can light.

```bash
. tools/esp32/idf-env.sh
make firmware
make flash-esp32 SC_BOARD=/dev/ttyUSB0 SC_PROFILE=standard
make esp32-preflight SC_BOARD=/dev/ttyUSB0
```

Expect `PASS`, state `STOPPED` with `stop_input` 1 and logical output 0. Hold BOOT if flashing stalls at "Connecting". The ROM prints a boot banner on reset. The parsers discard it.

Then build the LED profile. Start from the timing already exercised in simulation, a 150 ms response limit and a 250 ms lease. Keep these only if the preflight round trip and step 5 support them.

```bash
make firmware-led SC_REPLY_MS=150 SC_LEASE_MS=250
make flash-esp32 SC_BOARD=/dev/ttyUSB0 SC_PROFILE=led
make esp32-preflight SC_BOARD=/dev/ttyUSB0
```

With the stop button closed expect `DISABLED`, `stop_input` 0 and the LED off. Press stop and run it again for `STOPPED`. Hold the optical button for `photo_input` 1. The preflight only sends polls. A board can be armed only by a revoke frame from a QNX session and lit only by a later grant.

The reported round trip is measured by this tool over USB and WSL. It excludes QNX. If its p99 approaches the response limit, stop and review the timing with the team. A larger lease keeps the LED on longer after a loss.

## 4 · Run QNX with the board

Stop the simulator dashboard first. Only one process can own the guest port and the serial device.

```bash
make stop-dashboard
export SC_DASHBOARD_PORT=8098
SC_MANUAL=1 make dashboard-esp32 SC_BOARD=/dev/ttyUSB0
```

The Session page now shows **ESP32 · USB serial**. In manual mode nothing is armed until an operator acts from a second WSL shell. Every action is a separate command through the pinned guest key. The browser stays read-only.

```bash
python3 tools/esp32/operate.py link 1
python3 tools/esp32/operate.py reset
python3 tools/esp32/operate.py start
```

Without `SC_MANUAL=1` the guest runs the same scripted cycle as the simulator. The LED lights for about four seconds after each scripted start and goes out at each injected fault. Use this for a filmed demonstration once the matrix below has passed.

The relay never reopens a lost serial device. After a cable or board fault, stop the dashboard, reattach and start again.

The relay only reads frames already on the wire. While no link is polling, for example during a frozen adapter or after the link exits, the board card shows no state rather than the last one. Board ACK is the last grant the relay forwarded. Expiries and rejected counts come from the firmware's diagnostic frame once per second. If an operator command reports that the link already exited, run `operate.py diag` before starting a new session.

## 5 · Bench matrix R1–R7

Begin each row from a lit LED. Record the dashboard state and an independent observation of the LED, for example a phone slow-motion clip that shows the LED and a running timer. Keep clips private until the team reviews them. A new operator session must be strictly higher than the last one.

| Case | Action | Expected LED | Expected QNX and board | Recovery |
| --- | --- | --- | --- | --- |
| R1 | Leave it for 60 s | Steady on | B stays RUNNING. Board expiries stay 0 | None |
| R2a | `operate.py estop` | Off at the next poll | LOCKED/ESTOP. Board ARMED | `release`, `reset`, `start` |
| R2b | Press the stop button | Off at once, stays off | Board STOPPED. `sc-link` exits, SOURCE_LOST | Release button, `session 2`, `link 2`, `reset`, `start` |
| R3 | `operate.py pause-guest 2` | Off within the lease while QNX is frozen. Stays off after resume | Board EXPIRED, expiries +1. QNX STALE or SOURCE_LOST | New `session` and `link`, `reset`, `start`. The old link exits by itself |
| R4 | `operate.py freeze-link` | Off within the lease, stays off | B LOCKED/STALE, A may stay RUNNING | `stop-link`, new `session` and `link`, `reset`, `start` |
| R5 | `operate.py stop-supervisor` | Off within the lease | Link fails. Status UNRESPONSIVE | Stop and restart the dashboard. A cold restart is required |
| R6 | Press the board's EN button | Off, does not relight | New boot ID. `sc-link` exits, SOURCE_LOST | New `session` and `link`, `reset`, `start` |
| R7 | Unplug the USB cable | Off, no power | Relay reports the device lost. QNX STALE | Replug, `usbipd attach`, restart the dashboard |

Repeat R3 and R4 several times. Any relight without `reset` and `start`, or any unexpected expiry during R1, stops the session for review. Do not change thresholds to make a run pass.

## Evidence and privacy

Publish only reviewed functional results, such as which rows passed, and the firmware profile. Keep raw logs, the preflight JSON, timing samples, videos and photos private until reviewed. Remove personal information from any frame. Do not publish benchmarks of QNX software.
