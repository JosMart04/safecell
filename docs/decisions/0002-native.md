# 0002 · Native incident supervision

Accepted December 13, 2026. Scope is SIMULATION with the REFERENCE profile.

## Provenance

The team adapted its Q2 supervisor and resource manager, Q1 trace markers and trace analysis, and L2 acquisition, heartbeat and control clients. The H1 decision core is unchanged. The new pair adapter binds accepted samples to capture time. H2 replaces the laboratory message ABI, synchronous logging, global status buffer, unbounded message exchanges and permissive startup. The lab images, private policies and raw evidence stay outside the repository.

## Local contract

The [versioned request](../../src/qnx/sc_ipc.h) uses one native QNX x86_64 ABI in a single guest. No native struct is sent to a different machine. The header, actual and advertised lengths, reply capacity, unused fields and permission are checked before processing. The acquisition connection registers one producer. The kernel supplies its PID, connection ID and security type. A command cannot inject a timer, acquisition or disconnect event.

| Operation | Permission | Constraint |
| --- | --- | --- |
| REGISTER and SAMPLE | sample | One acquisition connection per active session |
| HEARTBEAT | heartbeat | Independent liveness only |
| COMMAND | command | RESET, START, ESTOP, RELEASE or a strictly newer SESSION after source loss |
| STATUS and HISTORY | observe | Snapshot or bounded cursor page |

The operator first reads the current session and command generation. A change of B state or a consumed command advances the generation. Outdated generations, expired requests and duplicate commands fail. A running permit describes the current state. A renewal additionally requires this individual sample to be accepted. The [pair adapter](../../src/core/sc_pair.h) rejects future, expired and regressed capture times, including a capture reused under an increasing sequence. Capture and delivery use the same guest monotonic clock. Extending this check across clock domains requires a separate protocol.

QNX timer pulses generate TICK. An incoming message can also discover expiry before a pending pulse. Those checks are recorded as IPC_CHECK and have the same core expiry semantics. Disconnecting the registered source generates SOURCE_LOST. The first lock cause survives later secondary faults. New data, a new session or releasing a stop cannot start the exercise.

## Isolation

The explicit channel retains disconnect pulses and omits the unblock flag so that the client can time out independently during SEND and REPLY. Each exchange checks TimerTimeout and discards late replies. The deadline covers MsgSend. Initial service discovery and guest boot have separate failure paths. The startup runner checks SSH identity and bounds test execution.

The supervisor resolves every required permission and verifies both type names across its privilege transition before it enters the receive loop. Only the dedicated trace collector needs to configure tracing. The [QNX tracing guide](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.sat/topic/introduction_Components.html) describes that ability. An authorized launcher can start typed processes in this development image. This configuration does not protect against a compromised launcher or host.

The supervisor never writes event logs to disk in its receive loop. It records events and decisions in preallocated memory and marks transitions in the kernel trace. Independent readers pull up to 32 records at a time. An overrun reports a gap. The resource manager has its own timeout and never renews permission. The host stores bounded incident windows without raw media.
