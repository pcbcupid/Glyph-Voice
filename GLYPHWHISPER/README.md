# Glyph Whisper

A separate **Fedora GNOME desktop** application for your existing GLYPH C6 microphone.
Focus a prompt box, click BOOT, speak while thinking, click BOOT again, and insert a
clean prompt at the cursor. **It never presses Enter or submits the prompt.**

The compact overlay has only your words, status, Copy and Settings. Recording is
controlled by the board's BOOT button; there are no on-screen Start/Stop controls.
Source folder and Python package: **`GLYPHWHISPER/`** (uppercase). This is one of
the repository's [three projects](../README.md#choose-your-project); it is not the
Android app or the browser/server UI.

The previous `voicingtheAI/` folder has been renamed. Use the new commands below;
saved settings/history move with the folder. The internal desktop application ID
stays stable to prevent two receivers running through old and new launchers.
Quit any old running instance before launching this renamed package. If you had a
private virtual environment inside the old folder, recreate it with the installer
at the new path; Python virtual environments are not generally relocatable. Shared
project runtimes and models outside this folder do not need moving or reinstalling.

The original Android app, React web app, server, firmware and installers are unchanged.
This directory is a new desktop product, not a replacement web build. No new firmware
is needed: use the current Wi-Fi/manual-IP firmware and your existing microphone.

## Start on this computer

From the repository root:

```bash
bash GLYPHWHISPER/start.sh
```

The launcher detects and **reuses** your existing Parakeet files and Python speech
environment without changing either. It uses Fedora's GTK bindings for the interface.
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
   Fedora's keyboard-control/clipboard permission prompt. It requests neither screen
   capture nor pointer control. Permission lasts for this app session; Fedora may
   prompt again. If denied, Copy remains available and **Enable insertion** lets
   you retry. The settings window stays open while permission is pending.
6. Under **Settings → Paste shortcut**, choose **Ctrl+V** for browsers/editors,
   or **Ctrl+Shift+V** for terminal-hosted
   Codex and terminals that use that shortcut. It is a user choice, not automatic
   detection of your target app.
7. Wait for model preparation and **Ready**; the setup window tucks away. If you
   changed settings after connecting, click **Connect** again to apply them.
8. Click inside the destination text field. Leave it focused. Click BOOT once and
   speak. The small bottom overlay appears without requesting keyboard focus.
9. Click BOOT again. After final recognition and polishing,
   the app copies a single-line version and sends your chosen paste shortcut.
10. Review the inserted prompt and submit it yourself.

The ready overlay hides after a few seconds. **Run the same start command again to
reopen Settings**; Gtk.Application activates the existing instance instead of loading
a second model. The small gear icon also reopens it. Expand Settings for Disconnect,
History and Quit. Keep its terminal
open while running this development version.

**After updating the code, quit the old running app first** (Settings → Quit),
then run the start command. Launching it again without quitting only activates the
old process; it does not hot-reload the fixes.

### If insertion is not happening

- Connect with **Insert at cursor when finished** checked, and approve the Fedora
  prompt. Permission is needed again after restarting the app. If refused or
  unavailable, the app reports Copy mode instead of claiming insertion works.
- Wait until the setup window hides. Click the destination text field **before**
  starting with BOOT, and keep that field focused until the result arrives.
- For terminal apps, use **Settings → Paste shortcut → Ctrl+Shift+V**, then Connect
  to apply it. Browser/editor fields normally use Ctrl+V.
- This build uses the permissioned clipboard portal, not a background XWayland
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

## New Fedora installation

```bash
bash GLYPHWHISPER/install.sh
bash GLYPHWHISPER/start.sh --doctor
bash GLYPHWHISPER/start.sh
```

The installer reuses an existing compatible project speech environment, or creates
only `GLYPHWHISPER/.venv` and installs the pinned speech packages. First-time package
installation needs internet. It does not modify the Android/web environments and
does not install Arduino, Node or another speech model.

If Fedora desktop packages are missing, the script prints this explicit command:

```bash
sudo dnf install python3-gobject gtk3 xorg-x11-server-Xwayland xdg-desktop-portal-gnome
```

The GUI uses system `/usr/bin/python3` for Fedora's PyGObject; inference uses the
isolated Python runtime. `GLYPHWHISPER_PYTHON=/path/to/venv/bin/python` can select a
compatible speech environment (`VOICING_AI_PYTHON` remains a legacy alias).
Do not start the application with sudo.

The default model is **Parakeet Unified English 0.6B, INT8 streaming 1120ms**,
not the offline export, TDT model, Whisper/GGUF or an arbitrary Hugging Face folder.
The main project's installer can obtain it; see [model documentation](../docs/MODEL.md).
No model weights are added to Git by this new app.

## Fedora / Wayland details and limitations

- The interface uses native GTK 3, with an **XWayland non-focusing overlay**. This
  permits bottom positioning on GNOME Wayland without a GNOME extension or root
  input daemon. GNOME controls stacking; fullscreen applications and other desktop
  environments may handle it differently.
- Input uses Fedora's **XDG RemoteDesktop keyboard portal** with its **Clipboard
  portal**, not `xdotool`, `wtype`,
  `ydotool`, screen scraping, a keylogger or accessibility access. The portal is
  named “Remote Desktop” even though this application is local and opens no remote
  control server. The OS may show a keyboard-sharing indicator while it is enabled.
- Clipboard access is requested before starting the permissioned session. The app
  advertises UTF-8 text, waits for clipboard ownership confirmation, then sends
  the paste shortcut. Transfers are asynchronous and bounded by a timeout, so
  long prompts do not block the UI. It never reads the existing clipboard or
  other applications' text. See the [Clipboard portal contract](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Clipboard.html).
- The paste shortcut reaches **whichever field has focus at insertion time**. The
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
- The app is Fedora GNOME-first, not a portable Windows/macOS app or a guarantee
  of typing into every application. No native browser-only inference is implied.

## Responsiveness and audio reliability

```text
Glyph WebSocket → bounded audio queue → persistent Parakeet worker
                                        ↓ partial / final text
GTK bottom overlay ← latest-only UI updates → optional prompt editor
                                        ↓ completed prompt
                                clipboard + permissioned paste
```

- Model loading/warm-up completes **before connecting to the board**. The opening
  audio is not intentionally trimmed while a recognition stream initializes.
- The GTK event thread never loads or decodes the model. Native recognition runs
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
file permissions and atomic replacement. No permanent audio recordings, analytics,
accounts, public backend, API-key storage, or automatic submission are added.
Use **History → Clear local history** to remove the locally saved text. This cannot
delete provider-side copies or clipboard-manager history. Live partials remain in
memory; an abrupt process/power failure can lose an unfinished recording.

The board uses the existing trusted-LAN, unauthenticated WebSocket protocol. Keep
both devices on your trusted Wi-Fi; do not expose port 8080 to the internet. The
application connects directly to the board, so no Python web server is required.

## Verification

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
- `desktop.py`: permissioned keyboard session, lock check, balanced paste shortcuts.
- `clipboard.py`: write-only portal clipboard ownership and asynchronous UTF-8 transfers.
- `controller.py`: direct WebSocket intake, state transitions, cancellation and reconnect.
- `engine.py`: isolated streaming Parakeet process and disposable warm-up stream.
- `polish.py`: conservative cleanup, Ollama/DeepSeek editing and output validation.
- `protocol.py`: strict protocol-v1 framing and local-address validation.
- `storage.py`: private settings and bounded local text history.
- `launcher.py`, `start.sh`, `install.sh`: Fedora startup and environment setup.

No shared source imports from the original Android/web implementation are required.
Keep this folder named `GLYPHWHISPER` when moving it; its launcher uses that package
name. A separate compatible speech environment and model files must remain available.

Source follows the parent project's MIT license; NVIDIA's model and sherpa-onnx/
ONNX Runtime retain their own licenses. See [third-party notices](../THIRD_PARTY_NOTICES.md).

API references: [XDG keyboard portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html),
[GTK focus hint](https://docs.gtk.org/gtk3/method.Window.set_accept_focus.html),
[Ollama chat API](https://docs.ollama.com/api/chat),
[DeepSeek chat API](https://api-docs.deepseek.com/api/create-chat-completion/).
