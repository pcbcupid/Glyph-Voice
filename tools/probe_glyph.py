#!/usr/bin/env python3
"""Receive one Glyph recording without STT, storing audio only in transient RAM.

Run with the project's local-STT Python; disconnect other Glyph clients first.
No recording or transcript is saved. Prints only transport/level measurements.
"""
import argparse
import asyncio
import json
import math
import struct
import time

from aiohttp import ClientSession, ClientTimeout, WSMsgType


def report(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


async def probe(host, wait_seconds):
    import ipaddress
    address = ipaddress.IPv4Address(host)
    if not any(address in ipaddress.ip_network(net) for net in (
            "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")):
        raise ValueError("Use the board's private IPv4 address")
    active = None
    total = packets = samples = squares = nonzero = peak = 0
    previous = began = last_report = None
    max_gap = 0.0
    stop_sent = False
    async with ClientSession(timeout=ClientTimeout(total=None, connect=5), trust_env=False) as client:
        async with client.ws_connect(f"ws://{address}:8080/audio", compress=0,
                                     heartbeat=15, max_msg_size=16384) as ws:
            report(f"READY; waiting up to {wait_seconds}s for BOOT. Speak 15 seconds, then BOOT again.")
            report("No model, audio files or uploads. Automatic diagnostic STOP after 30 seconds of capture.")
            deadline = time.monotonic() + wait_seconds
            try:
                while time.monotonic() < deadline:
                    now = time.monotonic()
                    if active and not stop_sent and now - began >= 30:
                        await ws.send_str("STOP " + active)
                        stop_sent = True
                        report("Sent diagnostic STOP; waiting for exact END count.")
                    if active and now - began >= 45:
                        raise RuntimeError("No recording END after diagnostic STOP")
                    try:
                        msg = await ws.receive(timeout=1)
                    except asyncio.TimeoutError:
                        continue
                    if msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                        raise RuntimeError(f"Socket closed; received {total} bytes, no verified END")
                    if msg.type == WSMsgType.TEXT:
                        value = json.loads(msg.data)
                        if not isinstance(value, dict):
                            raise ValueError("Invalid control message")
                        if value.get("type") == "start":
                            if (active or value.get("version") != 1 or value.get("sampleRate") != 16000
                                    or value.get("channels") != 1 or value.get("encoding") != "pcm_s16le"
                                    or value.get("control") != "stop-v1"):
                                raise ValueError("Expected protocol v1, 16 kHz mono PCM16 with STOP support")
                            active = value.get("id")
                            if not isinstance(active, str) or not active.isalnum() or len(active) > 64:
                                active = None
                                raise ValueError("Invalid recording ID")
                            began = last_report = time.monotonic()
                            report("START received; measuring transport and PCM levels.")
                        elif value.get("type") == "end":
                            if (not active or value.get("id") != active
                                    or type(value.get("bytes")) is not int or value["bytes"] != total):
                                raise ValueError("Invalid END / byte count mismatch")
                            active = None
                            report(f"COMPLETE: {total} bytes, {packets} packets, {total/32000:.2f}s audio; maxGap={max_gap*1000:.0f}ms. Exact END verified.")
                            return
                        else:
                            raise ValueError("Unexpected control")
                    elif msg.type == WSMsgType.BINARY:
                        if not active or not msg.data or len(msg.data) % 2:
                            raise ValueError("Invalid audio frame")
                        now = time.monotonic()
                        if previous is not None:
                            max_gap = max(max_gap, now - previous)
                        previous = now
                        total += len(msg.data)
                        packets += 1
                        for sample, in struct.iter_unpack("<h", msg.data):
                            squares += sample * sample
                            samples += 1
                            nonzero += sample != 0
                            peak = max(peak, abs(sample))
                        if now - last_report >= 1:
                            report(f"audio={total/32000:.2f}s wall={now-began:.2f}s packets={packets} maxGap={max_gap*1000:.0f}ms rms={math.sqrt(squares/max(1,samples)):.1f} peak={peak} nonzero={100*nonzero/max(1,samples):.1f}%")
                            last_report = now
                raise RuntimeError(f"Timed out waiting; received {total} PCM bytes")
            finally:
                if active and not stop_sent and not ws.closed:
                    try:
                        await ws.send_str("STOP " + active)
                    except Exception:
                        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="Board private IPv4, without port or ws://")
    parser.add_argument("--wait-seconds", type=int, default=600)
    args = parser.parse_args()
    if not 30 <= args.wait_seconds <= 1800:
        parser.error("--wait-seconds must be 30–1800")
    try:
        asyncio.run(probe(args.host, args.wait_seconds))
    except KeyboardInterrupt:
        report("Diagnostic cancelled")
    except Exception as error:
        report(f"FAILED: {type(error).__name__}: {error}")
        raise SystemExit(1)
