# SafeCell hardware handoff · Interface 1

**Audience** — The hardware lead and their coding assistant. Build an inert, inspectable indicator bench that implements the existing ESP32 contract. Report any deviation with its evidence before assembly. All physical acceptance rows start at NOT RUN.

![Inert USB indicator bench](bench-interface.svg)

## What the demonstration proves

The green indicator represents a time-limited local permission. Cutting the communication path should extinguish it even if the host stops executing. A red indicator may briefly announce the loss of an active permission. A wire break on the stop input should prevent reactivation. These are three distinct behaviors.

The camera and phone demonstration uses `make dashboard-supervised` with the simulator. The real USB indicator demonstration uses `SC_MANUAL=1 make dashboard-esp32`. The latter does not accept camera control or place calls. The launchers deliberately reject a combined supervised and physical run. Film and label these as separate demonstrations. Do not imply that a crossing has physically stopped anything. The photo bit in a real current sample is available for diagnostics. It does not establish a calibrated wood position in the supervised dashboard.

## Decisions the hardware team must preserve

| ID | Interface | Why and verification |
|---|---|---|
| H01 | Classic ESP32 DevKit V1 or an electrically verified equivalent with UART0 and GPIO25/26/27/33 exposed | Record the module and board revision. A C3, S2 or S3 requires a separate pin and target review. Match printed GPIO labels, never header position or image hole numbers. |
| H02 | Single USB data and power connection for this bench. Use regulated 3.3 V logic only. | Remove external supplies before assembly. Verify split breadboard rails, continuity and absence of shorts with power removed. Keep 5 V, 9 V, sensor rails and contact-side power off every GPIO. |
| H03 | Green D1 from GPIO25 through a dedicated 330 Ω resistor, anode toward GPIO, cathode to board GND | High means firmware state ACTIVE. A low, disconnected or unpowered signal must leave D1 dark. For external logic add a reviewed default-off pull-down and verify reset behavior electrically. |
| H04 | Normally closed dry stop contact between GPIO26 and board GND. Internal pull-up enabled | Released reads 0. Pressed or disconnected reads 1 and latches STOPPED. Releasing alone must not reactivate. A short to ground can mask a stop. This is a diagnostic exercise and provides no safety rating. |
| H05 | Normally open dry reference contact between GPIO27 and GND, internal pull-up | Idle reads high and reports photo=0. Closing reports photo=1. It must never grant permission. A push button is the default optical substitute. |
| H06 | Optional GPIO33 active-high red D2, separate 330 Ω resistor to LED and board GND | Enable only in the indicator profile. A normal exit from ACTIVE gives a 1.5 s indication while powered and scheduled. A new ACTIVE clears it early. Boot, reset and power loss may be silent. |
| H07 | No radio control, keyboard commands, auto-start, automatic rearm or stored grant | Recovery requires a fresh revoke handshake and deliberate operator actions. After a local trip use a higher session. After a supervisor restart use a coordinated cold restart. |
| H08 | The hardware boundary ends at indicators and reviewed logic-level interfaces | Keep the motor, cutting attachments, relay contacts, mains and external power circuits outside the breadboard test. The system supplies neither a brake command nor independent motion feedback. |

**Legacy conflict.** The standalone ReleCT817 sketch drives D26 as an output. The SafeCell firmware owns D26 as the stop input. Physically remove the old D26 circuit and identify the running firmware before connecting any protocol client. Numeric bytes in a serial frame can be interpreted as sketch commands. Never run both.

## Substitution rules

1. Inventory each part first. Provide a front and back photo, manufacturer, exact suffix, datasheet and board schematic where available. Record supply range, output topology, idle polarity, startup state, input current, switching current, ground requirements, connector labels and whether the load is inductive. Mark unknown values UNKNOWN. An LED or indicator on a module proves neither contact motion nor isolation.
2. Start with a data cable, two low-current visible LEDs, two separate resistors, one NC switch, one NO switch, jumpers and a multimeter. A logic analyzer is useful for observing the pins. Select an LED that is visible at low current. For example, a 2.0 V forward drop with a 3.3 V source and 330 Ω gives about 3.9 mA. Recalculate for the actual part and check the board limits. Use a smaller indicator current if necessary.
3. Substitute a sensor only after bench measurements of the electrical output with the ESP disconnected. For a dry contact preserve H05. For open-collector outputs verify the idle voltage, pull-up rail, leakage, common reference and active polarity. A push-pull, PNP, high-voltage or unknown output requires a suitably rated interface that presents an independent 3.3 V-compatible signal. Measure the inactive, active, startup and loss-of-power states before connection. Log chatter and repeatability. Do not infer light-on or dark-on behavior from wire colors.
4. A buzzer, CT817C board or relay module is optional external indication under separate engineering review. Never substitute a coil or buzzer directly for an LED. Obtain the input schematic, logic threshold, worst-case drive current, startup behavior, coil suppression, power domains, return paths and any jumpers. Verify that no voltage feeds back when the ESP is unpowered. An optocoupler label alone does not prove galvanic isolation. Review USB, instrument and ground paths before claiming isolation. If the interface is unknown, keep D2.
5. A motion stage is a separate project gate. Supply exact motor ratings including stall current, mechanical inertia, expected run-down, energy limit, enclosure, driver protection, independent energy removal and measured stop feedback to a qualified reviewer. Opening a contact alone cannot establish abrupt stopping. An alarm pulse is particularly unsuitable as a run signal since it ends after 1.5 s. Do not connect a motor to this bench. Keep hand demonstrations on an empty, inert desk.
6. If availability forces a change, preserve the signal meanings at the firmware boundary. Record a deviation ID, original requirement, proposed part, supporting data, worst-case calculation, failure modes and affected tests. Obtain review and repeat the affected acceptance rows. Pin changes require firmware, diagram and test updates together. Only the three distinct GPIO25–27 assignments are configurable in the current menu. The alarm pin is fixed.

## Authority and time

The host transports UART0 at 115200 8N1, no software flow control. QNX `sc-link` issues Q, receives S, checks the challenge and requests a decision. Only supervisor B grants permission. R correlates a revoke to the current board and sample. P renews a lease for a newer accepted sample. Firmware checks boot, epoch, session, sequence and sample age in its own clock domain. CRC-8 detects accidental corruption. See [the wire format](controller.md) and [shared board logic](../firmware/common/board.c).

State codes are DISABLED 0, ARMED 1, ACTIVE 2, EXPIRED 3, STOPPED 4 and EXHAUSTED 5. ARMED leaves D1 off. A local expiration changes epoch. Host heartbeats cannot renew a grant. The board checks for a stalled loop when it resumes. Its task watchdog is configured for two seconds, distinct from its lease. A frozen MCU may hold a pin high before reset. A hardware interlock would need independent design and verification.

Simulation examples are a 20 ms poll, eight samples, reply age strictly below 150 ms, 250 ms lease measured from sampling and 300 ms guest freshness. These are different clocks and distinct failure paths. The LED profile requires explicit values with `0 < reply < lease <= 1000`. Zero disables grants. Validate the real transport on the bench and never tune values just to conceal a failure. Record permit, last forwarded grant, reported output, observed LED, contact feedback and motion as separate quantities. Unknowns remain UNKNOWN.

## Commissioning and acceptance

Use the [bench procedure](esp32-bench.md) and fill a private copy of [the acceptance matrix](bench-acceptance.csv). Start without external circuits. Build the standard profile first. It forces stop and configures no outputs. Its poll-only preflight should report STOPPED. Move to the indicator profile only after inspecting the wiring. These are compile-only examples in the full repository, using the simulator timing values for review.

```bash
. tools/esp32/idf-env.sh
make firmware
make firmware-led SC_REPLY_MS=150 SC_LEASE_MS=250
# Optional red indicator variant, same output folder as the preceding build
make firmware-led SC_REPLY_MS=150 SC_LEASE_MS=250 SC_ALARM=1
grep '^CONFIG_SC_' build/esp32-led/sdkconfig
```

The last LED build replaces the previous LED configuration. Check the pin list and alarm flag before any deliberate flash. Keep automatic scripted operation disabled during the real bench session. Record the firmware revision, profile, actual pins, boot ID, session, supply readings, test action, expected and observed result, evidence path and recovery. For expiration tests record the last sample and the physical indicator separately. Do not publish private traces. Stop testing on spontaneous light, unexplained restart, heating, supply instability, wiring discrepancy, invalid timing or any automatic relight.

Deliver the as-built diagram, bill of materials with datasheets, input truth table, measured idle and active voltages, startup observations, firmware configuration, R1–R7 evidence and unresolved issues. Use PASS, FAIL, BLOCKED or NOT RUN. No physical result can be inferred from compilation.

## Engineering references

Use the [Espressif ESP32 series datasheet, electrical characteristics](https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf), [ESP-IDF 5.5 GPIO reference](https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32/api-reference/peripherals/gpio.html) and [watchdog reference](https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32/api-reference/system/wdts.html). The [DevKitC reference](https://docs.espressif.com/projects/esp-idf/en/v4.2/esp32/hw-reference/esp32/get-started-devkitc.html) illustrates board-level power selection. Verify the actual clone independently. Project-specific evidence comes from [main.c](../firmware/esp32/main/main.c), [Kconfig](../firmware/esp32/main/Kconfig.projbuild), [SDK defaults](../firmware/esp32/sdkconfig.defaults), [the codec](../firmware/common/wire.c) and [board state machine](../firmware/common/board.c).
