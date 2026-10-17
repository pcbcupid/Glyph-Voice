# GLYPH VOICE + GLYPH WHISPER

[**GLYPH VOICE app**](#glyph-voice-app) · [**GLYPH VOICE web**](#glyph-voice-web) · [**GLYPH WHISPER**](#glyph-whisper)

**One microphone kit. Three ways to use your voice.** This repository contains
three separate projects—not three installation steps. Pick the one you want:
an Android transcription app, a self-hosted browser app, or a cross-platform desktop
dictation tool that inserts your words into another application's text field.

All three receive audio from a **PCB Cupid GLYPH C6 + I²S microphone** over local
Wi-Fi. Click the board's **BOOT** button to start speaking; click again to finish.
None uses the phone or laptop microphone.

## Choose your project

| Project | What it does | Where local speech recognition runs | Main folders |
| --- | --- | --- | --- |
| [GLYPH VOICE app](#glyph-voice-app) | Live transcription, saved conversations and optional summaries on Android | On the Android phone; model bundled in the APK | [`app/`](app/), [`core/`](core/) |
| [GLYPH VOICE web](#glyph-voice-web) | Transcription and optional summaries in a desktop/phone browser | On your own computer running the Python server—not inside the browser | [`web/`](web/), [`server/`](server/), [`installation/`](installation/) |
| [GLYPH WHISPER](#glyph-whisper) | A small desktop overlay: dictate, optionally polish a prompt, insert it at the cursor | On your Windows, macOS or Linux computer, directly from the board | [`GLYPHWHISPER/`](GLYPHWHISPER/) |

**Use only one receiver per board at a time.** Disconnect the Android app before
connecting web or Whisper. Their histories and settings are separate; they do not
sync. Android supports a foreground background service, subject to phone power
restrictions. Web requires a visible page and awake computer. Whisper is a desktop
app—not an iPhone/Android keyboard. Its insertion permissions vary by OS;
see the [desktop platform table](GLYPHWHISPER/README.md#platform-support).

[Hardware and firmware](#shared-hardware-and-firmware) · [Model files](#where-the-model-lives)
· [Folder map](#repository-map) · [Checks and limitations](#checks-and-limitations)

## GLYPH VOICE app

**Native Android application, written in Java.** Use this when you want the phone
itself to receive audio, run local Parakeet, and keep your transcription available
without a computer or Python server.

**Folders:** [`app/`](app/) contains the Android UI, settings and foreground service;
[`core/`](core/) contains audio/network/speech components and host tests.
**Requirements:** Android 8.0+, 64-bit ARM64 phone, at least 2 GB free storage, and
enough available RAM/CPU for the local model. x86_64 builds are included for development.

### Install and use

1. Prepare the board using [Shared hardware and firmware](#shared-hardware-and-firmware).
2. Install a matching APK from your maintainer or [GitHub Releases](https://github.com/pcbcupid/Glyph-Voice/releases).
   Read that release's notes: older APKs/firmware can have different setup screens.
   To get the current source version, build it below.
3. Join the board's Wi-Fi network, or use the phone hosting its configured hotspot.
4. Open **GLYPH VOICE → Connect Glyph** and enter the board's serial-monitor IP,
   optionally followed by `:8080`. This is the board IP, not the computer IP.
5. Complete notification/background prompts. Leave speech recognition on **Local**
   and wait for the bundled English model to prepare. No model download on the phone.
6. Click **BOOT**, speak, then click **BOOT again**. Text updates live and remains
   after stopping. **Stop & summarize** can also stop a recording from the app.
7. Copy the text, revisit conversations in the left drawer, or delete them.
   The right drawer contains summaries and settings.

Optional **Connect your API** configures DeepSeek/OpenAI text summaries. Once
configured, clean completed recordings can be summarized automatically. This sends
transcript text to the selected provider; it is separate from local transcription.
Optional cloud STT uploads audio and must be selected explicitly. Local STT remains
the default; there is no silent cloud fallback.

[Full Android guide](kit/APP.md) · [Summary behavior/privacy](docs/AI.md)
· [Connection troubleshooting](kit/CONNECTION.md)

### Build the Android APK

From the repository root, with JDK 17, Android SDK 36, Build Tools 35.0.0 and Python 3.11+:

```sh
python3 tools/fetch_assets.py
./gradlew :core:test :app:assembleDebug :app:lintDebug
```

Windows: use `gradlew.bat` instead of `./gradlew`. Android Studio can open the
repository root as the Gradle project. Initial dependencies/model preparation
needs internet; it does not upload speech.

Debug APK: **`app/build/outputs/apk/debug/app-debug.apk`** after a successful build.
Release signing/distribution: [release guide](docs/RELEASING.md). Building Android
does not install or start the web app or Whisper.

## GLYPH VOICE web

**React + TypeScript frontend and a Python local-model backend.** Use this when
you want to transcribe in a browser. The server runs Parakeet on your computer;
the browser displays the text. Installing the PWA does not put Parakeet inside
the phone browser or enable background/locked-screen recording.

**Folders:** [`web/`](web/) is the frontend; [`server/`](server/) is the local STT
and optional text-summary backend; [`installation/`](installation/) supplies the
one-time installers. The start commands below live at the **repository root**.

### Install once

Download/extract the **whole repository**, then open a terminal in its root folder.
Run the installer for your computer while online:

| Computer | Install once | Start each time |
| --- | --- | --- |
| Linux x86_64, glibc | `bash installation/install.sh` | `bash start-web.sh` |
| Windows x64 | `installation\install.cmd` | `start-web.cmd` |
| macOS Intel / Apple Silicon | `bash installation/install-macos.command` | `bash start-web.sh` |

The installers prepare project-local Python, Node, web/backend packages and the
English Parakeet model. No Arduino IDE or Android Studio is installed or required
for running web. Allow at least **5 GB free disk space**; plan for **4–6 GB available
RAM** during inference. Actual speed depends on the computer.
See [installer requirements and troubleshooting](installation/README.md).

### Start and use

1. Run the start command above. It builds the frontend, starts the backend, and
   opens **http://localhost:8765**. You do not need to run Python manually.
   `bash start.sh` is a Unix alias for the same **web** launcher, not Whisper.
2. Keep the terminal open. Copy its private **server access token**; this is not
   an AI provider API key. Do not share the token.
3. Choose **Connect Glyph**, enter your board's serial IP, then
   **Next: speech recognition → Local model**.
4. Enter the local server URL/token, confirm local-server audio processing, and
   use **Choose model folder → Load this model locally**. The picker shows the
   server computer's disk, not the phone filesystem.
5. Wait for model warm-up and **Glyph connected**, then click BOOT to speak.
   Click BOOT again, or **Stop & summarize**, to finish.
6. Copy text or revisit/delete it in the conversation drawer. Optional summaries
   are configured in the right drawer under **Connect your API**; provider keys
   remain tab-local and must be re-entered after refresh.
7. Keep the browser visible and the computer awake. Hiding/locking the browser
   interrupts this foreground workflow. Use **Ctrl+C** in the launcher terminal
   when you want to stop the server.

After preparation, local transcription works with internet disconnected while
local Wi-Fi and the server remain available. To prohibit dependency installation
at startup: `bash start-web.sh --no-install` (Windows: `start-web.cmd --no-install`).

**Phone/iPhone browser:** the default launcher is computer-local only.
`localhost` on your phone is the phone, not your laptop. Follow the
[LAN/HTTPS and optional Glyph bridge setup](server/README.md#phonelan-and-optional-glyph-bridge)
to expose the server on a trusted LAN. The server computer must stay on. iPhone
foreground use is the target; do not treat this as validated Safari/background parity.
Do not disable browser security or expose the service with public port forwarding.

[Web features and development](web/README.md) · [Server/self-hosting guide](server/README.md)
· [Installation guide](installation/README.md)

## GLYPH WHISPER

**Native Python desktop dictation for Windows, macOS and Linux.** Use this when you want
to think aloud, turn speech into a prompt, and insert it into the text field you
are already using—an editor, browser, or terminal application.

**Folder:** [`GLYPHWHISPER/`](GLYPHWHISPER/) (uppercase; previously `voicingtheAI/`).
It connects directly to the board and runs local Parakeet in its own worker.
It does **not** need the web server, browser, React, Electron, or an Android phone.
The name is Glyph Whisper; the speech model is still **Parakeet**, not OpenAI Whisper.

### Prepare and launch

From the repository root on **Linux or macOS**:

```sh
bash GLYPHWHISPER/install.sh
bash GLYPHWHISPER/start.sh --doctor
bash GLYPHWHISPER/start.sh
```

On **Windows**, run:

```bat
GLYPHWHISPER\install.cmd
GLYPHWHISPER\start.cmd
```

The installer supplies private Python/Qt/speech dependencies in `GLYPHWHISPER/.venv`
and downloads the verified Parakeet model once if missing. Existing verified model
files are shared with web, not duplicated. Pass `--skip-model` to choose your own
extracted model later. No Node, Arduino or Android tools are installed for Whisper.
macOS also has `install-macos.command` and `start-macos.command` launchers.
See [platform setup and permissions](GLYPHWHISPER/README.md#install-and-start).

Already prepared this checkout? Just use **`bash GLYPHWHISPER/start.sh`**.
If you used the old folder name, update your launcher/shortcut and quit the old
running app before starting this one. Saved settings/history move with the folder.

### Dictate into another application

1. Disconnect Android/web from the board, then enter its serial IP in Glyph Whisper.
2. Under **Settings**, check the detected local model folder. Use the extracted
   streaming model described in [Model files](#where-the-model-lives).
3. Leave **Insert at cursor when finished** enabled and click **Connect**.
   Complete any OS insertion permission prompt (Accessibility on macOS,
   keyboard/clipboard portal on GNOME). Wait for **Ready**;
   the setup window tucks away.
4. Click your destination text field and leave it focused. Click **BOOT** and
   speak. The small bottom overlay shows your words without requesting focus.
5. Click **BOOT again**. After final transcription/prompt editing, the app sends
   the configured paste shortcut. **It never presses Enter or submits the prompt.**
6. Review the result before sending. If insertion is unavailable, use **Copy**.

The overlay only has text, status, Copy and Settings—no Start/Stop controls.
Choose **Settings → Paste shortcut → Ctrl+Shift+V** for Linux/Windows terminals,
or **Ctrl+V** for most browser/editor fields; macOS uses **Cmd+V**. Reconnect to apply settings. Settings also contains
History, Disconnect and Quit. Running the start command again reopens the existing
window, rather than loading another model.

Prompt modes: **Basic cleanup** is offline whitespace/punctuation cleanup, not an
AI rewrite. **Ollama** optionally uses a separately installed local text model.
**DeepSeek** optionally sends the completed transcript to its cloud API after
explicit setup/consent. Speech recognition stays local in all three desktop modes.

Settings/history are private local files under `GLYPHWHISPER/.state/`, excluded
from Git. Desktop insertion is permissioned, requires an unlocked desktop, and
depends on the focused application accepting the chosen paste shortcut.

[Full desktop guide and insertion troubleshooting](GLYPHWHISPER/README.md)
· [Desktop verification and performance limits](GLYPHWHISPER/VERIFICATION.md)

## Shared hardware and firmware

All three projects use the same **GLYPH C6**, compatible I²S microphone, local
2.4 GHz Wi-Fi and protocol-v1 audio stream. The board transmits **16 kHz mono PCM16**;
speech inference runs on the receiver, not on the board. One BOOT click starts
recording and the next stops it. There is no fixed duration/silence cutoff, but
finite audio buffers, CPU capacity and network faults can interrupt a recording.

Current source firmware is **transport-r14: direct Wi-Fi, manual IP, C6 only**:

1. Wire the kit using the [hardware guide](kit/HARDWARE.md). Power off before rewiring.
   C6 mic pins: LR **16**, WS **17**, SD **23**, SCK **22**; BOOT **9**; LED **14**.
2. Build/flash using [firmware/README.md](firmware/README.md). A fresh checkout
   needs a private `firmware/glyph_voice/secrets.h` copied from `secrets.example.h`
   with **your** Wi-Fi credentials. The maintainer's local `v60` credentials are
   not distributed in Git. Changing networks requires rebuilding this firmware.
3. Enable the configured 2.4 GHz/WPA2 network and power the board with BOOT released.
   No Bluetooth, setup hotspot, naming wizard or three-second countdown runs in r14.
4. Open Serial Monitor at **115200 baud**. Copy the `[ready]` recording address,
   for example `192.168.1.42:8080`. Enter your actual address in the chosen project.
   Send `STATUS` if you missed it; DHCP can change it.
5. Connect the receiver to the same trusted network. LED blinking means no Wi-Fi
   IP; steady means Wi-Fi joined, **not** that the speech model is ready.

**Private firmware binaries contain their compiled Wi-Fi password—do not publish
them.** Use the correct C6 image/partition settings, never a C3 image.
The older [workshop guide](docs/WORKSHOP.md) and
[browser-flashing walkthrough](kit/FIRMWARE.md) retain r11 setup-portal instructions
for that historical firmware. Check the banner before following those steps;
r14 has no setup portal. No new public binary is published by editing this source.

## Where the model lives

All three local STT paths use **Parakeet Unified English 0.6B INT8 streaming 1120ms**.
The large model weights are **not on GitHub in the source tree**.

| Project | Model delivery |
| --- | --- |
| Android | APK bundles it; extracted locally on the phone. Source builders run `python3 tools/fetch_assets.py`. |
| Web | One-time installer downloads it to the computer; start-web reuses the selected local collection. |
| Glyph Whisper | Installer downloads/reuses the shared verified model, or pass `--skip-model` and choose an existing extracted folder in Settings. |

Default web-installer location, also detected by Whisper:

```text
.tools/local-models/
  sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-streaming-1120ms/
    encoder.int8.onnx
    decoder.int8.onnx
    joiner.int8.onnx
    tokens.txt
```

Keep the model's license/notices alongside it. Alternatively put a trusted, verified
extracted model in a collection such as `models/` and select the **inner folder
containing the four files** in Whisper. Web first selects the collection root
via `bash start-web.sh --models-dir /absolute/path/to/models`, then picks the model
inside the browser. Replace example paths with your actual location and quote
paths containing spaces.

For a fresh Whisper-only install, obtain and verify the model using the
[download/checksum/extraction instructions](server/README.md#requirements-and-model-support),
then choose that extracted folder. You do not need to run the web server to use it.
Do not select a ZIP, GGUF, arbitrary Hugging Face directory, Parakeet TDT, or the
non-streaming export. Initial downloads require internet; later local STT does not.
[Model provenance/license](docs/MODEL.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Repository map

| Path | Belongs to / purpose |
| --- | --- |
| [`app/`](app/) + [`core/`](core/) | GLYPH VOICE Android; root Gradle files build it |
| [`web/`](web/) | GLYPH VOICE React frontend |
| [`server/`](server/) | Web local-model backend, optional board bridge and summary relay |
| [`installation/`](installation/) | Web installers for Linux, Windows and macOS |
| `start-web.sh`, `start-web.cmd`, `start.sh` | Web launchers at repository root |
| [`GLYPHWHISPER/`](GLYPHWHISPER/) | Windows/macOS/Linux desktop source, OS installers/launchers, tests and guide |
| [`firmware/`](firmware/) | Shared GLYPH C6 firmware and build/connection instructions |
| [`hardware/`](hardware/) + [`kit/`](kit/) | Wiring diagram, hardware and participant guides |
| [`tools/`](tools/) | Model retrieval, release/build scripts, simulator and diagnostics |
| [`docs/`](docs/) | Protocol, model, privacy, testing, releases and historical workshop docs |
| `.tools/` | Generated local tools/models/build outputs; ignored, not supplied by Git |

## Checks and limitations

- **Android:** `./gradlew :core:test :app:assembleDebug :app:lintDebug`.
  See [testing guide](docs/TESTING.md) and [historical verification](docs/VERIFICATION.md).
- **Web/server:** follow [web checks](web/README.md#checks) and
  [backend checks](server/README.md#checks); use the prepared Python environment.
- **Whisper:** follow [desktop checks](GLYPHWHISPER/README.md#verification) and
  [measured performance/remaining checks](GLYPHWHISPER/VERIFICATION.md).
- **Firmware:** [build and host/physical checks](firmware/README.md#host-checks).

Passing software checks does not establish reliable Wi-Fi, microphone wiring,
realtime speed, iPhone compatibility, or insertion into every application.
Native Windows/macOS web installation still needs target-machine rehearsal.
Do a short physical BOOT → speak → BOOT test before relying on a workshop kit.

Local STT sends no audio to a cloud speech provider. Explicit cloud STT uploads
audio; optional summaries/prompt editing can send transcript text. Histories are
local to each project, and no audio library or analytics is created by default.
Use trusted Wi-Fi and keep provider keys, server tokens, `.state`, signing keys,
`secrets.h` and personal firmware binaries out of commits and public downloads.

Project source uses the [MIT license](LICENSE). Models and dependencies retain
their own [licenses and notices](THIRD_PARTY_NOTICES.md).
