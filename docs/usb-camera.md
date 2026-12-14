# USB-only camera feasibility

Design review only. Neither phone has been queried, paired or tested. SafeCell enumerates browser video inputs after the user grants camera access. Select a Windows video source in Workcell. If a device is added later, stop and re-enable the camera to refresh the list.

| Device | Evidence | Candidate path |
| --- | --- | --- |
| Samsung Galaxy A30s | [Samsung's SM-A307G update record](https://doc.samsungmobile.com/SM-A307G/010593200128/eng.html) lists Android 11. Check the installed version. | On Android 11 mirror the screen with a camera preview open. Direct scrcpy camera capture requires Android 12. |
| Redmi Note 11 Pro+ | [Xiaomi's global 5G specifications](https://www.mi.com/global/product/redmi-note-11-pro-plus-5g/specs/) list Android 11 at launch. Variants and updates differ. | Prefer direct camera mirroring if the installed version is Android 12 or newer. Otherwise evaluate the preview path. |

If the phone actually offers **Webcam** in its USB settings, try that first. [Android's UVC implementation](https://source.android.com/docs/core/camera/webcam) requires device support beginning with Android 14 QPR1. USB debugging alone does not expose a webcam.

A possible open-source fallback on Windows is [scrcpy](https://github.com/Genymobile/scrcpy) (Apache-2.0) plus [OBS Studio](https://github.com/obsproject/obs-studio) (GPL). These are optional and outside the app. No wireless debugging, recording, streaming or microphone access is needed.

1. Use only a trusted computer and a USB data cable. Approve the debugging prompt only after checking the host. Use a single phone. [Select USB explicitly](https://github.com/Genymobile/scrcpy/blob/master/doc/connection.md).
2. On Android 12 or later try `scrcpy --select-usb --no-audio --no-control --video-source=camera --camera-facing=back`. See [camera support](https://github.com/Genymobile/scrcpy/blob/master/doc/camera.md). On Android 11, use `scrcpy --select-usb --no-audio --no-control` with the preview already open. Screen mirroring can expose notifications and UI. Use a clean preview, disable notifications and stop if the preview is black or obstructed.
3. In OBS, capture only the scrcpy window. Crop away controls. Use a landscape 4:3 scene. Start [Virtual Camera](https://obsproject.com/kb/virtual-camera-guide) and select it in Workcell. Keep other windows and personal information out of view.
4. With no machinery connected, verify orientation, the overlay, both warning levels and delay. Unplug the cable and check source loss. A virtual camera can keep sending frozen pixels with new timestamps. SafeCell cannot certify that the physical source is still updating in that case. Stop the virtual source on disconnect.
5. Stop video, close OBS and scrcpy, revoke USB debugging authorizations and turn off debugging after the trial.

The mirror and virtual camera introduce extra buffering. Compare against the built-in camera with the same scene. The dashboard round trip excludes exposure, phone encoding, USB transport before browser delivery and display lag.
