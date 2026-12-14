"""Socket transport helpers for Ear-to-Brain IPC.

This module owns the mechanical socket work. It does not decide command bytes.
Callers build protocol messages separately and then ask this module to send
them or manage a long-lived raw-audio stream.
"""

from __future__ import annotations

import os
import socket

from src import log
from src.utils.settings import settings


def brain_socket(timeout: float = 5.0) -> socket.socket:
    """Open a connected Unix socket to Brain."""
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    sock.connect(settings.socket_path)
    return sock


def open_stream_to_brain(timeout: float = 5.0) -> socket.socket | None:
    """Open the long-lived raw-audio stream used by no-streaming mode."""
    if not os.path.exists(settings.socket_path):
        return None
    try:
        return brain_socket(timeout)
    except OSError as error:
        log.error(f"Error opening raw audio stream to brain: {error}")
        return None


def send_chunk(sock: socket.socket | None, data: bytes) -> socket.socket | None:
    """Send one raw chunk. Return the socket, or None after closing on failure."""
    if sock is None:
        return None
    try:
        sock.sendall(data)
        return sock
    except OSError:
        try:
            sock.shutdown(socket.SHUT_WR)
            sock.close()
        except OSError:
            pass
        return None
