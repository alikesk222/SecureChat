import sys
import asyncio
import os
from typing import Optional

from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit, QPushButton, QInputDialog, QLabel, QListWidget, QSplitter

from qasync import QEventLoop, asyncSlot

from common.framing import read_message, write_message


class ChatWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Secure TCP Chat")
        central = QWidget()
        self.setCentralWidget(central)
        v = QVBoxLayout(central)

        # Top area: Splitter with chat log and user list
        splitter = QSplitter()
        splitter.setOrientation(Qt.Horizontal)
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        splitter.addWidget(self.txt_log)

        h = QHBoxLayout()
        self.txt_input = QLineEdit()
        self.btn_send = QPushButton("Send")
        h.addWidget(self.txt_input)
        h.addWidget(self.btn_send)
        v.addLayout(h)

        # Room controls
        h_room = QHBoxLayout()
        h_room.addWidget(QLabel("Room:"))
        self.txt_room = QLineEdit()
        self.txt_room.setText("general")
        self.btn_join = QPushButton("Join")
        self.btn_leave = QPushButton("Leave")
        h_room.addWidget(self.txt_room)
        h_room.addWidget(self.btn_join)
        h_room.addWidget(self.btn_leave)
        v.addLayout(h_room)

        # Presence (users in room) and Room list on right of splitter
        right_panel = QWidget()
        rp_layout = QVBoxLayout(right_panel)
        rp_layout.setContentsMargins(0, 0, 0, 0)
        rp_layout.addWidget(QLabel("Rooms:"))
        self.list_rooms = QListWidget()
        rp_layout.addWidget(self.list_rooms, 1)
        self.btn_refresh_rooms = QPushButton("Refresh Rooms")
        rp_layout.addWidget(self.btn_refresh_rooms)
        rp_layout.addWidget(QLabel("Users:"))
        self.list_users = QListWidget()
        rp_layout.addWidget(self.list_users, 1)
        self.btn_refresh_users = QPushButton("Refresh")
        rp_layout.addWidget(self.btn_refresh_users)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        v.addWidget(splitter)

        h2 = QHBoxLayout()
        self.btn_connect = QPushButton("Connect")
        self.btn_disconnect = QPushButton("Disconnect")
        h2.addWidget(self.btn_connect)
        h2.addWidget(self.btn_disconnect)
        v.addLayout(h2)

        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.task_recv: Optional[asyncio.Task] = None
        self.username: Optional[str] = None

        self.btn_connect.clicked.connect(self.on_connect_clicked)
        self.btn_disconnect.clicked.connect(self.on_disconnect_clicked)
        self.btn_send.clicked.connect(self.on_send_clicked)
        self.btn_join.clicked.connect(self.on_join_clicked)
        self.btn_leave.clicked.connect(self.on_leave_clicked)
        self.btn_refresh_users.clicked.connect(self.on_refresh_presence_clicked)
        self.btn_refresh_rooms.clicked.connect(self.on_refresh_rooms_clicked)
        self.list_rooms.itemDoubleClicked.connect(self.on_room_double_clicked)

        # Placeholders and shortcuts
        self.txt_input.setPlaceholderText("Type a message and press Enter…")
        self.txt_room.setPlaceholderText("room name")
        self.txt_input.returnPressed.connect(self.on_send_clicked)

        # Disabled until authenticated
        self.btn_send.setEnabled(False)
        self._closing = False

    def log(self, text: str):
        # Guard against widget disposal during shutdown
        if self.txt_log is not None and not self._closing:
            self.txt_log.append(text)

    @asyncSlot()
    async def on_connect_clicked(self):
        if self.writer is not None:
            return
        host = os.getenv("CHAT_HOST", "127.0.0.1")
        port = int(os.getenv("CHAT_PORT", "8765"))
        use_tls = os.getenv("CHAT_TLS", "false").lower() in {"1", "true", "yes"}
        ssl_ctx = None
        if use_tls:
            import ssl
            ssl_ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
            cafile = os.getenv("CHAT_TLS_CA")
            if cafile:
                ssl_ctx.load_verify_locations(cafile)
            ssl_ctx.check_hostname = False

        try:
            self.reader, self.writer = await asyncio.open_connection(host=host, port=port, ssl=ssl_ctx)
            self.log(f"Connected to {host}:{port}")
            # Prompt username
            username, ok = QInputDialog.getText(self, "Login", "Username:")
            if not ok or not username.strip():
                await self._close_conn()
                return
            username = username.strip()
            await write_message(self.writer, {"type": "auth.login", "username": username})
            # Wait for auth.ok
            try:
                reply = await asyncio.wait_for(read_message(self.reader), timeout=5)
            except Exception as e:
                self.log(f"Auth failed: {e}")
                await self._close_conn()
                return
            if reply.get("type") == "auth.ok":
                self.username = reply.get("username", username)
                self.btn_send.setEnabled(True)
                self.log(f"Logged in as {self.username}")
                # Server auto-joins 'general'; set UI accordingly
                if not self.txt_room.text().strip():
                    self.txt_room.setText("general")
                # Request presence for current room
                await self.request_presence(self.txt_room.text().strip() or "general")
                self.task_recv = asyncio.create_task(self._recv_loop())
                await self.request_rooms()
            else:
                self.log(f"Auth error: {reply}")
                await self._close_conn()
        except Exception as e:
            self.log(f"Connect failed: {e}")

    @asyncSlot()
    async def on_disconnect_clicked(self):
        await self._close_conn()

    @asyncSlot()
    async def on_send_clicked(self):
        if not self.writer:
            return
        text = self.txt_input.text().strip()
        if not text:
            return
        sender = self.username or "?"
        room = self.txt_room.text().strip() or "general"
        await write_message(self.writer, {"type": "message.room", "room": room, "from": sender, "payload": text})
        # Show locally for immediate feedback
        self.log(f"you: {text}")
        self.txt_input.clear()

    async def _recv_loop(self):
        try:
            while True:
                msg = await read_message(self.reader)
                mtype = msg.get("type")
                if mtype == "message.public":
                    sender = msg.get("from", "?")
                    payload = msg.get("payload", "")
                    self.log(f"{sender}: {payload}")
                elif mtype == "message.room":
                    room = msg.get("room", "?")
                    sender = msg.get("from", "?")
                    payload = msg.get("payload", "")
                    self.log(f"[{room}] {sender}: {payload}")
                elif mtype == "system.join":
                    room = msg.get("room", "?")
                    who = msg.get("username", "?")
                    self.log(f"[joined {room}] {who}")
                elif mtype == "system.leave":
                    room = msg.get("room", "?")
                    who = msg.get("username", "?")
                    self.log(f"[left {room}] {who}")
                elif mtype == "error":
                    self.log(f"[error] {msg.get('error', '')}")
                elif mtype == "history.room":
                    room = msg.get("room", "?")
                    items = msg.get("items", [])
                    if (self.txt_room.text().strip() or "general") == room:
                        for it in items:
                            self.log(f"[{room}] {it.get('from','?')}: {it.get('payload','')}")
                elif mtype == "presence.list":
                    room = msg.get("room", "?")
                    users = msg.get("users", [])
                    # Only display if matches current room
                    if (self.txt_room.text().strip() or "general") == room:
                        self.list_users.clear()
                        for u in users:
                            self.list_users.addItem(u)
                elif mtype == "room.list":
                    self.list_rooms.clear()
                    for r in msg.get("rooms", []):
                        name = r.get("name", "?")
                        count = r.get("count", 0)
                        self.list_rooms.addItem(f"{name} ({count})")
                elif mtype == "room.ok":
                    room = msg.get("room", "")
                    left = msg.get("left", False)
                    if room:
                        if left:
                            if (self.txt_room.text().strip() or "general") == room:
                                self.list_users.clear()
                        else:
                            await self.request_presence(room)
                else:
                    # Fallback to raw for unknown types
                    self.log(str(msg))
        except Exception:
            pass
        finally:
            await self._close_conn()

    async def _close_conn(self):
        if self.writer:
            try:
                self.writer.close()
                await self.writer.wait_closed()
            except Exception:
                pass
            self._closing = True
            self.writer = None
            self.reader = None
            self.log("Disconnected")
            self.btn_send.setEnabled(False)
            self.username = None
        if self.task_recv:
            self.task_recv.cancel()
            self.task_recv = None
        self._closing = False

    async def request_presence(self, room: str):
        if not self.writer:
            return
        await write_message(self.writer, {"type": "presence.get", "room": room})

    @asyncSlot()
    async def on_refresh_presence_clicked(self):
        if not self.writer:
            return
        room = self.txt_room.text().strip() or "general"
        await self.request_presence(room)

    async def request_rooms(self):
        if not self.writer:
            return
        await write_message(self.writer, {"type": "room.list"})

    @asyncSlot()
    async def on_refresh_rooms_clicked(self):
        await self.request_rooms()

    @asyncSlot()
    async def on_room_double_clicked(self, item):
        text = item.text()
        room = text.split(" (")[0]
        self.txt_room.setText(room)
        await write_message(self.writer, {"type": "room.join", "room": room})

    @asyncSlot()
    async def on_join_clicked(self):
        if not self.writer:
            return
        room = self.txt_room.text().strip()
        if not room:
            return
        await write_message(self.writer, {"type": "room.join", "room": room})

    @asyncSlot()
    async def on_leave_clicked(self):
        if not self.writer:
            return
        room = self.txt_room.text().strip()
        if not room:
            return
        await write_message(self.writer, {"type": "room.leave", "room": room})


def main():
    app = QApplication(sys.argv)
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)
    win = ChatWindow()
    win.resize(640, 480)
    win.show()
    with loop:
        loop.run_forever()


if __name__ == "__main__":
    main()
