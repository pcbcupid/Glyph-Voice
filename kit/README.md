# GLYPH VOICE Kit

Build a button-operated speech-to-text kit using a GLYPH C6, an I2S microphone,
and your Android phone, **React web app**, or **Glyph Whisper desktop tool**.
The board captures sound; the phone/computer transcribes it locally
or, if you explicitly configure it, sends audio to your cloud speech provider.

[Choose among the three projects](../README.md#choose-your-project):
[Android app](../README.md#glyph-voice-app) · [Web app](../README.md#glyph-voice-web)
· [Glyph Whisper](../README.md#glyph-whisper). Whisper's speech path is local-only;
its optional AI prompt editor shares text, not audio.

![GLYPH VOICE wiring](../hardware/glyph-voice-wiring.svg)

1. [Hardware: parts, wiring and how audio travels](HARDWARE.md)
2. [Firmware: download, flash and configure Wi-Fi](FIRMWARE.md)
3. [App: install, transcribe, choose local/cloud and summarize](APP.md)
4. [Connection: manual IP and troubleshooting](CONNECTION.md)
5. [Photos folder](photos/README.md) — reserved for photos to be added by the maintainer.
6. [Workshop walkthrough: Android and web](../docs/WORKSHOP.md)
7. [Web installers: Windows, Linux, macOS](../installation/README.md)
8. [Glyph Whisper: Windows/macOS/Linux desktop dictation and insertion](../GLYPHWHISPER/README.md)

Current source firmware **r14** joins the network compiled into its private
`secrets.h`. It has no setup portal or countdown. Follow the
[current C6 firmware instructions](../firmware/README.md). The older **r11**
workshop guides below retain serial naming/hotspot setup for that historical image.

Use the instructor's current build, or a matching APK/firmware from [Releases](https://github.com/pcbcupid/Glyph-Voice/releases).
Published releases may differ from current source; verify the banner/release notes.
Do not distribute private r14 binaries containing personal Wi-Fi credentials.
Use the release's SHA256SUMS to check downloaded files. This kit does not use the
phone's microphone, an SD card, or a cloud account in local mode.
