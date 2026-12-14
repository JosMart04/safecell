# USB camera and physical input bench

For two live camera views with one QNX permit authority, use the [supervised simulator guide](supervised.md#two-cameras-on-the-laptop). The steps below describe the separate advisory sensor bench.

The Galaxy A30s running Android 11 was tested over a USB data cable using a local browser page. The Redmi has not been tested. This bench is opt-in. The normal simulation never starts a camera or mouse agent.

1. Complete [controller setup](controller.md). In WSL start `SC_BENCH=1 SC_DASHBOARD_PORT=8098 make dashboard-h4`. Select **Workcell → Sensor bench**. The private session key in `build/h4` is regenerated each launch.
2. From the browser, without extra tools:
   - **Laptop camera → Start camera** uses the browser's camera, like the Simulation preview, and streams 320 × 240 frames to QNX fusion. **Stop camera** releases it.
   - **Workpiece mouse → Capture mouse** uses the browser's Pointer Lock with unadjusted movement where available. Relative counts reach QNX about 20 times a second. Press Esc to release. The browser cannot tell mice apart, so leave the touchpad alone during a run. If a window refuses the lock, counting continues only while the cursor is over the page.
   - **Android phone** needs one USB forward from Windows with [Android platform tools](https://developer.android.com/tools/releases/platform-tools): `adb reverse tcp:8139 tcp:8098`. Then open Chrome on the phone at `127.0.0.1:8139/usb.html` and tap **Start camera**. Remove it afterwards with `adb reverse --remove tcp:8139`. The page shows these commands with copy buttons.

   These pages pair through `/api/v1/bench/pair/{channel}`. It answers only a same-origin browser request on a loopback host name, which refuses other sites and DNS rebinding. Any local process running as your user can already read the key file.
3. Optional Windows agents remain available for a specific USB mouse or a DirectShow camera. In Windows terminals at the repository root, use Python 3.12 with `websockets==17.4`. Each command below starts one bounded physical test. Only run the ones you intend to use.

```powershell
python tools/windows/bench.py mouse --seconds 300
python tools/windows/bench.py acer --seconds 300
python tools/windows/bench.py phone --seconds 390
```

The mouse agent selects the first relative mouse that moves. Pass `--device N` to choose a specific 1-based enumeration index. Indices may change. X and Y are relative counts. Without a photoelectric edge no absolute position is reported. The laptop agent requires FFmpeg with DirectShow and a 640 × 480 YUYV422 source at 30 FPS. Override the camera name with `--camera`. Close other camera users before opening the laptop feed.

The phone launcher uses [ADB reverse](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server) on USB port 8139 to Windows loopback port 8098. Unlock the phone, authorize only your own computer and allow camera access in the local browser. No APK or virtual webcam is required. The tested launcher targets the existing Chrome installation on the device. Keep the local page in front. **Stop inputs** closes the streams. Phone capture also ends on hiding the page, a connection timeout or after five minutes. Let the launcher exit to remove its temporary mapping. If interrupted, check `adb -d reverse --list` and remove only this test mapping with `adb -d reverse --remove tcp:8139`. Revoke debugging authorization after testing.

The local dashboard shows both feeds and counters. Frames stay in memory and only observations reach QNX. The BENCH mode accepts relative motion and camera geometry, with no physical reference, no operator commands and no authority over grants. The latest mouse reading is a local association, without hardware clock synchronization. The two projections have no depth calibration. Results on the bench do not establish accuracy or safety.

## Alternative routes considered

| Device | Evidence | Candidate path |
| --- | --- | --- |
| Samsung Galaxy A30s | [Samsung's SM-A307G update record](https://doc.samsungmobile.com/SM-A307G/010593200128/eng.html) lists Android 11. | Prefer the USB browser path above. Direct scrcpy camera capture requires Android 12. |
| Redmi Note 11 Pro+ | [Xiaomi's global 5G specifications](https://www.mi.com/global/product/redmi-note-11-pro-plus-5g/specs/) list Android 11 at launch. Variants and updates differ. | Prefer direct camera mirroring if the installed version is Android 12 or newer. Otherwise evaluate the preview path. |

If the phone actually offers **Webcam** in its USB settings, try that first. [Android's UVC implementation](https://source.android.com/docs/core/camera/webcam) requires device support beginning with Android 14 QPR1. USB debugging alone does not expose a webcam.

A possible open-source fallback on Windows is [scrcpy](https://github.com/Genymobile/scrcpy) (Apache-2.0) plus [OBS Studio](https://github.com/obsproject/obs-studio) (GPL). These are optional and outside the app. No wireless debugging, recording, streaming or microphone access is needed.

1. Use only a trusted computer and a USB data cable. Approve the debugging prompt only after checking the host. Use a single phone. [Select USB explicitly](https://github.com/Genymobile/scrcpy/blob/master/doc/connection.md).
2. On Android 12 or later try `scrcpy --select-usb --no-audio --no-control --video-source=camera --camera-facing=back`. See [camera support](https://github.com/Genymobile/scrcpy/blob/master/doc/camera.md). On Android 11, use `scrcpy --select-usb --no-audio --no-control` with the preview already open. Screen mirroring can expose notifications and UI. Use a clean preview, disable notifications and stop if the preview is black or obstructed.
3. In OBS, capture only the scrcpy window. Crop away controls. Use a landscape 4:3 scene. Start [Virtual Camera](https://obsproject.com/kb/virtual-camera-guide) and select it in Workcell. Keep other windows and personal information out of view.
4. With no machinery connected, verify orientation, the overlay, both warning levels and delay. Unplug the cable and check source loss. A virtual camera can keep sending frozen pixels with new timestamps. SafeCell cannot certify that the physical source is still updating in that case. Stop the virtual source on disconnect.
5. Stop video, close OBS and scrcpy, revoke USB debugging authorizations and turn off debugging after the trial.

The mirror and virtual camera introduce extra buffering. Compare against the built-in camera with the same scene. The dashboard round trip excludes exposure, phone encoding, USB transport before browser delivery and display lag.
