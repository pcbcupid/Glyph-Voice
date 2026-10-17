# Glyph Whisper

A separate **Windows, macOS and Linux desktop** application for your existing GLYPH C6 microphone.
Focus a prompt box, click BOOT, speak while thinking, click BOOT again, and insert a
clean prompt at the cursor. **It never presses Enter or submits the prompt.**

The compact overlay has only your words, status, Copy and Settings. Recording is
controlled by the board's BOOT button; there are no on-screen Start/Stop controls.
Source folder and Python package: **`GLYPHWHISPER/`** (uppercase). This is one of
the repository's [three projects](../README.md#choose-your-project); it is not the
Android app or the browser/server UI.

The previous `voicingtheAI/` folder has been renamed. Use the new commands below;
saved settings/history move with the folder. The GTK application ID stays stable;
Qt has its own per-checkout single-instance guard. Quit before switching frontends.
Quit any old running instance before launching this renamed package. If you had a
private virtual environment inside the old folder, recreate it with the installer
at the new path; Python virtual environments are not generally relocatable. Shared
project runtimes and models outside this folder do not need moving or reinstalling.

This directory is a desktop product, not a replacement Android/web build. The
installer shares the existing verified Python/model bootstrap but skips web tools. No new firmware
is needed: use the current Wi-Fi/manual-IP firmware and your existing microphone.

## Platform support

| Computer | Interface / automatic insertion | Status |
| --- | --- | --- |
| Windows 10/11 x64 | Qt / native `SendInput`, Ctrl+V or Ctrl+Shift+V | Implemented; needs a real Windows permission/focus/paste check |
| macOS 13+ Intel or Apple Silicon | Qt / Quartz Cmd+V with Accessibility permission | Implemented; needs a real Mac permission/focus/paste check |
| Linux x64, GNOME (Fedora, Ubuntu, Debian, etc.) | Existing GTK/XWayland UI and keyboard + Clipboard portal | Existing path retained; portal availability depends on desktop version |
| Linux x64, X11 (KDE, Cinnamon, Xfce, etc.) | Qt / XTEST keyboard with desktop-lock check | Implemented; unknown lock state falls back to Copy |
| Other Linux Wayland desktops | Qt transcription/history/Copy; automatic insertion needs a supported portal frontend | No attempt to bypass Wayland security; use Copy or a supported GNOME session |

“All platforms” here means the three desktop OS families, **not every CPU,
compositor, old OS release, mobile keyboard or target application**. The supplied
installers target x64 Windows/Linux and native Intel/Apple Silicon Macs. Windows
ARM, Linux ARM, Alpine/musl and headless sessions are not validated installer targets.
Qt Linux wheels require glibc 2.34+ and ordinary graphical desktop libraries.
Keep the computer awake and unlocked for automatic insertion.

The software checks run locally on Fedora; a GitHub Actions matrix is configured
for Windows, macOS (Intel/ARM) and Linux. Configuring that matrix is **not** a claim
that those CI jobs or real cross-app insertion have already passed. See
[verification](VERIFICATION.md). Android users have the separate
[GLYPH VOICE app](../README.md#glyph-voice-app); iPhone users can use the
[web interface](../README.md#glyph-voice-web), not this desktop overlay.

## Install and start

Download/extract the **whole repository**, not just this folder. Run commands
from its root. Installation needs internet; normal local transcription does not.

### Windows

Double-click `GLYPHWHISPER/install.cmd` once, then `GLYPHWHISPER/start.cmd`.
Or from Command Prompt:

```bat
GLYPHWHISPER\install.cmd
GLYPHWHISPER\start.cmd --doctor
GLYPHWHISPER\start.cmd
```

Use a normal user session, **not Run as administrator**. Windows can block paste
into administrator/UAC/password windows; do not elevate this app to bypass that.
Remote Desktop/disconnected sessions are Copy-only. Allow private-network access
if Windows asks, and do not expose the board to public networks.

### macOS

```sh
bash GLYPHWHISPER/install-macos.command
bash GLYPHWHISPER/start-macos.command --doctor
bash GLYPHWHISPER/start-macos.command
```

The `.command` launchers can also be opened in Finder if executable; Terminal is
the reliable fallback after downloading a ZIP. On first Connect, allow the
Python/terminal shown by macOS under **System Settings → Privacy & Security →
Accessibility**. Reconnect (or quit/reopen if macOS requests it) after granting
access. The app never grants this permission itself. **Cmd+V** is used for both
editors and Terminal; Input Monitoring/screen recording is not requested.
Allow Local Network access if the OS prompts for the board connection.
These are source launchers—not a signed/notarized `.app` or DMG. Moving the Python
installation can change the identity macOS has authorized.

### Linux

```sh
bash GLYPHWHISPER/install.sh
bash GLYPHWHISPER/start.sh --doctor
bash GLYPHWHISPER/start.sh
```

GNOME with system GTK bindings uses the existing permissioned portal interface.
Other desktops use Qt. Force a frontend with `--ui gtk` or `--ui qt`; **quit the old
instance before switching**. Do not run both frontends against the same board.

For GNOME/Wayland insertion, install missing OS packages yourself:

```sh
# Fedora GNOME
sudo dnf install python3-gobject gtk3 xorg-x11-server-Xwayland xdg-desktop-portal-gnome
# Ubuntu/Debian GNOME
sudo apt install python3-gi gir1.2-gtk-3.0 xwayland xdg-desktop-portal-gnome
```

A sufficiently recent **Clipboard portal** must actually be implemented by your
desktop. Installing the package on an older distribution does not guarantee that
interface exists. If it is missing, Copy is available. For Qt's `xcb` plugin error
on Ubuntu/Debian, install `libxcb-cursor0 libxkbcommon-x11-0`; Fedora equivalents
are `xcb-util-cursor libxkbcommon-x11`. No root input daemon or compositor security
bypass is used. X11 insertion refuses unknown/locked screens; a ScreenSaver D-Bus
service supported by the adapter is required.

### What the installer does

It bootstraps private Python, creates **`GLYPHWHISPER/.venv`**, installs pinned
speech/Qt packages, and obtains the hash-verified Parakeet model once. Weights live
in **`.tools/local-models/sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-streaming-1120ms/`**,
shared with web. Existing verified weights are retained. No Arduino, Android, Node,
cloud account, system Python changes or administrator installation is required.
OS desktop libraries and macOS permissions remain explicit OS setup steps.

Already have the extracted model elsewhere? Pass `--skip-model` to the install
command and select it in Settings. `--models-dir /path/to/collection` also avoids
the download; the installer prints where to select your extracted model and does
not overwrite your saved choice. API keys/settings/history are never copied to Git.
The launcher may reuse a compatible project speech runtime without modifying it.
`GLYPHWHISPER_PYTHON` overrides the worker Python path; `VOICING_AI_PYTHON` remains
a legacy alias. Startup never downloads a model or silently installs packages.

## Start on this computer

From the repository root:

```bash
bash GLYPHWHISPER/start.sh
```

On Windows use `GLYPHWHISPER\start.cmd`; on macOS the shell command above also works.
The launcher detects your existing Parakeet files and prepared Python environment.
It uses GTK on a prepared GNOME desktop and Qt on Windows/macOS/other Linux desktops.
There is no browser, Electron runtime, local HTTP server or automatic model download
in this application's normal startup.

1. **Disconnect the old Android/web app from Glyph.** A board accepts one audio client.
2. Enter the board's IP from USB serial, for example `192.168.1.42:8080`. The example
   is not your discovered IP; use your board's actual address.
3. Expand **Settings** if you need to change the detected Parakeet model folder.
   Choose the folder containing
   `encoder.int8.onnx`, `decoder.int8.onnx`, `joiner.int8.onnx` and `tokens.txt`.
4. Basic cleanup is the offline default; optional prompt editing is under Settings.
5. Leave **Insert at cursor when finished** enabled and click **Connect**. Approve
   your desktop's permission prompt, if shown (see the platform setup above).
   GNOME requests keyboard/clipboard, not screen capture or pointer control.
   If denied, Copy remains available. On GTK use **Enable insertion** to retry;
   on Qt reconnect after granting OS permission.
6. Under **Settings → Paste shortcut**, choose **Ctrl+V** for browsers/editors,
   or **Ctrl+Shift+V** for terminal-hosted
   Codex and terminals that use that shortcut. It is a user choice, not automatic
   detection of your target app. macOS always uses **Cmd+V**.
7. Wait for model preparation and **Ready**; the setup window tucks away. If you
   changed settings after connecting, click **Connect** again to apply them.
8. Click inside the destination text field. Leave it focused. Click BOOT once and
   speak. The small bottom overlay appears without requesting keyboard focus.
9. Click BOOT again. After final recognition and polishing,
   the app copies a single-line version and sends your chosen paste shortcut.
10. Review the inserted prompt and submit it yourself.

The ready overlay hides after a few seconds. **Run the same start command again to
reopen Settings**; the selected frontend activates its existing instance instead of
loading a second model. Qt also offers a tray/menu-bar icon where supported.
The overlay's Settings control also reopens it. Expand Settings for Disconnect,
History and Quit. Keep its terminal
open while running this development version.

**After updating the code, quit the old running app first** (Settings → Quit),
then run the start command. Launching it again without quitting only activates the
old process; it does not hot-reload the fixes.

### If insertion is not happening

- Connect with **Insert at cursor when finished** checked, and complete the OS
  permissions above. GNOME may ask again after restarting. If refused or
  unavailable, the app reports Copy mode instead of claiming insertion works.
- Wait until the setup window hides. Click the destination text field **before**
  starting with BOOT, and keep that field focused until the result arrives.
- For terminal apps, use **Settings → Paste shortcut → Ctrl+Shift+V**, then Connect
  to apply it. Browser/editor fields normally use Ctrl+V.
- On GNOME this build uses the permissioned clipboard portal, not a background XWayland
  clipboard handoff. If GNOME's Clipboard portal is unavailable, update the desktop
  portal packages or use Copy. It never falls back to a root input daemon.
- A successful shortcut is not confirmation that the target accepted the text.
  Password fields, application-specific shortcuts or focus changes may prevent it.
  Use Copy and paste manually; automatic retries could duplicate your prompt.

## Three prompt modes — choose deliberately

### Basic cleanup (default)

Fully offline and immediate after STT finalization. Normalizes whitespace/control
characters and spacing before punctuation. **It is not an AI rewrite:** it does not
turn a rambling explanation into a structured task, resolve self-corrections, or
invent missing details. It is the zero-setup fallback, clearly labeled in the UI.

### Ollama — local AI prompt editing

Runs a separate text model through Ollama at **127.0.0.1:11434**. Audio still goes
through Parakeet. Select an already-installed, compatible chat model in Settings
using its exact name. Ollama and its model are **not bundled or installed by this
app**; see [Ollama](https://ollama.com/) and its [chat API](https://docs.ollama.com/api/chat).
With Ollama installed, `ollama list` lists your local model names. Start its local
service as appropriate for your installation before using this mode.

Use a non-cloud model and a local-only Ollama configuration if you need all-local
processing. A loopback URL alone cannot guarantee how an independently configured
service handles data. Running both models also uses more RAM; speed depends on
your hardware/model. Missing models/services produce a clear error, never a hidden
cloud fallback or unexpected model download.

### DeepSeek — cloud text editing

Enter a model ID available to your account, your personal key, and enable the
text-sharing checkbox. **Only the completed transcript is sent to DeepSeek** for
editing. Audio recognition remains local. Internet, provider retention and charges
apply. Settings do not send a validation request or reuse another application's key.
The key and text-sharing consent stay in memory for this app session and are never
written to settings/history or passed as command-line arguments. No automatic retries.

The shared editing prompt asks the AI to preserve intent, negations, technical names,
numbers, paths and constraints; remove redundant speech; honor explicit corrections;
and return a usable English prompt **without answering or executing it**. A simple
request stays simple. This is prompt editing, not a summary or an agent. AI output
can still be wrong: review before submitting.

If polishing fails or returns a truncated response, nothing is automatically pasted.
The original words remain in the overlay/history and can be copied. Choosing a
different mode reconnects the board; stop the recording first.

## Insertion details and limitations

- On GNOME the interface uses GTK 3, with an **XWayland non-focusing overlay**. This
  permits bottom positioning on GNOME Wayland without a GNOME extension or root
  input daemon. GNOME controls stacking; fullscreen applications and other desktop
  environments may handle it differently.
- GNOME input uses the **XDG RemoteDesktop keyboard portal** with its **Clipboard
  portal**, not `xdotool`, `wtype`,
  `ydotool`, screen scraping, a keylogger or accessibility access. The portal is
  named “Remote Desktop” even though this application is local and opens no remote
  control server. The OS may show a keyboard-sharing indicator while it is enabled.
- In the GTK frontend clipboard access is requested before starting the permissioned session. The app
  advertises UTF-8 text, waits for clipboard ownership confirmation, then sends
  the paste shortcut. Transfers are asynchronous and bounded by a timeout, so
  long prompts do not block the UI. It never reads the existing clipboard or
  other applications' text. See the [Clipboard portal contract](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Clipboard.html).
- The paste shortcut reaches **whichever field has focus at insertion time**. Qt
  additionally checks that the destination window/app has not changed since BOOT.
  This is not field-level focus tracking: switching fields inside an app can still
  change the destination. The
  application cannot guarantee that the field is the one you started in. It does
  not read other applications or forcibly restore focus. Keep the destination
  focused; disable automatic insertion and use Copy when that is not appropriate.
- Opening Settings/History, choosing Copy, cancellation, a new recording, interrupted audio or a
  locked GNOME screen prevents pending automatic insertion. A result is not queued
  to paste unexpectedly on unlock. There is no automatic retry of a paste because
  that could duplicate text. A successful shortcut call is not proof the target
  app accepted the clipboard; restricted fields may reject pasting.
- Auto-paste flattens paragraphs to **one line**, strips control characters, and
  adds no trailing newline. This reduces terminal command-execution surprises.
  Nevertheless, choose a prompt/input field—not a shell ready to run commands.
  Never use it to dictate passwords. Selections in the target may be replaced.
- The clipboard is replaced deliberately and left available. Copy preserves the
  prompt's paragraph formatting for manual use. Clipboard managers may retain it;
  the application does not erase/restore an older clipboard behind your back.
  Without portal permission, Copy opens this app's own window first to acquire
  clipboard ownership with focus. Return to your destination and paste manually.
- Qt insertion uses native Windows/Quartz APIs or X11 XTEST, with balanced shortcut
  events and no Enter. Permission denial, unsupported desktops or detected focus/
  lock changes keep the prompt for Copy, never queued for automatic paste on unlock.
  No platform can guarantee that every target field accepts its paste shortcut.
  Do not use password/secure fields. No browser-only inference is implied.

## Responsiveness and audio reliability

```text
Glyph WebSocket → bounded audio queue → persistent Parakeet worker
                                        ↓ partial / final text
GTK/Qt bottom overlay ← latest-only UI updates → optional prompt editor
                                        ↓ completed prompt
                                clipboard + permissioned paste
```

- Model loading/warm-up completes **before connecting to the board**. The opening
  audio is not intentionally trimmed while a recognition stream initializes.
- The GUI event thread never loads or decodes the model. Native recognition runs
  in a separate process; blocking pipe I/O runs off the network event loop.
- Incoming audio is received independently of inference. Already-queued packets
  can be combined for processing without deliberately waiting to fill a batch.
- Weights stay loaded between recordings. No continuous inference while idle.
- Partial text is latest-only, refreshed at most approximately 12 times/second;
  returning to the UI does not animate a backlog of old text.
- New recordings cancel older in-flight prompt edits. Late results cannot paste
  over a newer session. Cancellation never claims to retract text already sent
  to a cloud provider.
- No recording-duration or silence timer. The model's 1.12-second context preset
  is **not** an end-to-end latency promise. CPU load and prompt editing add delay.
- Audio is bounded to 30 seconds pending / 4096 packets. If processing cannot keep
  up, the recording is interrupted visibly rather than silently losing words or
  growing memory forever. Network reconnect uses bounded backoff.
- Text/prompt size is bounded to 48 KB; histories retain the latest 50 entries.
  These are resource limits, not a promise of unlimited recording.

## Storage and privacy

Settings and recent text live only in ignored `GLYPHWHISPER/.state/`, with private
Unix file permissions (Windows uses the containing folder's ACL) and atomic replacement.
Keep the checkout in your own user folder, not a shared/public directory. No permanent audio recordings, analytics,
accounts, public backend, API-key storage, or automatic submission are added.
Use **History → Clear local history** to remove the locally saved text. This cannot
delete provider-side copies or clipboard-manager history. Live partials remain in
memory; an abrupt process/power failure can lose an unfinished recording.

The board uses the existing trusted-LAN, unauthenticated WebSocket protocol. Keep
both devices on your trusted Wi-Fi; do not expose port 8080 to the internet. The
application connects directly to the board, so no Python web server is required.

## Verification

Portable tests (from the project root; on Windows replace the Python path with
`GLYPHWHISPER\.venv\Scripts\python.exe`):

```sh
GLYPHWHISPER/.venv/bin/python -m unittest GLYPHWHISPER.test_core GLYPHWHISPER.test_portable GLYPHWHISPER.test_qt -v
bash GLYPHWHISPER/start.sh --ui qt --doctor
```

Qt tests run offscreen with fake input adapters. CI does not grant Accessibility,
control a real keyboard or connect to your Glyph. **Manual acceptance on each OS**:
approve/deny permission, dictate into a disposable editor, check Unicode/long
prompts, switch targets during processing, lock/unlock, disconnect/reconnect,
quit/relaunch, and verify that nothing is pasted twice or submitted automatically.

From the repository root, using the Python runtime printed by `--doctor`:

```bash
.tools/local-stt-venv/bin/python -m unittest GLYPHWHISPER.test_core -v
dbus-run-session -- python3 -m unittest GLYPHWHISPER.test_desktop -v
python3 -m unittest GLYPHWHISPER.test_ui -v
bash GLYPHWHISPER/start.sh --smoke-test /tmp/glyph-whisper-overlay.png
```

The desktop tests use an **isolated fake portal**, never the user's actual keyboard.
The smoke check opens only our own windows and captures the overlay plus setup
window (`glyph-whisper-overlay-settings.png`). It does not request input permission.

Actual-model test (local files only):

```bash
GLYPHWHISPER_TEST_MODEL=/path/to/extracted/parakeet \
GLYPHWHISPER_TEST_WAV=/path/to/mono-pcm16-speech.wav \
.tools/local-stt-venv/bin/python -m unittest GLYPHWHISPER.test_core.RealModelTests -v
```

See [verification notes](VERIFICATION.md) for what was actually exercised and what
still needs a real Glyph / target-app run. Do not confuse fake-portal success with
confirmed permission or insertion into your own browser/Codex installation.

## Implementation map

- `ui.py`: GTK settings, non-focusing overlay, latest-only updates and insertion policy.
- `qt_ui.py`: portable Qt settings/overlay, QProcess worker transport and insertion policy.
- `native_input.py`: Windows/macOS/X11 adapters and fail-closed focus/lock checks.
- `desktop.py`: permissioned keyboard session, lock check, balanced paste shortcuts.
- `clipboard.py`: write-only portal clipboard ownership and asynchronous UTF-8 transfers.
- `controller.py`: direct WebSocket intake, state transitions, cancellation and reconnect.
- `engine.py`: isolated streaming Parakeet process and disposable warm-up stream.
- `polish.py`: conservative cleanup, Ollama/DeepSeek editing and output validation.
- `protocol.py`: strict protocol-v1 framing and local-address validation.
- `storage.py`: private settings and bounded local text history.
- `launcher.py`, `setup.py`, OS `.sh`/`.cmd`/`.command` entry points: portable startup/install.

Runtime speech code remains independent of Android/web. Installation shares
`installation/` bootstrap/model download helpers, so distribute the complete repo.
Keep this folder named `GLYPHWHISPER`; the launcher uses that package name.

Source follows the parent project's MIT license; NVIDIA's model and sherpa-onnx/
ONNX Runtime retain their own licenses. See [third-party notices](../THIRD_PARTY_NOTICES.md).

API references: [XDG keyboard portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html),
[GTK focus hint](https://docs.gtk.org/gtk3/method.Window.set_accept_focus.html),
[Ollama chat API](https://docs.ollama.com/api/chat),
[DeepSeek chat API](https://api-docs.deepseek.com/api/create-chat-completion/).
Portable API references: [Qt for Python](https://doc.qt.io/qtforpython-6/gettingstarted.html),
[Windows SendInput restrictions](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput),
[macOS Accessibility permission](https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions).
