# Third-party requirements

SafeCell contains the team's C, Python, shell and TypeScript sources, test data and documentation. It vendors no dependencies, model weights, device drivers, QNX files or prebuilt executables.

| External requirement | Use | Terms |
| --- | --- | --- |
| [GCC](https://gcc.gnu.org/onlinedocs/gcc/Copying.html) | Host C compiler | GNU GPL with applicable runtime exceptions |
| [usbipd-win](https://github.com/dorssel/usbipd-win) | Optional Windows tool that attaches the ESP32 USB serial adapter to WSL for the LED bench | GPL-3.0. Installed separately by the user and never distributed |
| [ESP-IDF v5.5.2](https://github.com/espressif/esp-idf/blob/v5.5.2/LICENSE) | Optional ESP32 firmware build with minimal components and no wireless stack | Apache-2.0 framework with separate component notices in the SDK. No SDK or firmware binary is distributed |
| [Espressif crosstool-NG](https://github.com/espressif/crosstool-NG), [CMake](https://cmake.org/licensing/) and [Ninja](https://github.com/ninja-build/ninja/blob/master/COPYING) | Xtensa cross-compilation and build tools | GCC and binutils GPL with applicable runtime exceptions, CMake BSD-3-Clause, Ninja Apache-2.0 |
| [GNU Make](https://www.gnu.org/software/make/), [Bash](https://www.gnu.org/software/bash/), [GNU Coreutils](https://www.gnu.org/software/coreutils/) and standard Linux command-line utilities | Build and verification | Respective open-source licenses |
| [Python](https://docs.python.org/3/license.html) | Runners and API | PSF License and included notices |
| [FastAPI](https://github.com/fastapi/fastapi), [Uvicorn](https://github.com/encode/uvicorn), [websockets](https://github.com/python-websockets/websockets) | Loopback HTTP and WebSocket service | MIT, BSD-3-Clause and BSD-3-Clause respectively |
| [Node.js](https://github.com/nodejs/node), npm, [TypeScript](https://github.com/microsoft/TypeScript), [Vite](https://github.com/vitejs/vite) | Web build | MIT and bundled terms, Artistic-2.0, Apache-2.0, MIT |
| [React](https://github.com/facebook/react) and React DOM | Local dashboard | MIT |
| [Three.js](https://github.com/mrdoob/three.js) and OrbitControls | Optional three-dimensional training view | MIT |
| [FFmpeg](https://ffmpeg.org/legal.html) and [ADB](https://android.googlesource.com/platform/packages/modules/adb/) | Optional local device adapters, supplied separately | FFmpeg LGPL or GPL depending on build, ADB source Apache-2.0 with component notices. Browser and platform installations are external prerequisites |
| [Lucide](https://lucide.dev/license) | Interface icons | ISC and MIT for Feather-derived icons |
| [OpenCV](https://github.com/opencv/opencv) and [opencv-python-headless](https://github.com/opencv/opencv-python) | CPU inference and public clip decoding | Apache-2.0, MIT packaging and bundled component notices including FFmpeg |
| [NumPy](https://numpy.org/doc/stable/license.html) | Image buffers and landmark coordinates | BSD-3-Clause with bundled notices |
| [Palm detection](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/palm_detection_mediapipe) and [hand pose](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/handpose_estimation_mediapipe) | ONNX models, reference Python adapters and palm example GIF from OpenCV Zoo | Apache-2.0 as declared in both directories. Downloaded separately and verified by SHA-256 |
| [eSpeak NG](https://github.com/espeak-ng/espeak-ng) | Local English narration generation | GPL-3.0-or-later and accompanying data notices. The program and voice data remain local |
| [QEMU](https://www.qemu.org/docs/master/about/license.html) | Isolated x86_64 guest | GPL version 2 and component-specific terms |
| [OpenSSH](https://www.openssh.com/policy.html) | Guest identity and file transfer | BSD-style and component-specific terms |
| [QNX SDP 8.0 and QNX OS 8.0](https://www.qnx.com/download/feature.html?programid=51624) | Target toolchain and runtime | Separate QNX license required |

The tested host used Ubuntu 24.04 on Windows with WSL2. Windows and QNX remain subject to their own terms. Each evaluator supplies their own licensed target environment. The [MIT license](LICENSE) applies to the team's original SafeCell work.

[Python requirements](host/api/requirements.txt) and the [npm lockfile](web/package-lock.json) record the dashboard packages. The built dashboard includes original license notices for its bundled libraries in `notices.txt`, linked from About. No fonts, scripts or services are loaded from a CDN.

First aid materials are external references. The original summaries in the guide link to the relevant publications and imply no endorsement. The demo requires no medical cloud service. Where supported, browser camera, phone-handler and local speech interfaces use the host platform facilities.

Private studio builds may use [ElevenLabs speech synthesis](https://elevenlabs.io/docs/api-reference/text-to-speech/convert) as an optional external service. The public repository does not distribute a voice model or those recordings. Generated studio files are excluded from the MIT grant. See [the local rendering procedure](docs/response-drill.md#voice-assets).
