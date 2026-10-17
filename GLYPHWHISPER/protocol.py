"""Glyph protocol v1; no dependency on the old web or Android application."""
import ipaddress
import json
import re


class ProtocolError(ValueError):
    pass


def endpoint(address, *, allow_loopback=False):
    match = re.fullmatch(r"(\d{1,3}(?:\.\d{1,3}){3})(?::([1-9]\d{0,4}))?", address.strip())
    if not match:
        raise ProtocolError("Enter the board's IPv4 address, optionally :8080. No http:// prefix.")
    try:
        host = ipaddress.IPv4Address(match[1])
    except ValueError:
        raise ProtocolError("Invalid board IP address.") from None
    networks = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")
    if not any(host in ipaddress.ip_network(n) for n in networks) and not (allow_loopback and host.is_loopback):
        raise ProtocolError("Use the Glyph's private local-network IP, not a public address.")
    port = int(match[2] or 8080)
    if port > 65535:
        raise ProtocolError("Invalid port.")
    return f"ws://{host}:{port}/audio"


class Protocol:
    def __init__(self):
        self.active = None

    def stop_command(self):
        if self.active and self.active["remote"]:
            return "STOP " + self.active["id"]
        return None

    def accept(self, data):
        if isinstance(data, bytes):
            if not self.active:
                raise ProtocolError("Audio arrived before recording start.")
            if not 2 <= len(data) <= 16384 or len(data) % 2:
                raise ProtocolError("Malformed PCM16 audio packet.")
            self.active["bytes"] += len(data)
            return {"kind": "audio", "id": self.active["id"], "pcm": data}
        if len(data) > 2048:
            raise ProtocolError("Oversized control message.")
        try:
            value = json.loads(data)
        except (ValueError, TypeError):
            raise ProtocolError("Malformed recording control message.") from None
        if not isinstance(value, dict):
            raise ProtocolError("Expected a control object.")
        if value.get("type") == "start":
            if self.active:
                raise ProtocolError("Overlapping recording starts.")
            sid, rate = value.get("id"), value.get("sampleRate")
            if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", sid):
                raise ProtocolError("Invalid recording ID.")
            if (type(value.get("version")) is not int or value["version"] != 1
                    or type(value.get("channels")) is not int or value["channels"] != 1
                    or value.get("encoding") != "pcm_s16le"
                    or type(rate) is not int or rate not in (8000, 16000, 32000, 44100, 48000)):
                raise ProtocolError("Expected protocol v1, mono PCM16 at a supported sample rate.")
            self.active = {"id": sid, "rate": rate, "bytes": 0, "remote": value.get("control") == "stop-v1"}
            return {"kind": "start", **self.active}
        if value.get("type") == "end":
            if not self.active or value.get("id") != self.active["id"]:
                raise ProtocolError("Recording end does not match its start.")
            if type(value.get("bytes")) is not int or value["bytes"] != self.active["bytes"]:
                raise ProtocolError("Audio byte count mismatch; recording is incomplete.")
            event = {"kind": "end", **self.active}
            self.active = None
            return event
        raise ProtocolError("Unknown recording control message.")
