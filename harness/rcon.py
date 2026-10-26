"""Minimal Source RCON client with timeouts and reconnects."""
import socket
import struct
import threading
import time

from .config import env, load_config

SERVERDATA_AUTH = 3
SERVERDATA_EXECCOMMAND = 2
SERVERDATA_MARKER = 1


class RconError(Exception):
    pass


class Rcon:
    def __init__(self, host: str, port: int, password: str, timeout: float = 10.0):
        self.host, self.port, self.password, self.timeout = host, port, password, timeout
        self.sock: socket.socket | None = None
        self._id = 0
        self._lock = threading.Lock()

    # -- low level -------------------------------------------------------
    def _send(self, kind: int, body: str) -> int:
        self._id = (self._id + 1) % 2**31
        data = struct.pack("<ii", self._id, kind) + body.encode("utf-8") + b"\x00\x00"
        self.sock.sendall(struct.pack("<i", len(data)) + data)
        return self._id

    def _recv_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("RCON connection closed")
            buf += chunk
        return buf

    def _recv(self) -> tuple[int, int, str]:
        (length,) = struct.unpack("<i", self._recv_exact(4))
        payload = self._recv_exact(length)
        req_id, kind = struct.unpack("<ii", payload[:8])
        return req_id, kind, payload[8:-2].decode("utf-8", errors="replace")

    def connect(self) -> None:
        self.close()
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        rid = self._send(SERVERDATA_AUTH, self.password)
        while True:
            got_id, kind, _ = self._recv()
            if kind == 2:  # auth response
                if got_id == -1:
                    raise RconError("RCON auth failed")
                return

    def close(self) -> None:
        if self.sock:
            try:
                self.sock.close()
            finally:
                self.sock = None

    # -- public ------------------------------------------------------------
    def command(self, cmd: str, retries: int = 3) -> str:
        """Send one command and return its full (possibly multi-packet) output."""
        with self._lock:
            last: Exception | None = None
            for attempt in range(retries):
                try:
                    if self.sock is None:
                        self.connect()
                    rid = self._send(SERVERDATA_EXECCOMMAND, cmd)
                    parts = []
                    while True:
                        got_id, _, body = self._recv()
                        if got_id == rid:
                            parts.append(body)
                            break
                    # Minecraft splits replies into 4096-byte packets and reads only one
                    # packet per socket read, so we can't pipeline. If the reply filled a
                    # whole packet, send a packet of unknown type: the server answers it
                    # ("Unknown request 1") only after the rest of the reply.
                    if len(parts[0].encode("utf-8")) >= 4096:
                        marker = self._send(SERVERDATA_MARKER, "")
                        while True:
                            got_id, _, body = self._recv()
                            if got_id == rid:
                                parts.append(body)
                            elif got_id == marker:
                                break
                    return "".join(parts)
                except (OSError, ConnectionError, struct.error) as e:
                    last = e
                    self.close()
                    time.sleep(0.5 * (attempt + 1))
            raise RconError(f"RCON command failed after {retries} tries: {cmd!r}: {last}")


def client_for(version: str, timeout: float = 15.0) -> Rcon:
    cfg = load_config()
    port = cfg["versions"][version]["rcon_port"]
    return Rcon("127.0.0.1", port, env("RCON_PASSWORD"), timeout=timeout)
