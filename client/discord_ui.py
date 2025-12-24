"""
Discord Benzeri Modern Chat UI
PySide6 ile gelişmiş, profesyonel sohbet arayüzü
"""

import sys
import asyncio
import os
from datetime import datetime
from typing import Optional, Dict, List
from dataclasses import dataclass, field

from PySide6 import QtWidgets, QtCore, QtGui
from PySide6.QtCore import Qt, Signal, QTimer, QPropertyAnimation, QEasingCurve, Property, QSize
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel, QListWidget, QListWidgetItem,
    QSplitter, QFrame, QScrollArea, QStackedWidget, QGraphicsDropShadowEffect,
    QDialog, QFormLayout, QMessageBox, QMenu, QSystemTrayIcon
)
from PySide6.QtGui import (
    QFont, QColor, QPalette, QIcon, QPainter, QBrush, QPen,
    QLinearGradient, QRadialGradient, QPixmap, QFontDatabase
)

from qasync import QEventLoop, asyncSlot

# Import our modules
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common.framing import read_message, write_message
from encryption.crypto_handler import CryptoHandler, RoomCryptoManager


# ═══════════════════════════════════════════════════════════════════════════════
# 🎨 DISCORD COLOR PALETTE
# ═══════════════════════════════════════════════════════════════════════════════

class DiscordColors:
    """Discord renk paleti"""
    # Ana renkler
    BLURPLE = "#5865F2"
    BLURPLE_DARK = "#4752C4"
    GREEN = "#57F287"
    YELLOW = "#FEE75C"
    FUCHSIA = "#EB459E"
    RED = "#ED4245"
    
    # Arka plan renkleri
    BG_PRIMARY = "#313338"
    BG_SECONDARY = "#2B2D31"
    BG_TERTIARY = "#1E1F22"
    BG_MODIFIER_HOVER = "#393C41"
    BG_MODIFIER_ACTIVE = "#43454A"
    BG_MODIFIER_SELECTED = "#43454A"
    
    # Metin renkleri
    TEXT_NORMAL = "#DBDEE1"
    TEXT_MUTED = "#949BA4"
    TEXT_LINK = "#00AFF4"
    TEXT_POSITIVE = "#23A55A"
    TEXT_WARNING = "#F0B232"
    TEXT_DANGER = "#F23F43"
    
    # Kenarlık ve ayırıcılar
    BORDER = "#3F4147"
    DIVIDER = "#3F4147"
    
    # Özel
    ONLINE = "#23A55A"
    IDLE = "#F0B232"
    DND = "#F23F43"
    OFFLINE = "#80848E"


# ═══════════════════════════════════════════════════════════════════════════════
# 📦 DATA CLASSES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class User:
    username: str
    status: str = "online"  # online, idle, dnd, offline
    avatar_color: str = field(default_factory=lambda: DiscordColors.BLURPLE)

@dataclass
class Message:
    sender: str
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    is_system: bool = False

@dataclass
class Room:
    name: str
    member_count: int = 0
    is_active: bool = False


# ═══════════════════════════════════════════════════════════════════════════════
# 🎯 CUSTOM WIDGETS
# ═══════════════════════════════════════════════════════════════════════════════

class AnimatedButton(QPushButton):
    """Hover animasyonlu buton"""
    
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._animation = QPropertyAnimation(self, b"minimumHeight")
        self._animation.setDuration(100)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    
    def enterEvent(self, event):
        self.setStyleSheet(self.styleSheet().replace(
            DiscordColors.BG_MODIFIER_HOVER,
            DiscordColors.BG_MODIFIER_ACTIVE
        ))
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        self.setStyleSheet(self.styleSheet().replace(
            DiscordColors.BG_MODIFIER_ACTIVE,
            DiscordColors.BG_MODIFIER_HOVER
        ))
        super().leaveEvent(event)


class AvatarWidget(QWidget):
    """Kullanıcı avatarı (Discord tarzı)"""
    
    def __init__(self, username: str, size: int = 40, status: str = "online", parent=None):
        super().__init__(parent)
        self.username = username
        self.size = size
        self.status = status
        self.setFixedSize(size + 4, size + 4)
        
        # Rastgele ama tutarlı renk
        colors = [
            "#5865F2", "#57F287", "#FEE75C", "#EB459E", 
            "#ED4245", "#3BA55C", "#FAA61A", "#F47B67"
        ]
        self.bg_color = colors[hash(username) % len(colors)]
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Avatar dairesi
        painter.setBrush(QBrush(QColor(self.bg_color)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(2, 2, self.size, self.size)
        
        # Baş harfi
        painter.setPen(QPen(QColor("#FFFFFF")))
        font = QFont("Segoe UI", int(self.size * 0.4), QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(2, 2, self.size, self.size, Qt.AlignmentFlag.AlignCenter, 
                        self.username[0].upper() if self.username else "?")
        
        # Durum göstergesi
        status_colors = {
            "online": DiscordColors.ONLINE,
            "idle": DiscordColors.IDLE,
            "dnd": DiscordColors.DND,
            "offline": DiscordColors.OFFLINE
        }
        status_color = status_colors.get(self.status, DiscordColors.OFFLINE)
        
        # Durum dairesi (sağ alt köşe)
        status_size = int(self.size * 0.3)
        status_x = self.size - status_size + 2
        status_y = self.size - status_size + 2
        
        # Kenar (arka plan rengi)
        painter.setBrush(QBrush(QColor(DiscordColors.BG_SECONDARY)))
        painter.drawEllipse(status_x - 2, status_y - 2, status_size + 4, status_size + 4)
        
        # Durum rengi
        painter.setBrush(QBrush(QColor(status_color)))
        painter.drawEllipse(status_x, status_y, status_size, status_size)


class MessageWidget(QFrame):
    """Tek bir mesaj için widget"""
    
    def __init__(self, message: Message, parent=None):
        super().__init__(parent)
        self.message = message
        self._setup_ui()
    
    def _setup_ui(self):
        self.setStyleSheet(f"""
            MessageWidget {{
                background-color: transparent;
                border: none;
                padding: 2px 16px;
            }}
            MessageWidget:hover {{
                background-color: {DiscordColors.BG_MODIFIER_HOVER};
            }}
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(12)
        
        # Avatar
        if not self.message.is_system:
            avatar = AvatarWidget(self.message.sender, 40)
            layout.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignTop)
        
        # Mesaj içeriği
        content_layout = QVBoxLayout()
        content_layout.setSpacing(2)
        
        # Gönderen ve zaman
        header = QHBoxLayout()
        header.setSpacing(8)
        
        sender_label = QLabel(self.message.sender)
        sender_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_NORMAL};
            font-weight: 600;
            font-size: 14px;
        """)
        header.addWidget(sender_label)
        
        time_str = self.message.timestamp.strftime("%H:%M")
        time_label = QLabel(time_str)
        time_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 11px;
        """)
        header.addWidget(time_label)
        header.addStretch()
        
        content_layout.addLayout(header)
        
        # Mesaj metni
        if self.message.is_system:
            msg_style = f"color: {DiscordColors.TEXT_MUTED}; font-style: italic;"
        else:
            msg_style = f"color: {DiscordColors.TEXT_NORMAL};"
        
        msg_label = QLabel(self.message.content)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet(f"""
            {msg_style}
            font-size: 14px;
            line-height: 1.4;
        """)
        msg_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        content_layout.addWidget(msg_label)
        
        layout.addLayout(content_layout, 1)


class RoomItem(QFrame):
    """Oda listesi öğesi"""
    
    clicked = Signal(str)
    
    def __init__(self, room: Room, parent=None):
        super().__init__(parent)
        self.room = room
        self._setup_ui()
    
    def _setup_ui(self):
        self.setFixedHeight(34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_style()
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(6)
        
        # Hashtag ikonu
        hash_label = QLabel("#")
        hash_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 18px;
            font-weight: 500;
        """)
        layout.addWidget(hash_label)
        
        # Oda adı
        name_label = QLabel(self.room.name)
        name_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED if not self.room.is_active else DiscordColors.TEXT_NORMAL};
            font-size: 14px;
            font-weight: {'600' if self.room.is_active else '400'};
        """)
        layout.addWidget(name_label, 1)
        
        # Üye sayısı (varsa)
        if self.room.member_count > 0:
            count_label = QLabel(str(self.room.member_count))
            count_label.setStyleSheet(f"""
                color: {DiscordColors.TEXT_MUTED};
                font-size: 12px;
            """)
            layout.addWidget(count_label)
    
    def _update_style(self):
        bg = DiscordColors.BG_MODIFIER_SELECTED if self.room.is_active else "transparent"
        self.setStyleSheet(f"""
            RoomItem {{
                background-color: {bg};
                border-radius: 4px;
            }}
            RoomItem:hover {{
                background-color: {DiscordColors.BG_MODIFIER_HOVER};
            }}
        """)
    
    def mousePressEvent(self, event):
        self.clicked.emit(self.room.name)
        super().mousePressEvent(event)


class UserItem(QFrame):
    """Kullanıcı listesi öğesi"""
    
    def __init__(self, user: User, parent=None):
        super().__init__(parent)
        self.user = user
        self._setup_ui()
    
    def _setup_ui(self):
        self.setFixedHeight(44)
        self.setStyleSheet(f"""
            UserItem {{
                background-color: transparent;
                border-radius: 4px;
            }}
            UserItem:hover {{
                background-color: {DiscordColors.BG_MODIFIER_HOVER};
            }}
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(10)
        
        # Avatar
        avatar = AvatarWidget(self.user.username, 32, self.user.status)
        layout.addWidget(avatar)
        
        # Kullanıcı adı
        name_label = QLabel(self.user.username)
        name_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_NORMAL};
            font-size: 14px;
            font-weight: 500;
        """)
        layout.addWidget(name_label, 1)


class TypingIndicator(QLabel):
    """Yazıyor... göstergesi"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 12px;
            padding: 4px 16px;
        """)
        self.hide()
        self._typing_users: List[str] = []
        
        # Animasyon için timer
        self._dots = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
    
    def set_typing(self, users: List[str]):
        self._typing_users = users
        if users:
            self._update_text()
            self.show()
            self._timer.start(500)
        else:
            self.hide()
            self._timer.stop()
    
    def _update_text(self):
        dots = "." * (self._dots % 4)
        if len(self._typing_users) == 1:
            text = f"{self._typing_users[0]} yazıyor{dots}"
        elif len(self._typing_users) == 2:
            text = f"{self._typing_users[0]} ve {self._typing_users[1]} yazıyor{dots}"
        else:
            text = f"{len(self._typing_users)} kişi yazıyor{dots}"
        self.setText(text)
    
    def _animate(self):
        self._dots += 1
        self._update_text()


# ═══════════════════════════════════════════════════════════════════════════════
# 🔐 LOGIN DIALOG
# ═══════════════════════════════════════════════════════════════════════════════

class LoginDialog(QDialog):
    """Discord tarzı giriş dialogu"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SecureChat - Giriş")
        self.setFixedSize(400, 500)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {DiscordColors.BG_PRIMARY};
            }}
        """)
        self._setup_ui()
        self.username = ""
        self.host = "127.0.0.1"
        self.port = 8765
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 40, 32, 32)
        layout.setSpacing(20)
        
        # Logo / Başlık
        title = QLabel("Hoş Geldiniz!")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"""
            color: {DiscordColors.TEXT_NORMAL};
            font-size: 24px;
            font-weight: 700;
        """)
        layout.addWidget(title)
        
        subtitle = QLabel("Güvenli sohbete katılmak için giriş yapın")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 14px;
        """)
        layout.addWidget(subtitle)
        
        layout.addSpacing(20)
        
        # Form
        form_layout = QVBoxLayout()
        form_layout.setSpacing(16)
        
        # Sunucu adresi
        host_label = QLabel("SUNUCU ADRESİ")
        host_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 12px;
            font-weight: 700;
        """)
        form_layout.addWidget(host_label)
        
        self.host_input = QLineEdit()
        self.host_input.setPlaceholderText("127.0.0.1")
        self.host_input.setText("127.0.0.1")
        self._style_input(self.host_input)
        form_layout.addWidget(self.host_input)
        
        # Port
        port_label = QLabel("PORT")
        port_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 12px;
            font-weight: 700;
        """)
        form_layout.addWidget(port_label)
        
        self.port_input = QLineEdit()
        self.port_input.setPlaceholderText("8765")
        self.port_input.setText("8765")
        self._style_input(self.port_input)
        form_layout.addWidget(self.port_input)
        
        # Kullanıcı adı
        username_label = QLabel("KULLANICI ADI")
        username_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 12px;
            font-weight: 700;
        """)
        form_layout.addWidget(username_label)
        
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Kullanıcı adınızı girin")
        self._style_input(self.username_input)
        form_layout.addWidget(self.username_input)
        
        layout.addLayout(form_layout)
        layout.addStretch()
        
        # Giriş butonu
        self.login_btn = QPushButton("Giriş Yap")
        self.login_btn.setFixedHeight(44)
        self.login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.BLURPLE};
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {DiscordColors.BLURPLE_DARK};
            }}
            QPushButton:pressed {{
                background-color: #3C45A5;
            }}
        """)
        self.login_btn.clicked.connect(self._on_login)
        layout.addWidget(self.login_btn)
        
        # Enter ile de giriş yapabilsin
        self.username_input.returnPressed.connect(self._on_login)
    
    def _style_input(self, input_widget: QLineEdit):
        input_widget.setFixedHeight(40)
        input_widget.setStyleSheet(f"""
            QLineEdit {{
                background-color: {DiscordColors.BG_TERTIARY};
                color: {DiscordColors.TEXT_NORMAL};
                border: none;
                border-radius: 4px;
                padding: 0 12px;
                font-size: 14px;
            }}
            QLineEdit:focus {{
                outline: none;
                border: 2px solid {DiscordColors.BLURPLE};
            }}
            QLineEdit::placeholder {{
                color: {DiscordColors.TEXT_MUTED};
            }}
        """)
    
    def _on_login(self):
        self.username = self.username_input.text().strip()
        self.host = self.host_input.text().strip() or "127.0.0.1"
        try:
            self.port = int(self.port_input.text().strip() or "8765")
        except ValueError:
            self.port = 8765
        
        if self.username:
            self.accept()
        else:
            self.username_input.setFocus()


# ═══════════════════════════════════════════════════════════════════════════════
# 🖥️ MAIN CHAT WINDOW
# ═══════════════════════════════════════════════════════════════════════════════

class DiscordChatWindow(QMainWindow):
    """Ana Discord tarzı chat penceresi"""
    
    message_received = Signal(dict)
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SecureChat")
        self.setMinimumSize(1000, 700)
        
        # State
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.task_recv: Optional[asyncio.Task] = None
        self.username: Optional[str] = None
        self.current_room: str = "general"
        self.rooms: Dict[str, Room] = {}
        self.users: Dict[str, User] = {}
        self.messages: Dict[str, List[Message]] = {}  # room -> messages
        self._closing = False
        
        # E2E Encryption
        self.crypto: Optional[CryptoHandler] = None
        self.room_crypto = RoomCryptoManager()
        self.encryption_enabled: bool = False
        
        # Bekleyen oda katılımı (room.ok bekliyor)
        self._pending_room: Optional[str] = None
        
        # UI
        self._setup_styles()
        self._setup_ui()
        
        # Signal bağlantıları
        self.message_received.connect(self._handle_message)
    
    def _setup_styles(self):
        """Global stiller"""
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {DiscordColors.BG_PRIMARY};
            }}
            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background-color: {DiscordColors.BG_SECONDARY};
                width: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {DiscordColors.BG_TERTIARY};
                border-radius: 4px;
                min-height: 40px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {DiscordColors.TEXT_MUTED};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            QListWidget {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            QListWidget::item {{
                padding: 0;
                margin: 0;
            }}
        """)
    
    def _setup_ui(self):
        """Ana UI yapısı"""
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # ═══════════════════════════════════════════════════════════════════
        # SOL PANEL - Sunucu ve Oda Listesi
        # ═══════════════════════════════════════════════════════════════════
        left_panel = QWidget()
        left_panel.setFixedWidth(240)
        left_panel.setStyleSheet(f"background-color: {DiscordColors.BG_SECONDARY};")
        
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        
        # Sunucu başlığı
        server_header = QFrame()
        server_header.setFixedHeight(48)
        server_header.setStyleSheet(f"""
            background-color: {DiscordColors.BG_SECONDARY};
            border-bottom: 1px solid {DiscordColors.BG_TERTIARY};
        """)
        header_layout = QHBoxLayout(server_header)
        header_layout.setContentsMargins(16, 0, 16, 0)
        
        server_name = QLabel("🔒 SecureChat")
        server_name.setStyleSheet(f"""
            color: {DiscordColors.TEXT_NORMAL};
            font-size: 15px;
            font-weight: 700;
        """)
        header_layout.addWidget(server_name)
        header_layout.addStretch()
        
        left_layout.addWidget(server_header)
        
        # Oda oluştur/katıl butonları
        room_actions = QFrame()
        room_actions.setStyleSheet(f"background-color: {DiscordColors.BG_SECONDARY}; padding: 8px;")
        room_actions_layout = QHBoxLayout(room_actions)
        room_actions_layout.setContentsMargins(8, 4, 8, 4)
        room_actions_layout.setSpacing(8)
        
        create_room_btn = QPushButton("➕ Oda Oluştur")
        create_room_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        create_room_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.BLURPLE};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: #4752C4; }}
        """)
        create_room_btn.clicked.connect(self._on_create_room)
        room_actions_layout.addWidget(create_room_btn)
        
        join_room_btn = QPushButton("🚀 Katıl")
        join_room_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        join_room_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.GREEN};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: #4ADE80; }}
        """)
        join_room_btn.clicked.connect(self._on_join_room)
        room_actions_layout.addWidget(join_room_btn)
        
        left_layout.addWidget(room_actions)
        
        # Benim Odalarım paneli
        try:
            from client.room_panels import MyRoomsPanel
            self.my_rooms_panel = MyRoomsPanel()
            self.my_rooms_panel.room_selected.connect(self._on_my_room_selected)
            self.my_rooms_panel.create_room.connect(self._on_create_room)
            left_layout.addWidget(self.my_rooms_panel)
        except ImportError:
            self.my_rooms_panel = None
        
        # Oda listesi
        rooms_scroll = QScrollArea()
        rooms_scroll.setWidgetResizable(True)
        
        self.rooms_container = QWidget()
        self.rooms_layout = QVBoxLayout(self.rooms_container)
        self.rooms_layout.setContentsMargins(8, 8, 8, 8)
        self.rooms_layout.setSpacing(2)
        self.rooms_layout.addStretch()
        
        rooms_scroll.setWidget(self.rooms_container)
        left_layout.addWidget(rooms_scroll, 1)
        
        # Alt kısım - Kullanıcı bilgisi
        user_bar = QFrame()
        user_bar.setFixedHeight(52)
        user_bar.setStyleSheet(f"background-color: {DiscordColors.BG_TERTIARY};")
        
        user_bar_layout = QHBoxLayout(user_bar)
        user_bar_layout.setContentsMargins(8, 0, 8, 0)
        
        self.user_avatar = AvatarWidget("?", 32, "offline")
        user_bar_layout.addWidget(self.user_avatar)
        
        user_info = QVBoxLayout()
        user_info.setSpacing(0)
        self.user_name_label = QLabel("Bağlı Değil")
        self.user_name_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_NORMAL};
            font-size: 13px;
            font-weight: 600;
        """)
        self.user_status_label = QLabel("Çevrimdışı")
        self.user_status_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 11px;
        """)
        user_info.addWidget(self.user_name_label)
        user_info.addWidget(self.user_status_label)
        user_bar_layout.addLayout(user_info, 1)
        
        # Ayarlar butonu
        settings_btn = QPushButton("⚙")
        settings_btn.setFixedSize(32, 32)
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {DiscordColors.TEXT_MUTED};
                border: none;
                border-radius: 4px;
                font-size: 18px;
            }}
            QPushButton:hover {{
                background-color: {DiscordColors.BG_MODIFIER_HOVER};
                color: {DiscordColors.TEXT_NORMAL};
            }}
        """)
        user_bar_layout.addWidget(settings_btn)
        
        left_layout.addWidget(user_bar)
        main_layout.addWidget(left_panel)
        
        # ═══════════════════════════════════════════════════════════════════
        # ORTA PANEL - Mesajlar
        # ═══════════════════════════════════════════════════════════════════
        center_panel = QWidget()
        center_panel.setStyleSheet(f"background-color: {DiscordColors.BG_PRIMARY};")
        
        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        
        # Kanal başlığı
        channel_header = QFrame()
        channel_header.setFixedHeight(48)
        channel_header.setStyleSheet(f"""
            background-color: {DiscordColors.BG_PRIMARY};
            border-bottom: 1px solid {DiscordColors.BG_TERTIARY};
        """)
        channel_header_layout = QHBoxLayout(channel_header)
        channel_header_layout.setContentsMargins(16, 0, 16, 0)
        
        self.channel_name_label = QLabel("# general")
        self.channel_name_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_NORMAL};
            font-size: 15px;
            font-weight: 700;
        """)
        channel_header_layout.addWidget(self.channel_name_label)
        channel_header_layout.addStretch()
        
        # Bağlan/Bağlantıyı kes butonu
        self.connect_btn = QPushButton("🔌 Bağlan")
        self.connect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.connect_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.GREEN};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: #4ADE80;
            }}
        """)
        self.connect_btn.clicked.connect(self._on_connect_clicked)
        channel_header_layout.addWidget(self.connect_btn)
        
        center_layout.addWidget(channel_header)
        
        # Mesaj alanı
        self.messages_scroll = QScrollArea()
        self.messages_scroll.setWidgetResizable(True)
        self.messages_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.messages_container = QWidget()
        self.messages_layout = QVBoxLayout(self.messages_container)
        self.messages_layout.setContentsMargins(0, 16, 0, 16)
        self.messages_layout.setSpacing(0)
        self.messages_layout.addStretch()
        
        self.messages_scroll.setWidget(self.messages_container)
        center_layout.addWidget(self.messages_scroll, 1)
        
        # Typing indicator
        self.typing_indicator = TypingIndicator()
        center_layout.addWidget(self.typing_indicator)
        
        # Mesaj giriş alanı
        input_container = QFrame()
        input_container.setStyleSheet(f"""
            background-color: {DiscordColors.BG_PRIMARY};
            padding: 0 16px 24px 16px;
        """)
        input_layout = QHBoxLayout(input_container)
        input_layout.setContentsMargins(16, 0, 16, 24)
        
        input_frame = QFrame()
        input_frame.setStyleSheet(f"""
            background-color: {DiscordColors.BG_TERTIARY};
            border-radius: 8px;
        """)
        input_frame_layout = QHBoxLayout(input_frame)
        input_frame_layout.setContentsMargins(16, 0, 8, 0)
        
        # Emoji butonu
        emoji_btn = QPushButton("😊")
        emoji_btn.setFixedSize(32, 32)
        emoji_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                font-size: 18px;
            }}
            QPushButton:hover {{
                background-color: {DiscordColors.BG_MODIFIER_HOVER};
                border-radius: 4px;
            }}
        """)
        input_frame_layout.addWidget(emoji_btn)
        
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("#general kanalına mesaj gönder")
        self.message_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: transparent;
                color: {DiscordColors.TEXT_NORMAL};
                border: none;
                padding: 12px 8px;
                font-size: 14px;
            }}
            QLineEdit::placeholder {{
                color: {DiscordColors.TEXT_MUTED};
            }}
        """)
        self.message_input.returnPressed.connect(self._on_send_clicked)
        input_frame_layout.addWidget(self.message_input, 1)
        
        # Gönder butonu
        send_btn = QPushButton("➤")
        send_btn.setFixedSize(32, 32)
        send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.BLURPLE};
                color: white;
                border: none;
                border-radius: 16px;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: {DiscordColors.BLURPLE_DARK};
            }}
        """)
        send_btn.clicked.connect(self._on_send_clicked)
        input_frame_layout.addWidget(send_btn)
        
        input_layout.addWidget(input_frame)
        center_layout.addWidget(input_container)
        
        main_layout.addWidget(center_panel, 1)
        
        # ═══════════════════════════════════════════════════════════════════
        # SAĞ PANEL - Kullanıcı Listesi
        # ═══════════════════════════════════════════════════════════════════
        right_panel = QWidget()
        right_panel.setFixedWidth(240)
        right_panel.setStyleSheet(f"background-color: {DiscordColors.BG_SECONDARY};")
        
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        
        # Üye başlığı
        members_header = QFrame()
        members_header.setFixedHeight(48)
        members_header.setStyleSheet(f"""
            background-color: {DiscordColors.BG_SECONDARY};
            border-bottom: 1px solid {DiscordColors.BG_TERTIARY};
        """)
        members_header_layout = QHBoxLayout(members_header)
        members_header_layout.setContentsMargins(16, 0, 16, 0)
        
        self.members_count_label = QLabel("ÇEVRIMIÇI — 0")
        self.members_count_label.setStyleSheet(f"""
            color: {DiscordColors.TEXT_MUTED};
            font-size: 12px;
            font-weight: 700;
        """)
        members_header_layout.addWidget(self.members_count_label)
        members_header_layout.addStretch()
        
        right_layout.addWidget(members_header)
        
        # Kullanıcı listesi
        users_scroll = QScrollArea()
        users_scroll.setWidgetResizable(True)
        
        self.users_container = QWidget()
        self.users_layout = QVBoxLayout(self.users_container)
        self.users_layout.setContentsMargins(8, 8, 8, 8)
        self.users_layout.setSpacing(2)
        self.users_layout.addStretch()
        
        users_scroll.setWidget(self.users_container)
        right_layout.addWidget(users_scroll, 1)
        
        main_layout.addWidget(right_panel)
        
        # Varsayılan odaları ekle
        self._add_room(Room("general", 0, True))
        self._add_room(Room("random", 0, False))
    
    def _add_room(self, room: Room):
        """Oda listesine oda ekle"""
        # Oda zaten varsa sadece güncelle, yeni widget ekleme
        if room.name in self.rooms:
            self.rooms[room.name] = room
            self._update_rooms_ui()
            return
        
        self.rooms[room.name] = room
        
        # Stretch'i kaldır
        if self.rooms_layout.count() > 0:
            stretch_item = self.rooms_layout.takeAt(self.rooms_layout.count() - 1)
        
        room_widget = RoomItem(room)
        room_widget.clicked.connect(self._on_room_clicked)
        self.rooms_layout.addWidget(room_widget)
        
        # Stretch'i geri ekle
        self.rooms_layout.addStretch()
    
    def _update_rooms_ui(self):
        """Oda listesi UI'ını güncelle"""
        # Tüm room widget'larını temizle
        while self.rooms_layout.count() > 1:  # Stretch hariç
            item = self.rooms_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Odaları yeniden ekle
        for room in self.rooms.values():
            room_widget = RoomItem(room)
            room_widget.clicked.connect(self._on_room_clicked)
            self.rooms_layout.insertWidget(self.rooms_layout.count() - 1, room_widget)
    
    def _add_message(self, message: Message, room: str = None):
        """Mesaj ekle"""
        if room is None:
            room = self.current_room
        
        if room not in self.messages:
            self.messages[room] = []
        self.messages[room].append(message)
        
        # Eğer aktif odadaysa UI'a ekle
        if room == self.current_room:
            # Stretch'i kaldır
            stretch_item = self.messages_layout.takeAt(self.messages_layout.count() - 1)
            
            msg_widget = MessageWidget(message)
            self.messages_layout.addWidget(msg_widget)
            
            # Stretch'i geri ekle
            self.messages_layout.addStretch()
            
            # Scroll to bottom
            QTimer.singleShot(50, lambda: self.messages_scroll.verticalScrollBar().setValue(
                self.messages_scroll.verticalScrollBar().maximum()
            ))
    
    def _update_messages_ui(self):
        """Mesaj UI'ını güncelle (oda değiştiğinde)"""
        # Tüm mesaj widget'larını temizle
        while self.messages_layout.count() > 1:  # Stretch hariç
            item = self.messages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Mevcut odanın mesajlarını yükle
        messages = self.messages.get(self.current_room, [])
        for msg in messages:
            msg_widget = MessageWidget(msg)
            self.messages_layout.insertWidget(self.messages_layout.count() - 1, msg_widget)
        
        # Scroll to bottom
        QTimer.singleShot(50, lambda: self.messages_scroll.verticalScrollBar().setValue(
            self.messages_scroll.verticalScrollBar().maximum()
        ))
    
    def _update_users_ui(self, users: List[str]):
        """Kullanıcı listesini güncelle"""
        # Temizle
        while self.users_layout.count() > 1:
            item = self.users_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Kullanıcıları ekle
        for username in users:
            user = User(username, "online")
            user_widget = UserItem(user)
            self.users_layout.insertWidget(self.users_layout.count() - 1, user_widget)
        
        self.members_count_label.setText(f"ÇEVRİMİÇİ — {len(users)}")
    
    @asyncSlot()
    async def _on_connect_clicked(self):
        """Bağlan butonuna tıklandı"""
        if self.writer is not None:
            # Bağlantıyı kes
            await self._close_connection()
            return
        
        # Login dialog göster
        dialog = LoginDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        
        host = dialog.host
        port = dialog.port
        username = dialog.username
        
        try:
            self.reader, self.writer = await asyncio.open_connection(host=host, port=port)
            
            # E2E Şifreleme handshake
            self.crypto = CryptoHandler()
            await write_message(self.writer, {"type": "crypto.handshake"})
            
            # Server public key'i bekle
            crypto_reply = await asyncio.wait_for(read_message(self.reader), timeout=5)
            
            if crypto_reply.get("type") == "crypto.pubkey":
                server_pubkey = crypto_reply.get("public_key", "")
                # Session key oluştur ve şifreli gönder
                encrypted_session_key = self.crypto.initiate_session_b64(server_pubkey)
                await write_message(self.writer, {
                    "type": "crypto.session",
                    "session_key": encrypted_session_key
                })
                
                # Crypto ready bekle
                ready_reply = await asyncio.wait_for(read_message(self.reader), timeout=5)
                if ready_reply.get("type") == "crypto.ready":
                    self.encryption_enabled = True
                else:
                    self.encryption_enabled = False
            else:
                self.encryption_enabled = False
            
            # Auth gönder
            await write_message(self.writer, {"type": "auth.login", "username": username})
            
            # Yanıt bekle
            reply = await asyncio.wait_for(read_message(self.reader), timeout=5)
            
            if reply.get("type") == "auth.ok":
                self.username = reply.get("username", username)
                self._on_connected()
                
                # Mesaj alma döngüsünü başlat
                self.task_recv = asyncio.create_task(self._receive_loop())
                
                # Oda listesini ve presence'ı iste
                await write_message(self.writer, {"type": "room.list"})
                await write_message(self.writer, {"type": "presence.get", "room": self.current_room})
                
                # Oda için şifreleme anahtarı oluştur ve paylaş
                if self.encryption_enabled:
                    room_key = self.room_crypto.create_room_key(self.current_room)
                    await write_message(self.writer, {
                        "type": "crypto.room_key",
                        "room": self.current_room,
                        "room_key": room_key
                    })
            else:
                self._add_message(Message("Sistem", f"Giriş hatası: {reply.get('error', 'Bilinmeyen hata')}", is_system=True))
                await self._close_connection()
        
        except Exception as e:
            self._add_message(Message("Sistem", f"Bağlantı hatası: {str(e)}", is_system=True))
    
    def _on_connected(self):
        """Bağlantı kuruldu"""
        self.user_name_label.setText(self.username or "?")
        self.user_status_label.setText("Çevrimiçi")
        self.user_avatar.username = self.username or "?"
        self.user_avatar.status = "online"
        self.user_avatar.update()
        
        self.connect_btn.setText("🔌 Bağlantıyı Kes")
        self.connect_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.RED};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: #DC2626;
            }}
        """)
        
        # Şifreleme durumunu göster
        if self.encryption_enabled:
            self._add_message(Message("Sistem", f"Hoş geldin, {self.username}! 🎉 🔐 E2E şifreleme aktif", is_system=True))
        else:
            self._add_message(Message("Sistem", f"Hoş geldin, {self.username}! 🎉", is_system=True))
    
    def _on_disconnected(self):
        """Bağlantı kesildi"""
        self.user_name_label.setText("Bağlı Değil")
        self.user_status_label.setText("Çevrimdışı")
        self.user_avatar.status = "offline"
        self.user_avatar.update()
        
        # Crypto state temizle
        self.crypto = None
        self.encryption_enabled = False
        self.room_crypto = RoomCryptoManager()
        
        self.connect_btn.setText("🔌 Bağlan")
        self.connect_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {DiscordColors.GREEN};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: #4ADE80;
            }}
        """)
        
        self._update_users_ui([])
    
    async def _close_connection(self):
        """Bağlantıyı kapat"""
        self._closing = True
        
        if self.task_recv:
            self.task_recv.cancel()
            self.task_recv = None
        
        if self.writer:
            try:
                self.writer.close()
                await self.writer.wait_closed()
            except:
                pass
            self.writer = None
            self.reader = None
        
        self._on_disconnected()
        self._add_message(Message("Sistem", "Bağlantı kesildi.", is_system=True))
        self._closing = False
    
    async def _receive_loop(self):
        """Mesaj alma döngüsü"""
        try:
            while True:
                msg = await read_message(self.reader)
                self.message_received.emit(msg)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            if not self._closing:
                self.message_received.emit({"type": "error", "error": f"Bağlantı hatası: {e}"})
    
    def _handle_message(self, msg: dict):
        """Gelen mesajı işle"""
        mtype = msg.get("type")
        
        if mtype == "message.room":
            room = msg.get("room", "general")
            sender = msg.get("from", "?")
            payload = msg.get("payload", "")
            is_encrypted = msg.get("encrypted", False)
            
            # E2E Şifreleme: Şifreli mesajı çöz
            if is_encrypted and self.room_crypto.has_room_key(room):
                try:
                    payload = self.room_crypto.decrypt_from_room(room, payload)
                except Exception:
                    payload = "🔒 [Şifreli mesaj çözülemedi]"
            
            self._add_message(Message(sender, payload), room)
        
        elif mtype == "message.public":
            sender = msg.get("from", "?")
            payload = msg.get("payload", "")
            self._add_message(Message(sender, payload))
        
        elif mtype == "crypto.room_key":
            # Oda anahtarı alındı
            room = msg.get("room", "")
            room_key = msg.get("room_key", "")
            if room and room_key:
                self.room_crypto.set_room_key(room, room_key)
                self._add_message(Message("Sistem", f"🔐 {room} odası için şifreleme anahtarı alındı", is_system=True), room)
        
        elif mtype == "system.join":
            room = msg.get("room", "general")
            who = msg.get("username", "?")
            self._add_message(Message("Sistem", f"🟢 {who} odaya katıldı", is_system=True), room)
            # Presence güncelle
            if self.writer and room == self.current_room:
                asyncio.create_task(write_message(self.writer, {"type": "presence.get", "room": room}))
        
        elif mtype == "system.leave":
            room = msg.get("room", "general")
            who = msg.get("username", "?")
            self._add_message(Message("Sistem", f"🔴 {who} odadan ayrıldı", is_system=True), room)
            if self.writer and room == self.current_room:
                asyncio.create_task(write_message(self.writer, {"type": "presence.get", "room": room}))
        
        elif mtype == "presence.list":
            room = msg.get("room", "general")
            users = msg.get("users", [])
            if room == self.current_room:
                self._update_users_ui(users)
        
        elif mtype == "room.list":
            rooms_data = msg.get("rooms", [])
            # Mevcut odaları güncelle, yeni odaları ekle
            server_rooms = {r.get("name", "?"): r.get("count", 0) for r in rooms_data}
            
            # Sunucudan gelen odaları güncelle
            for name, count in server_rooms.items():
                is_active = name == self.current_room
                if name in self.rooms:
                    self.rooms[name].member_count = count
                    self.rooms[name].is_active = is_active
                else:
                    self.rooms[name] = Room(name, count, is_active)
            
            # Sunucuda olmayan odaları kaldır (general ve random hariç default odalar)
            to_remove = [name for name in self.rooms if name not in server_rooms and name not in ("general", "random")]
            for name in to_remove:
                del self.rooms[name]
            
            self._update_rooms_ui()
        
        elif mtype == "room.created":
            room = msg.get("room", "")
            has_password = msg.get("has_password", False)
            if room:
                self._pending_room = None
                # Önceki odayı pasif yap
                if self.current_room in self.rooms:
                    self.rooms[self.current_room].is_active = False
                # Yeni odayı aktif yap
                self.current_room = room
                if room in self.rooms:
                    self.rooms[room].is_active = True
                self.channel_name_label.setText(f"# {room}")
                self.message_input.setPlaceholderText(f"#{room} kanalına mesaj gönder")
                self._update_rooms_ui()
                self._update_messages_ui()
                lock = "🔒 " if has_password else ""
                self._add_message(Message("Sistem", f"👑 {lock}'{room}' odası oluşturuldu!", is_system=True), room)
                asyncio.create_task(write_message(self.writer, {"type": "room.list"}))
        
        elif mtype == "room.ok":
            room = msg.get("room", "")
            if room:
                # Bekleyen oda varsa şimdi aktif yap
                if self._pending_room == room:
                    self._pending_room = None
                    # Önceki odayı pasif yap
                    if self.current_room in self.rooms:
                        self.rooms[self.current_room].is_active = False
                    # Yeni odayı aktif yap
                    self.current_room = room
                    if room in self.rooms:
                        self.rooms[room].is_active = True
                    self.channel_name_label.setText(f"# {room}")
                    self.message_input.setPlaceholderText(f"#{room} kanalına mesaj gönder")
                    self._update_rooms_ui()
                    self._update_messages_ui()
                    self._add_message(Message("Sistem", f"✅ '{room}' odasına katıldınız", is_system=True), room)
                
                asyncio.create_task(write_message(self.writer, {"type": "presence.get", "room": room}))
                asyncio.create_task(write_message(self.writer, {"type": "room.list"}))
        
        elif mtype == "history.room":
            room = msg.get("room", "general")
            items = msg.get("items", [])
            for item in items:
                sender = item.get("from", "?")
                payload = item.get("payload", "")
                ts_str = item.get("ts", "")
                try:
                    ts = datetime.fromisoformat(ts_str)
                except:
                    ts = datetime.now()
                self._add_message(Message(sender, payload, ts), room)
        
        elif mtype == "error":
            error = msg.get("error", "Bilinmeyen hata")
            self._add_message(Message("Sistem", f"⚠️ Hata: {error}", is_system=True))
    
    def _on_room_clicked(self, room_name: str):
        """Oda tıklandı"""
        if room_name == self.current_room:
            return
        
        # Bekleyen oda olarak işaretle ve sunucuya katıl
        # room.ok gelince aktif yapılacak
        self._pending_room = room_name
        if self.writer:
            asyncio.create_task(write_message(self.writer, {"type": "room.join", "room": room_name}))
    
    @asyncSlot()
    async def _on_send_clicked(self):
        """Mesaj gönder"""
        if not self.writer:
            return
        
        text = self.message_input.text().strip()
        if not text:
            return
        
        # E2E Şifreleme: Mesajı şifrele
        payload = text
        is_encrypted = False
        
        if self.encryption_enabled and self.room_crypto.has_room_key(self.current_room):
            try:
                payload = self.room_crypto.encrypt_for_room(self.current_room, text)
                is_encrypted = True
            except Exception:
                pass  # Şifreleme başarısızsa düz metin gönder
        
        # Mesajı gönder
        await write_message(self.writer, {
            "type": "message.room",
            "room": self.current_room,
            "payload": payload,
            "encrypted": is_encrypted
        })
        
        # Kendi mesajımızı ekle (düz metin olarak göster)
        self._add_message(Message(self.username or "sen", text))
        
        self.message_input.clear()
    
    def _on_create_room(self):
        """Oda oluşturma dialogunu aç"""
        try:
            from client.dialogs import CreateRoomDialog
            dialog = CreateRoomDialog(self)
            dialog.room_created.connect(self._handle_room_created)
            dialog.exec()
        except ImportError:
            self._add_message(Message("Sistem", "⚠️ Oda oluşturma modülü yüklenemedi", is_system=True))
    
    def _handle_room_created(self, data: dict):
        """Yeni oda oluşturuldu"""
        room_name = data.get("name", "Yeni Oda")
        port = data.get("port", 50000)
        
        # Oda bilgisi
        room_info = {
            "name": room_name,
            "port": port,
            "host": "127.0.0.1",
            "members": 1,
            "max_members": data.get("max_members", 50),
            "is_encrypted": data.get("is_encrypted", True),
            "has_password": bool(data.get("password")),
            "is_owner": True
        }
        
        # Odalarım paneline ekle
        if self.my_rooms_panel:
            self.my_rooms_panel.add_room(room_info)
        
        # Önceki aktif odayı pasif yap
        if self.current_room in self.rooms:
            self.rooms[self.current_room].is_active = False
        
        # Yeni odayı sol listeye de ekle (sadece _add_room kullan, çift ekleme yapma)
        new_room = Room(room_name, 1, True)
        self._add_room(new_room)
        
        # Bekleyen oda olarak işaretle ve sunucuya oda oluştur
        self._pending_room = room_name
        password = data.get("password", "")
        
        if self.writer:
            # room.create ile oda oluştur (şifre dahil)
            asyncio.create_task(write_message(self.writer, {
                "type": "room.create",
                "room": room_name,
                "password": password or ""
            }))
    
    def _on_my_room_selected(self, room_data: dict):
        """Kendi odama geç (bağlıysam)"""
        room_name = room_data.get("name", "Oda")
        
        # Zaten bu odadaysam bir şey yapma
        if self.current_room == room_name:
            return
        
        # Aktif odayı değiştir
        self.current_room = room_name
        self.channel_name_label.setText(f"# {room_name}")
        self.message_input.setPlaceholderText(f"#{room_name} kanalına mesaj gönder")
        
        # Sunucuya oda değişikliğini bildir
        if self.writer:
            asyncio.create_task(write_message(self.writer, {"type": "room.join", "room": room_name}))
        
        self._update_messages_ui()
    
    def _on_join_room(self):
        """Odaya katılma dialogunu aç"""
        try:
            from client.dialogs import JoinRoomDialog
            dialog = JoinRoomDialog(self)
            if dialog.exec():
                data = dialog.result_data
                if data:
                    if data.get("type") == "invite":
                        code = data.get('code', '')
                        self._add_message(Message("Sistem", f"📨 Davet kodu: {code}", is_system=True))
                    else:
                        host = data.get("host", "127.0.0.1")
                        port = data.get("port", "8765")
                        self._add_message(Message("Sistem", f"🔗 {host}:{port} bağlantısı kaydedildi", is_system=True))
        except ImportError:
            self._add_message(Message("Sistem", "⚠️ Katılma modülü yüklenemedi", is_system=True))
    
    def closeEvent(self, event):
        """Pencere kapatılırken"""
        if self.writer:
            asyncio.create_task(self._close_connection())
        event.accept()


# ═══════════════════════════════════════════════════════════════════════════════
# 🚀 MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    app = QApplication(sys.argv)
    
    # Font
    app.setFont(QFont("Segoe UI", 10))
    
    # Event loop
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)
    
    # Ana pencere
    window = DiscordChatWindow()
    window.show()
    
    with loop:
        loop.run_forever()


if __name__ == "__main__":
    main()
