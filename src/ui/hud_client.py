"""Ear-facing HUD client helpers.

This module contains only the lightweight socket clients that Ear uses to tell
the HUD about state changes and live microphone levels.
"""

from __future__ import annotations

import socket
import threading
import time

from src import log
from src.utils.settings import settings


def send_hud_command(
    command_text: str,
    *,
    host: str = settings.hud_host,
    port: int = settings.hud_port,
    timeout_seconds: float = 0.2,
) -> bool:
    """Send one HUD state command over TCP. Return True on success."""
    try:
        with socket.create_connection(
            (host, port), timeout=timeout_seconds
        ) as sock:
            sock.sendall(command_text.encode())
        return True
    except OSError:
        return False


def start_hud_command_thread(
    command_text: str,
    *,
    host: str = settings.hud_host,
    port: int = settings.hud_port,
    timeout_seconds: float = 0.2,
):
    """Start one daemon thread that sends a single HUD command."""
    thread = threading.Thread(
        target=send_hud_command,
        kwargs={
            "command_text": command_text,
            "host": host,
            "port": port,
            "timeout_seconds": timeout_seconds,
        },
        daemon=True,
    )
    thread.start()
    return thread


def start_volume_sender_thread(
    ear_state,
    *,
    host: str = settings.hud_host,
    volume_port: int = settings.vol_port,
    send_interval_seconds: float = 0.04,
):
    """Start the background UDP sender that streams Ear volume information.

    The `ear_state` object must expose `_lock`, `is_recording`, `last_rms`,
    and `last_frequency_bands`, which matches the current Ear runtime fields.
    The helper returns the created thread so tests can join it deterministically.
    """
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _sender():
        packets_sent = 0
        while True:
            with ear_state._lock:
                if not ear_state.is_recording:
                    log.info(
                        f"[Ear] Volume sender stopped (sent {packets_sent} packets)"
                    )
                    break
                rms = ear_state.last_rms
                frequency_bands = ear_state.last_frequency_bands

            try:
                message = (
                    f"vol:{rms:.4f},bass:{frequency_bands['bass']:.3f},"
                    f"mid:{frequency_bands['mid']:.3f},treble:{frequency_bands['treble']:.3f}"
                )
                udp_socket.sendto(message.encode(), (host, volume_port))
                packets_sent += 1
            except OSError as error:
                log.info(f"[Ear] Failed to send volume: {error}")
            time.sleep(send_interval_seconds)

        udp_socket.close()

    volume_sender_thread = threading.Thread(target=_sender, daemon=True)
    volume_sender_thread.start()
    return volume_sender_thread
