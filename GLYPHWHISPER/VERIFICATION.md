# Verification

## 2026-10-17 — portable desktop frontends and installers

Implemented Windows/macOS/Linux launchers, a Qt frontend with native Windows,
macOS and X11 insertion adapters, and a portable bounded stdin transport for the
speech controller. GNOME still selects its existing GTK/portal frontend by default.
The Windows worker no longer imports Unix-only `resource` unconditionally.

Verified **on Fedora**, not on Windows/macOS hardware:

- Combined core/portable/Qt/installer suite: **79 discovered, 77 passed, 2 skipped**
  (OS-native Windows/Mac API import test and optional real-model test).
- Existing isolated GTK portal/UI suite: **17 passed**. No real desktop permission,
  clipboard ownership, key events or cross-app insertion was exercised.
- Separate **actual Parakeet fixture + silence test passed** in the new desktop
  environment: load/warm-up 6.65 s; 11.00 s audio → final 22-word prompt in 12.45 s.
  This is one local CPU measurement, not a latency guarantee for other computers.
- `bash GLYPHWHISPER/install.sh --skip-model` passed using the existing managed
  Python bootstrap and the new private `.venv`. Existing models were detected;
  no model was downloaded, no settings/history changed, and no web build ran.
- Both `--doctor` frontends passed. Qt rendered its own offscreen overlay/settings
  preview, with no-focus flag set and advanced settings collapsed. The CLI smoke
  test also verifies clean shutdown (it caught and fixed a close-to-hide/quit bug).
- Worker shutdown is also tested with the GUI's stdin pipe still open; a raw,
  bounded reader avoids holding Python's buffered-input lock during process exit.
- Python compilation (excluding installed vendor templates), shell syntax,
  whitespace checks and 93 local documentation links passed.
- Some sandbox thread/event-loop checks stalled; the unrestricted mock/offscreen
  runs above passed. Stalled test-only processes were explicitly stopped.

Native Windows `SendInput` signatures/structure sizing and balanced shortcuts,
macOS Cmd+V/permission/lock policy, stale results, settings/focus changes,
copy-only mode, interrupted streams and real worker pipe startup/shutdown have
automated coverage. Native keyboard APIs are mocked on this Linux machine.

The new GitHub Actions matrix targets Linux, Windows, Apple Silicon macOS and
Intel macOS; **those jobs have not run for this unpushed change**. Native install,
Accessibility/Windows permissions, real lock screens, target-app paste and real
Glyph streaming must still be checked on each target OS. Other Wayland desktops
are Copy-only in Qt; an unsupported portal is not bypassed. No signed EXE/DMG,
mobile keyboard, firmware flash, cloud request or external deployment was made.

## 2026-10-17 — folder/package rename and project guides

- Renamed the directory and Python package to **`GLYPHWHISPER`**, including worker
  launch commands, imports, test patch targets and documentation. The start command
  is now `bash GLYPHWHISPER/start.sh`. The desktop application ID remains unchanged.
- Settings/history moved with the directory; inode, size and private permissions
  matched before/after the rename. No model, key or history data was deleted.
- The renamed launcher `--doctor` resolves the existing speech runtime/model.
  A `GLYPHWHISPER.controller` subprocess starts and exits on `quit` without loading
  inference or connecting to hardware. Python compilation and shell syntax pass.
- **30 core + 11 fake-portal + 6 UI-policy tests passed** using the renamed package;
  the optional actual-model test was skipped. No live recording, permission grant
  or cross-app input was performed for this rename.
  A repeated core run stalled in the execution sandbox; the unrestricted rerun
  passed and the stalled duplicate was stopped.
- The root README now separates Android, web and desktop setup with same-page
  navigation, a folder map and model-delivery instructions. Related guides point
  to current r14 firmware and mark older r11 portal setup as historical.
  All 147 local documentation links across the 15 updated guides resolved.

## 2026-10-16 — Glyph Whisper UI and insertion

- Renamed visible branding to **Glyph Whisper**, with existing package/app ID and
  saved configuration retained. Main setup is collapsed by default; the overlay
  has only Copy and Settings, no Start/Stop/Cancel buttons.
- **30 core tests passed; 1 actual-model test skipped**. No audio transport,
  inference, firmware, Android, or web code changed in this update.
- **11 isolated portal tests passed**: keyboard/clipboard permission order and
  denial, clipboard ownership before shortcut, UTF-8 transfer larger than a pipe
  buffer, failed ownership, locked desktop, cancelled pending insertion, balanced
  key releases, and no automatic retry/Enter. These use a fake portal on a private
  D-Bus, not the user's real keyboard or clipboard.
- **6 UI-policy tests passed**: connect requests permission when auto-insert is
  selected; permission completion precedes hiding setup; partials never insert;
  one attempt per result; single-line sanitization; reopening settings invalidates
  queued insertion even if the window is closed again.
- Real GNOME portal interfaces inspected **read-only**: Clipboard v1 is available.
  No real permission grant was made as part of that inspection.
- GTK preview captured only this app's own windows. Overlay **422 × 126**;
  title **Glyph Whisper**, settings collapsed, controls **Copy text / Settings**,
  `accept_focus=false`, `focus_on_map=false`. In the final preview the app's own
  settings window remained active with the overlay visible. This is not proof of
  successful focus preservation/insertion into a different application.
- Python compilation, launcher `--doctor`, and the core test suite passed using
  existing runtimes; nothing was installed or downloaded.

Still required: quit the old process, launch this build, approve Fedora's real
keyboard/clipboard prompt, and test BOOT → speech → BOOT into a disposable browser
text field and terminal prompt (with the matching shortcut). Fake-service tests
do **not** establish that a particular target application accepts the paste.
No real audio recording, cloud call, or cross-app text insertion was performed
during this update.

## Historical checks — 2026-10-14

Host: Fedora Linux 44, GNOME Wayland. The existing original app/firmware code was
not edited. Tests exercise only the new `GLYPHWHISPER` directory and read existing
local model/fixture assets.

## Completed

- **30 core checks passed** (31 discovered, with the actual-model test skipped in
  the normal suite). Protocol validation, private-IP restrictions, exact byte counts,
  missing opening audio regression, stop acknowledgments, interrupted recordings,
  no silence/duration cutoff, bounded backlog, no late output after cancellation or
  a new session, isolated IPC responsiveness, privacy-filtered settings, bounded
  history, mock provider errors/redirects/truncation, and actual loopback WebSocket
  reception/remote STOP/final prompt flow are covered.
- **5 desktop checks passed** on an isolated `dbus-run-session` fake portal:
  keyboard-only request, permission denial, GNOME locked-screen refusal,
  Ctrl+V/Ctrl+Shift+V sequences with no Enter, key releases and no paste retry after
  an ambiguous failure. No real keyboard events were generated.
- **Actual Parakeet test passed separately** using the installed streaming INT8
  model and `.tools/fixtures/speech.wav`. Final run: load/warm-up **5.77 s**;
  **11.00 s of speech → a 22-word final prompt in 11.40 s**, including the new
  controller's already-queued-packet coalescing. A separate silence recording
  returned no prompt. This uses basic cleanup, not a paid AI service.
- **Real GTK rendering checked** on the user's desktop. Overlay **540 × 170**,
  positioned near the bottom of the primary monitor; `accept_focus=false`,
  `focus_on_map=false`; our test input window remained active while the overlay
  was visible. Captured only the app's own overlay to `/tmp/voicing-ai-overlay.png`.
- `start.sh --doctor`, installer reuse path, Python compilation and shell syntax
  passed. Existing speech dependencies and model were reused, not reinstalled.
- Fedora's real portal was inspected read-only: RemoteDesktop v2, keyboard support.
  No screen capture, keylogging, real provider calls or actual paste into another
  application was performed during these checks.

Sandbox restrictions stalled some Python thread/process tests and prevented a
private D-Bus socket. Those runs were stopped and successfully rerun unrestricted;
the successful results above are from those reruns. The app itself is launched
normally from the desktop, not inside that testing sandbox.

## CPU-thread experiment

Same 11-second file, sequential 40 ms input packets, CPU-only. These are local
one-file measurements, not universal performance claims or quality benchmarks.

| Threads | Load + warm-up | Decode + finalization | Realtime factor |
| --- | --- | --- | --- |
| 1 | 10.14 s | 29.96 s | 2.72 |
| 2 | 6.80 s | 17.65 s | 1.60 |
| 4 | 5.87 s | 12.05 s | 1.10 |
| 8 | 6.78 s | 14.48 s | 1.32 |

Four threads remain the default. The coalesced controller run above was slightly
faster, but this laptop **does not have comfortable realtime headroom** with this
Parakeet export. Long dictations can accumulate delay; the bounded-backlog guard
still applies. Model preparation happens before Ready, never by discarding opening
words. The native UI/network are isolated from inference, but isolation does not
make the model computation free. A faster host or a separately evaluated faster
streaming model would be the next performance improvement; no model was silently
switched in this implementation.

## Still needs a hands-on check

1. Current physical Glyph + microphone: real Wi-Fi, BOOT start/stop and opening words.
2. Approve the actual Fedora keyboard portal, focus a disposable editor, and verify
   a single insertion with no Enter. Then test your browser, editor and terminal
   Codex with the correct shortcut. Restricted fields can reject clipboard pastes.
3. A real Ollama model or DeepSeek account: no local text LLM was installed and no
   API key was supplied. HTTP adapters were tested with a local mock, not billed
   requests. Check editing fidelity, negations, technical terms and latency.
4. Cancel during polishing, unplug the board, open Settings mid-session, and lock
   the screen. No incomplete or late prompt should auto-insert; inspect saved text.
5. Longer dictation/thermal behavior, multiple monitors, fullscreen applications,
   and clipboard managers on the target laptop.

Do not claim that every application accepts insertion, that inference is always
faster than realtime, or that the mock portal proves a real OS permission grant.
