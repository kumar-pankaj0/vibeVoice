"""Runtime bootstrap entry point for the Ear process."""

from __future__ import annotations

import os
import socket
import sys
import termios
import threading
from typing import Literal

import pyaudio

from src import log
from src.audio.ear_runtime.controller import Ear, TerminalMenu
from src.audio.ear_runtime.devices import select_mic
from src.audio.ear_runtime.recording import reset_state
from src.input.hotkeys import InputTrigger
from src.ipc.client import brain_socket, open_stream_to_brain
from src.ui.hud_client import start_hud_command_thread, start_volume_sender_thread
from src.utils.settings import settings


def start_ear() -> None:
    """Start the Ear runtime using the controller class."""

    mic_index: str | None = os.environ.get("VIBEVOICE_MIC_INDEX")
    if mic_index is not None:
        try:
            selected_mic_index: int = int(mic_index)
            log.info(f"[Ear] Using microphone index {selected_mic_index} from .env")
        except ValueError:
            temporary_pyaudio = pyaudio.PyAudio()
            selected_mic_index = select_mic(temporary_pyaudio)
            temporary_pyaudio.terminate()
    else:
        temporary_pyaudio = pyaudio.PyAudio()
        selected_mic_index = select_mic(temporary_pyaudio)
        temporary_pyaudio.terminate()

    ear = Ear(input_mic_index=selected_mic_index)

    menu = TerminalMenu(ear_instance=ear)
    menu.start()

    def start_recording(
        from_hold: bool, mode: Literal["dictation", "agent"] = "dictation"
    ):
        ear.input_mode = mode
        if mode == "agent" and settings.is_no_streaming:
            try:
                with brain_socket(2.0) as sock:
                    sock.sendall(b"CMD_SET_INPUT_MODE:agent")
                    sock.shutdown(socket.SHUT_WR)
            except OSError:
                pass

        if settings.is_no_streaming:
            stream_socket: socket.socket | None = open_stream_to_brain(timeout=5.0)
            if stream_socket is None:
                return
            with ear._brain_sock_lock:
                ear._brain_sock = stream_socket

        reset_state(ear, from_hold=from_hold)
        hud_cmd = "listen_agent" if mode == "agent" else "listen"

        start_hud_command_thread(hud_cmd)
        start_volume_sender_thread(
            ear,
            volume_port=settings.vol_port,
        )

    def stop_recording(stop_session: bool) -> None:
        ear._stop_and_send(stop_session=stop_session)
        ear.input_mode = "dictation"

    def start_agent_recording(from_hold: bool) -> None:
        start_recording(from_hold=from_hold, mode="agent")

    def stop_agent_recording(stop_session: bool) -> None:
        ear._stop_and_send(stop_session=stop_session)
        ear.input_mode = "dictation"

    def toggle_recording() -> None:
        log.info("\r\n Toggle mode — tap Right CMD again to stop")
        start_recording(from_hold=False)

    input_trigger = InputTrigger(
        start_recording=start_recording,
        stop_recording=stop_recording,
        toggle_recording=toggle_recording,
        start_agent_recording=start_agent_recording,
        stop_agent_recording=stop_agent_recording,
    )
    input_trigger.start_listening()

    log.info("[Ear]  Mouse listener started - Hold RIGHT button for 1s to record")

    backend_label = {
        "parakeet": "Parakeet TDT v3",
        "nemotron": "Nemotron",
    }.get(settings.backend, settings.backend)

    log.info("─" * 60)
    log.info(f"VIBEVOICE PRO | {backend_label} | {ear.active_mic_name}")
    log.info("Hotkey: RIGHT CMD (hold) | Mouse: RIGHT BUTTON (hold)")
    log.info("─" * 60)
    log.info("Ready. Press hotkey to record.")

    try:
        ear.record_loop(input_trigger=input_trigger)
    except KeyboardInterrupt:
        log.info("\r\n\nShutting down Ear...")
    finally:
        menu.stop()
        ear.cleanup()
        if sys.stdin.isatty():
            termios.tcsetattr(
                sys.stdin.fileno(),
                termios.TCSADRAIN,
                termios.tcgetattr(sys.stdin.fileno()),
            )


if __name__ == "__main__":
    start_ear()
