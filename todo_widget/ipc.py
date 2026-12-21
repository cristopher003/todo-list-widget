"""Single-instance commands over a Unix socket."""

from __future__ import annotations

import os
import socket
import threading
from typing import Callable, Optional

from gi.repository import GLib


def send_command(sock_path: str, command: str, timeout: float = 1.5) -> bool:
    try:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(timeout)
        client.connect(sock_path)
        client.sendall((command.strip() + "\n").encode("utf-8"))
        client.close()
        return True
    except OSError:
        return False


class CommandServer:
    def __init__(self, sock_path: str, on_command: Callable[[str], None]):
        self._sock_path = sock_path
        self._on_command = on_command
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    def start(self) -> None:
        directory = os.path.dirname(self._sock_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        if os.path.exists(self._sock_path):
            try:
                os.unlink(self._sock_path)
            except OSError:
                pass
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(self._sock_path)
        os.chmod(self._sock_path, 0o600)
        sock.listen(4)
        sock.settimeout(0.5)
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, name="todo-ipc", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if os.path.exists(self._sock_path):
            try:
                os.unlink(self._sock_path)
            except OSError:
                pass

    def _serve(self) -> None:
        while not self._stop.is_set():
            sock = self._sock
            if sock is None:
                break
            try:
                conn, _ = sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                data = conn.recv(256).decode("utf-8", "replace")
            except OSError:
                data = ""
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
            command = data.strip().splitlines()[0] if data.strip() else ""
            if command:
                GLib.idle_add(self._dispatch, command)

    def _dispatch(self, command: str):
        self._on_command(command)
        return False
