"""!
@file sync.py
@brief Keeps two Macs on the same video frame over the local network (UDP).

The leader Mac sends its playback position about 10 times a second to the follower.
The follower moves its own playback clock to the leader's position when the two
differ by more than a frame and a half. Clocks of the two Macs do not have to agree:
only the position is sent, and the follower measures the packet's age with its own
steady clock.

Message (JSON, one per UDP packet):
  {"app": "pbl4g2", "v": 1, "role": "leader", "state": "waiting"|"playing"|"stopped",
   "pos": <seconds>, "fp": <settings fingerprint>, "seq": <counter>,
   "live": {"blend": .., "keystone": .., "gamma": .., "curve": .., "pattern": ..}}
The live settings make the keys pressed on the leader (b, k, g/h, c, t) change both Macs.
The follower answers each packet with {"app": "pbl4g2", "v": 1, "role": "follower", "fp": ...}
so the leader can report that the follower is there and whether its settings match.

@attention macOS asks "Allow incoming network connections?" for Python on the follower
           the first time: click Allow. University Wi-Fi often blocks traffic between
           devices; use an Ethernet/Thunderbolt cable or a phone hotspot if no packets arrive.
"""
import json
import socket
import threading
import time

## Default UDP port the follower listens on.
DEFAULT_PORT = 50555
_APP, _VERSION = "pbl4g2", 1


def _encode(**fields):
    return json.dumps({"app": _APP, "v": _VERSION, **fields}).encode()


def _decode(data):
    try:
        msg = json.loads(data.decode())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(msg, dict) or msg.get("app") != _APP or msg.get("v") != _VERSION:
        return None
    return msg


class SyncLeader:
    """!
    @brief Sends this Mac's playback position to the follower.
    """
    ## Seconds between two position packets.
    INTERVAL = 0.1

    def __init__(self, peer_host, port=DEFAULT_PORT, fingerprint="", log=print):
        """!
        @param[in] peer_host   IP address or name of the follower Mac.
        @param[in] port        UDP port the follower listens on.
        @param[in] fingerprint Settings fingerprint (Pipeline.fingerprint()).
        @param[in] log         Function for status messages.
        """
        self.peer = (peer_host, int(port))
        self.fingerprint = fingerprint
        self.log = log
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("", 0))
        self.sock.setblocking(False)
        self._seq = 0
        self._last_send = 0.0
        self._last_state = None
        self._last_live = None
        ## Fingerprint the follower reported, or None before it answered.
        self.follower_fp = None

    def send(self, state, position, force=False, live=None):
        """!
        @brief Send the position if INTERVAL has passed, or the state or live settings changed.

        @param[in] state    "waiting", "playing" or "stopped".
        @param[in] position Playback position [s].
        @param[in] force    True to send now regardless of the interval.
        @param[in] live     Live settings (Controls.snapshot()) for the follower to copy, or None.
        """
        now = time.monotonic()
        if (not force and state == self._last_state and live == self._last_live
                and now - self._last_send < self.INTERVAL):
            return
        self._seq += 1
        self._last_live = live
        try:
            self.sock.sendto(_encode(role="leader", state=state, pos=float(position),
                                     fp=self.fingerprint, seq=self._seq, live=live), self.peer)
        except OSError as e:
            if self._last_state != state:
                self.log(f"sync: cannot send to {self.peer[0]}:{self.peer[1]} ({e})")
        self._last_send, self._last_state = now, state
        self._read_answers()

    def _read_answers(self):
        while True:
            try:
                data, _addr = self.sock.recvfrom(2048)
            except (BlockingIOError, OSError):
                return
            msg = _decode(data)
            if msg and msg.get("role") == "follower" and self.follower_fp is None:
                self.follower_fp = msg.get("fp")
                ok = "match" if self.follower_fp == self.fingerprint else \
                    f"DIFFER (follower {self.follower_fp}, leader {self.fingerprint})"
                self.log(f"sync: follower connected, settings {ok}")

    def close(self, position=0.0):
        """!
        @brief Tell the follower to stop, then close the socket.
        """
        for _ in range(3):
            self.send("stopped", position, force=True)
        self.sock.close()


class SyncFollower:
    """!
    @brief Receives the leader's position in a background thread.
    """

    def __init__(self, port=DEFAULT_PORT, fingerprint="", log=print, host=""):
        """!
        @param[in] port        UDP port to listen on.
        @param[in] fingerprint This Mac's settings fingerprint, sent back to the leader.
        @param[in] log         Function for status messages.
        @param[in] host        Address to listen on ("" = all).
        """
        self.fingerprint = fingerprint
        self.log = log
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, int(port)))
        self.sock.settimeout(0.2)
        self._lock = threading.Lock()
        self._latest = None          # (message, receive time on time.monotonic)
        self._warned_fp = False
        self._applied_live = None
        self._running = True
        self._thread = threading.Thread(target=self._receive_loop, daemon=True)
        self._thread.start()

    def _receive_loop(self):
        best_seq = -1
        while self._running:
            try:
                data, addr = self.sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                return
            received = time.monotonic()
            msg = _decode(data)
            if not msg or msg.get("role") != "leader":
                continue
            seq = msg.get("seq", 0)
            if seq < best_seq and msg.get("state") != "stopped":
                # Older packet arriving late; a restarted leader begins at seq 1 again,
                # so only ignore it if it is close to the newest one.
                if best_seq - seq < 50:
                    continue
            best_seq = seq
            with self._lock:
                self._latest = (msg, received)
            if msg.get("fp") != self.fingerprint and not self._warned_fp:
                self._warned_fp = True
                self.log(f"sync: WARNING settings differ (leader {msg.get('fp')}, "
                         f"this Mac {self.fingerprint}); the seam will not line up")
            try:
                self.sock.sendto(_encode(role="follower", fp=self.fingerprint), addr)
            except OSError:
                pass

    def leader_state(self):
        """!
        @brief The leader's last known state and its position NOW.

        @return (state, position) or (None, None) if nothing was received yet. The position
                is the sent position plus the time the packet has waited here.
        """
        with self._lock:
            latest = self._latest
        if latest is None:
            return None, None
        msg, received = latest
        pos = float(msg.get("pos", 0.0))
        if msg.get("state") == "playing":
            pos += time.monotonic() - received
        return msg.get("state"), pos

    def new_live_settings(self):
        """!
        @brief The leader's live settings if they changed since the last call.

        Only changes are returned, so keys pressed on the follower are not undone every
        packet; the next change on the leader wins.

        @return Dict (see Controls.snapshot()) or None.
        """
        with self._lock:
            latest = self._latest
        if latest is None:
            return None
        live = latest[0].get("live")
        if not isinstance(live, dict) or live == self._applied_live:
            return None
        self._applied_live = live
        return live

    def close(self):
        """!
        @brief Stop the receiver thread and close the socket.
        """
        self._running = False
        self.sock.close()
        self._thread.join(timeout=1.0)
