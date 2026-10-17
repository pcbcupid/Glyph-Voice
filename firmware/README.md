# GLYPH C6 voice firmware — transport-r14 / direct Wi-Fi

Shared firmware for [all three projects](../README.md#choose-your-project):
GLYPH VOICE Android, GLYPH VOICE web, and GLYPH WHISPER desktop, using manual IP
connection. Only one receiver can connect to the board at a time.
The board joins one configured 2.4 GHz Wi-Fi network immediately on startup.
There is **no setup hotspot, web portal, countdown, naming/password wizard,
Bluetooth or automatic discovery**. Copy the recording IP from USB serial into
the app. The old r11 workshop setup instructions do not apply to this build.

This restores the original **C6 pins, I2S driver, 12 DMA buffers and 128-slot
audio queue**, keeping the newer direct Wi-Fi connection and startup diagnostics.
It is not an exact r11 rollback: the setup portal stays disabled. C3-only pin,
buffer and ISR-counter changes have been removed. Android, web and desktop app
code and the audio protocol are unchanged.

This local build uses the requested `v60` hotspot. The password is in the
Git-ignored `glyph_voice/secrets.h`, not tracked source or serial logs. Credentials
are embedded in the compiled firmware: **do not publish/share this private binary**
or upload it as a public release. Changing networks requires editing that private
header and rebuilding/flashing. Existing NVS setup records are ignored, not erased.

- [Kit wiring and hardware operation](../kit/HARDWARE.md)
- [Download, flashing and first-use setup](../kit/FIRMWARE.md)
- [Manual connection](../kit/CONNECTION.md)
- [Audio protocol](../docs/PROTOCOL.md)

Browser flashing is still possible using the
[browser flash + Serial Monitor guide](../kit/FIRMWARE.md#browser-only-flash-and-serial-monitor-no-arduino-ide),
but skip its old hotspot-configuration steps. Only distribute a binary built with
credentials intended to be shared with those recipients.

## Build

For a fresh source checkout, copy `glyph_voice/secrets.example.h` to
`glyph_voice/secrets.h` and set `Credentials::SSID` and `Credentials::PASSWORD`.
Use the exact case-sensitive network name and an 8–63 byte WPA2 password. The
private header is already configured in this local workspace. Missing credentials
cause a build error rather than falling back to an old saved network or a portal.

Use **Arduino ESP32 3.3.10**, **WebSockets by Markus Sattler 2.7.2**, board
**Pcbcupid GLYPH C6**, **USB CDC On Boot enabled**, and **No OTA (2MB APP/2MB SPIFFS)**.
The GPIO16/17 microphone wiring conflicts with UART0, so keep USB CDC enabled.

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32@3.3.10 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli lib install 'WebSockets@2.7.2'
arduino-cli compile --fqbn esp32:esp32:Pcbcupid_GLYPH_C6:CDCOnBoot=cdc,PartitionScheme=no_ota --build-path .tools/firmware-c6-restored firmware/glyph_voice
```

For Arduino IDE, open `glyph_voice/glyph_voice.ino` with all sibling headers/source
files. Select those same settings. Keep your private `secrets.h` beside the sketch.

### Restored C6 wiring

This source targets **Pcbcupid GLYPH C6 only** and rejects other chip targets.
These numbers are GPIO numbers, not physical header positions. Disconnect power
before changing wiring; the temporary C3 connections must not be reused on C6.

| Connection | GLYPH C6 |
| --- | --- |
| Mic L/R (driven LOW for left channel) | GPIO16 |
| Mic WS | GPIO17 |
| Mic SD | GPIO23 |
| Mic SCK | GPIO22 |
| BOOT (active-low) | GPIO9 |
| Wi-Fi status LED | GPIO14 |

The LED polarity still assumes **active-high**. If your LED operates in reverse,
set `STATUS_LED_ACTIVE_HIGH` to `false` in `glyph_voice/config.h`.
The serial boot banner and `STATUS` command print the selected chip and pin map.

Keep **USB CDC On Boot → Enabled**: GPIO16/17 are used by the microphone, so do
not start UART0/Serial0 on them. Never flash the C6 binary onto a C3. Compilation
alone does not verify live audio, LED polarity or runtime heap on your hardware.

### If Arduino reports “Sketch too big” / maximum 1310720 bytes

That limit is the board's default **1.25 MiB application partition**, not its
total 4 MB flash. Older Wi-Fi + BLE builds exceeded that limit. Continue using the
**No OTA (2MB APP/2MB SPIFFS)** layout specified above for this Wi-Fi-only build;
there is no need to change partitions or erase saved settings when upgrading.

In Arduino IDE, select **Tools → Partition Scheme → No OTA (2MB APP/2MB SPIFFS)**,
keep **Flash Size → 4MB (32Mb)** and **USB CDC On Boot → Enabled**, then rebuild
and upload normally over USB. The reported program maximum should become
**2097152 bytes**. Do not select the similarly named
**No OTA (1MB APP/3MB SPIFFS)** option.

This changes flash allocation, not audio quality or RAM buffers.
Firmware does not implement OTA updates, so no existing update feature
is lost. Use a normal Arduino USB upload to install the matching partition table;
an app-only binary cannot update an old partition layout. Keep **Erase All Flash
Before Sketch Upload** disabled to avoid unnecessarily clearing saved Wi-Fi and
other NVS data. Back up any filesystem data before changing partitions.

The build produces `glyph_voice.ino.merged.bin` (complete image, flash at 0x0),
`glyph_voice.ino.bin` (app only, at 0x10000 with matching partitions), bootloader
and partition files. Release names and flashing commands are in the Kit guide.
Prefer a normal Arduino USB upload for upgrades that should preserve saved Wi-Fi.
A full merged image can overwrite NVS with padding even without a separate erase
command. This direct-Wi-Fi build reconnects using its compiled credentials, but
other NVS data can still be lost; prefer a normal upload for an upgrade.

## Operation

- Enable the configured phone hotspot (`v60` in this private build) in
  **2.4 GHz / WPA2 compatibility mode**, then power on the board with BOOT released.
  No setup button sequence or serial input is required.
- Open USB Serial Monitor at **115200**. When connected, find
  `[ready] ANDROID / WEB: Connect Glyph -> enter <IP>:8080`.
  Connect the computer to the same hotspot; on the hotspot-hosting phone, use the
  board IP directly. Open one app and enter that address. Wait for the model and
  connection to be ready, then click BOOT to speak.
- If the hotspot is off or out of range, the board keeps retrying asynchronously
  (automatic reconnect plus a 15-second retry). It does not shut down or open a
  different network. After an interrupted recording, reconnect the app and click
  BOOT again; recordings do not silently resume after a network loss.
- BOOT has no setup/long-hold action in this build. Holding GPIO9 low across
  power/reset can still enter the chip's ROM flashing bootloader.
- BOOT GPIO9 is debounced click-to-toggle: click once to start, once to stop.
- The phone can issue `STOP <recording-id>`; only a matching active ID stops capture.
- Native I2S captures 48 kHz, 24-bit left-channel samples in 32-bit stereo slots.
  A 97-tap low-pass filter decimates to 16 kHz PCM16, with 2× saturating digital gain.
- Audio sends as 1280-byte / 40 ms messages over `ws://<board>:8080/audio`. Final
  partial packets precede the end frame and exact 64-bit byte count.
- C6 uses twelve 10 ms DMA blocks and 128 output packets. These provide bounded
  buffering. Genuine
  sample loss, queue overflow or socket write failure interrupts instead of silently
  reporting incomplete audio as complete. No recording duration cutoff is imposed.
- Capture and network tasks are separate. Network writes do not run in the capture
  task or ISR. USB diagnostics are nonblocking and contain no audio or transcript.
  During recording, `[stream] still sending` reports audio/byte totals, queue depth,
  worst send time, RSSI and heap every 30 seconds. A normal stop prints whether it
  came from BOOT or the app's STOP command. Keep these lines and any `[fault]` /
  `[network]` lines when diagnosing a stalled transcription.
- On Wi-Fi reconnect, the WebSocket server restarts and prints the current recording
  IP. Update the manually entered app address if DHCP changed it. The stable board
  label is its station MAC without separators; no discovery traffic is sent.
- Startup reports planned buffer bytes and the largest free internal RAM block,
  then `[audio] Capture initialized; ready for app connection` on success. A startup
  failure retains its stage/error and repeats it on `STATUS` or late USB attachment.
  A queue-allocation failure happens before I2S initialization; it does not prove
  a defective microphone. Total free heap is not the largest available allocation.
- Serial is a bounded, nonblocking command console: **HELP** or **STATUS** + Enter
  (CR/LF/CRLF). On USB attachment, idle state is printed again. Input is not echoed;
  `WIFI SETUP` is no longer accepted. USB output drops rather than blocking audio.
- Legacy setup headers/tests remain in the repository for reference but are not
  included in this firmware. No HTTP/DNS setup server or Preferences store is started.
- **Wi-Fi LED (active-high; GPIO14):** blinks 400 ms on/off without a router Wi-Fi IP;
  stays on once connected with an IP. It is not an app/model-ready or recording
  indicator. Polarity is configurable. No delays or extra capture-task work.

Wi-Fi sleep is disabled. One app client is supported. There is no remote-start,
OTA, SD audio storage, or speech model on the board. See `config.h` for pin and buffer
constants and [Hardware](../kit/HARDWARE.md) for microphone assumptions.

### Network-stall tolerance (not an unlimited outage buffer)

Restored C6 buffer sizes:

| Buffer | GLYPH C6 |
| --- | --- |
| Network queue slots | 128 |
| Queue packet storage (plus FreeRTOS bookkeeping) | 167,424 bytes |
| Network headroom, reserving two control slots | 5,040 ms |
| I2S DMA sample storage (plus driver bookkeeping) | 46,080 bytes / 120 ms |

This is **not a recording-duration limit or an added delay**. Audio is sent immediately, and recording
continues until BOOT/app STOP unless a real transport/capture error occurs. Long
stalls are reported instead of silently dropping audio or falsely claiming success.

Historical C6 `maxSend=4104 ms` exceeds the previous 64 × 40 ms queue's 2560 ms
capacity. `sessionDmaOverruns=0` and `maxCaptureGap=11 ms` show capture kept up;
the sender was blocked. Good `RSSI=-39` does not prove reliable delivery or identify
whether the router, receiver scheduling, TCP retransmission or application caused
the pause. Earlier 1402 ms stalls exceeded the original 48 × 20 ms queue too.

The C6 retains transport-r10's 128 × 40 ms slots: 5120 ms total capacity,
about 5040 ms with two control slots reserved. This covers the reported 4104 ms
pause if existing backlog is small. It drains up to eight
packets per loop after the link recovers. This is headroom, **not a playback delay**:
each packet sends as soon as available; it does not wait for the queue to fill.
PCM remains mono 16 kHz / 16-bit, with no compression or speech samples dropped.

The C6 queue consumes 167,424 bytes (~164 KiB) of dynamically allocated RAM, 83,712
bytes more than r9 (not included in Arduino's static-RAM summary). The reported
155,088-byte previous minimum heap suggests ~71 KB remaining with this increase,
but that is an estimate, not a measured r10 hardware minimum. Check `[memory]` and
`[fault]` logs on your board. `sessionDmaOverruns` now distinguishes overruns during
this recording from the lifetime `dmaOverruns` total. A prolonged stall or link
slower than the 32 KB/s PCM rate can still overflow; the app reports interruption
instead of silently losing words. This change is compiled and queue-budget-tested,
but needs a real-board test on the affected network.

Successful sends taking at least 200 ms produce rate-limited `[network] Slow send`
diagnostics (elapsed time, queue backlog, RSSI and heap). `[stats]` counts them.
If they recur, keep the web tab/computer awake, check competing traffic and compare
another trusted router/hotspot. Update/restart the Python server too: its model
IPC now runs off the network event loop. This removes a blocking risk, not proof
that IPC caused this board's stall. No sample dropping or forced recording timeout
is used to make a failing connection look successful.

## Host checks

```sh
c++ -std=c++17 -Wall -Wextra -Werror -DCONFIG_IDF_TARGET_ESP32C6=1 firmware/tests/BoardPinsTest.cpp -o /tmp/glyph-c6-pins-test
/tmp/glyph-c6-pins-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/PcmDecimatorTest.cpp -o /tmp/glyph-decimator-test
/tmp/glyph-decimator-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/StopCommandTest.cpp -o /tmp/glyph-stop-test
/tmp/glyph-stop-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/BootSetupWindowTest.cpp -o /tmp/glyph-boot-window-test
/tmp/glyph-boot-window-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/AudioQueueBudgetTest.cpp -o /tmp/glyph-queue-test
/tmp/glyph-queue-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/SerialCommandsTest.cpp -o /tmp/glyph-serial-test
/tmp/glyph-serial-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/WifiCredentialsTest.cpp -o /tmp/glyph-wifi-credentials-test
/tmp/glyph-wifi-credentials-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/HotspotProfileTest.cpp -o /tmp/glyph-hotspot-test
/tmp/glyph-hotspot-test
c++ -std=c++17 -Wall -Wextra -Werror firmware/tests/StatusLedTest.cpp -o /tmp/glyph-led-test
/tmp/glyph-led-test
```

Compilation and host checks do not establish microphone electrical compatibility,
hotspot routing or real-time performance. This build has not been flashed or
radio-tested here; use the [physical checks](../docs/TESTING.md) before deployment.

Before using the new firmware on hardware, verify:

1. Power on with the target hotspot enabled: no countdown or setup prompts;
   the board joins it and prints its recording IP. `[pins]` matches the wiring.
   C6 banner must show **transport-r14**, **128-slot queue**, and successful capture
   initialization; `[memory]` should show `queuePayload=167424` and `DMA-samples=46080`.
2. Start with the hotspot off, then enable it: the board retries and joins without
   a reset. No `GLYPH-Setup` network should appear.
3. Connect one app, click BOOT, speak, then stop with BOOT or the app STOP command.
   Confirm real speech appears. Compilation alone does not establish that the mic works.
4. Switch off the hotspot during recording: interruption is reported, LED blinks,
   and Wi-Fi reconnects when it returns. Reconnect the app and start a new recording.
5. `HELP` / `STATUS` recover instructions/IP without a reboot. `WIFI SETUP` is rejected.
6. LED GPIO14 blinks before IP and stays on after IP. Verify
   polarity physically. Record for several minutes and retain any `[fault]` logs.

This restores the C6 hardware configuration; it does not establish that all
network stalls are fixed. Audio sampling and WebSocket protocol are unchanged.
