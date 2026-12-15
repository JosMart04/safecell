# QNX response exercise

## Architecture and limits

[QNX automotive telematics](https://www.qnx.com/solutions/industries/automotive/telematics.html) describes a platform for in-vehicle communications. The [European Commission eCall overview](https://transport.ec.europa.eu/transport-themes/smart-mobility/road/its-directive-and-action-plan/interoperable-eu-wide-ecall_en) describes manual and automatic emergency activation with a data exchange and a voice channel. These are design inspirations. SafeCell implements neither eCall nor an automotive crash detector. No vendor-specific crash sequence or safety certification is claimed. We use the native [QNX pulse mechanism](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.getting_started/topic/s1_msg_Pulses.html), typed IPC and disconnect handling, without claiming a High Availability Manager deployment.

A bounded state machine inside [the supervisor](../src/qnx/supervisor/sc_supervisor.c) owns the response ID, state and monotonic deadline. Keeping those three fields in the existing timer loop avoids a new privileged process and a second notion of incident ownership. The recorder, browser, audio and optional phone agent are separate consumers. The supervisor never waits for playback or a call. A VM pause can pause guest time. The controller has its own lease. A complete laptop power failure can also stop the simulator and the voice guide. Neither a deadline nor a phone acknowledgment survives every power failure.

| Event | Result | Verification |
|---|---|---|
| Fresh projected pattern, lost vision or technical trip | Lock the simulated permit. No injury inference | F12–F20, Fault lab |
| Observed zone entry from RUNNING | QNX records first cause and CHECK with 10 s experimental deadline | verify-supervised |
| I'm OK | CHECK_OK closes the question. Permit remains zero | verify-supervised, duplicate refused |
| No response | NO_REPLY on a native pulse or incoming deadline check. Local help prompt only | F21, Fault lab unanswered check without a browser |
| Explicit Request help | HELP locks the exercise or preserves the existing lock. The optional private adapter may dispatch once | F22, isolated guest and mocked host tests |
| Lost or expired adapter | DISARMED or UNAVAILABLE. A person must seek another channel | F23, host tests |
| Duplicate or previous run | Generation check in QNX and one exclusive local claim per incident | F24, host tests |
| Missing audio or blocked playback | Text and replay remain available | F25, manual browser check |
| Unsupported torch, blocked USB or a locked phone | Ambient light and local instructions. No attempt to bypass device controls | F26, physical checks pending |

After HELP or NO_REPLY choose **Close check**, restore a tracked hand outside both bands and issue **Reset** then **Start**. Closing the check does not end an existing phone call. A restart creates a new exercise. Incident evidence is bounded in memory, so export it before restarting. The exercise does not monitor the microphone or diagnose an injury. Manual **First aid** is available independently. Practice scripts reference [Peru MINSA and SAMU](https://www.gob.pe/1013-solicitar-atencion-medida-en-caso-de-emergencia.samu) and the [topic sources](../web/src/assistance.ts). For a real emergency in Lima, contact SAMU at 106 immediately. Do not wait for this exercise or use an emergency number to test it.

## Optional private test phone

The dashboard never receives a number. The Windows companion watches the local simulator, separately from the phone's camera tunnel. A USB Android device must be powered, unlocked, authorized and attended. The user must confirm recipient consent and possible carrier charges before arming. Keep the public emergency number out of the private list. The script accepts at most three distinct Peruvian mobile numbers in international format. Use one selected consenting volunteer per exercise. The Android [call intent](https://developer.android.com/guide/components/intents-common#Phone) may be blocked or require interaction, a dialer or a SIM choice. Switching to telephony can suspend the camera. Use the laptop as primary.

1. First rehearse with `python tools/windows/private_call.py` from Windows. It is a two-minute simulation with no ADB activity. Look for the ready state. Press **Request help · simulation** and confirm. Verify the simulated outcome and close the check.
2. Only for an attended real test, place `SC_PRIVATE_CALL=1` and `SC_PRIVATE_CONTACTS=<consenting mobile>` on separate lines in ignored `local/.env`. Use a comma for additional consenting numbers. Keep this file private. Never include it in a distribution.
3. From Windows run `python tools/windows/private_call.py --prepare` with an idle or closed response exercise. Keep the Galaxy unlocked. On the laptop, refresh the page on port 8098. **Request local help** opens a voice exercise only when no test phone is prepared. For up to 15 minutes **Request help · test phone** offers an attended test. Accept the browser prompt to open HELP in QNX. Within 45 seconds on the same dashboard choose **Confirm real test call** or **Cancel call**. No Windows pop-up is needed. An approved attempt can incur carrier charges. A timeout or cancellation sends nothing. Close the check before another exercise.

   The single-use choice is bound to the current QNX run and HELP incident. The Windows companion checks freshness, the controller type, permit zero and a matching response again before it requests Android telephony. Closing a check invalidates an outstanding choice. The adapter stops after one attempt. To repeat after an attempt, close the check, run the preparation command again and request fresh help. Never run two adapters together. The older `--arm` command uses an advance console confirmation instead.
4. Confirm ringing or answer independently at the receiving phone. REQUEST_SENT only means Android reported a successful activity launch. Credit, coverage, carrier rejection, silent mode, power, USB and answer cannot be guaranteed or distinguished reliably. If the request fails, use another phone or ask a nearby person for help. Do not wait for redial.

The contact adapter has automated coverage with mocked telephony. In one attended private exercise on 2026-12-15, the operator confirmed the on-page prompt, Android accepted the outgoing request and the operator reported ringing at the second handset. The originating phone was a USB-connected Galaxy A30s. This verifies one configuration only. Answer, SIM selection, locked-screen behavior, credit and coverage failures remain unverified. No automatic service call is implemented.

The loopback and USB routes are for a trusted single-user demonstration. Other local processes are outside the trust model. Use neither public port forwarding nor a shared workstation. The system does not defeat the lock screen, enable a radio or place a call from a powered-off device.

## Attended camera check

In a separate 2026-12-15 trial with the phone adapter disarmed, the operator performed Reset and Start with the laptop camera. QNX logged RUNNING, followed by ZONE_ENTRY, LOCKED, permit 0 and CHECK. The operator confirmed the injury question appeared and the voice played. The unanswered check transitioned to NO_REPLY after the configured ten-second interval. These two attended trials establish separate paths. A camera-triggered request and telephone dispatch within the same incident remain a separate test. The controller was simulated throughout.

## Voice assets

The public build renders local eSpeak NG narration and uses text when audio cannot play. In private builds only, the optional [ElevenLabs speech API](https://elevenlabs.io/docs/api-reference/text-to-speech/convert) renders the reviewed English guide, drill prefix and two response cues. This proprietary service is an optional production exception. It is not a runtime dependency. No model weights or generated studio audio are distributed under the project license. Verify publication rights for the account and voice before distributing a recording.

Keep ELEVENLABS_API_KEY and optional ELEVENLABS_VOICE_ID in the ignored local settings. Run `python3 tools/build/voiceover.py --generate` explicitly to spend credits on missing scripts. Cache names hash the script, settings and voice. Ordinary builds reuse matching local PCM files without sending requests. No contact, captured image, medical question, or incident record enters the speech request. The desktop plays the check and help cues when permitted. The phone starts muted to avoid two simultaneous prompts. Browser autoplay, user settings and audio routing can prevent sound.
