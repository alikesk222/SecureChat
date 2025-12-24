"""
Moderatör ve Oda Bilgi Panelleri
Kalıcı oda yönetimi desteği
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QMenu
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
import json
import os
from pathlib import Path
from typing import List, Dict, Optional

# Discord renkleri
class C:
    BG_PRIMARY = "#313338"
    BG_SECONDARY = "#2B2D31"
    BG_TERTIARY = "#1E1F22"
    TEXT = "#DBDEE1"
    TEXT_MUTED = "#949BA4"
    BLURPLE = "#5865F2"
    GREEN = "#57F287"
    RED = "#ED4245"
    YELLOW = "#FEE75C"
    GOLD = "#F0B232"


class MyRoomCard(QFrame):
    """Benim odalarım kartı - basit ve temiz"""
    
    clicked = Signal(dict)
    settings_clicked = Signal(dict)
    
    def __init__(self, room_data: dict, is_active: bool = False, parent=None):
        super().__init__(parent)
        self.room_data = room_data
        self.is_active = is_active
        self._setup_ui()
    
    def _setup_ui(self):
        border_color = C.GREEN if self.is_active else C.GOLD
        bg_color = "#3F4147" if self.is_active else C.BG_TERTIARY
        
        self.setStyleSheet(f"""
            MyRoomCard {{
                background-color: {bg_color};
                border-radius: 8px;
                border-left: 3px solid {border_color};
            }}
            MyRoomCard:hover {{
                background-color: #4F5157;
            }}
        """)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)
        
        # Sol taraf - oda bilgisi
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        # Oda adı
        name_row = QHBoxLayout()
        crown = QLabel("👑")
        crown.setStyleSheet("font-size: 12px;")
        name_row.addWidget(crown)
        
        name = QLabel(self.room_data.get("name", "Oda"))
        name.setStyleSheet(f"color: {C.TEXT}; font-size: 13px; font-weight: 600;")
        name_row.addWidget(name)
        name_row.addStretch()
        
        if self.is_active:
            active_badge = QLabel("● Aktif")
            active_badge.setStyleSheet(f"color: {C.GREEN}; font-size: 10px;")
            name_row.addWidget(active_badge)
        
        info_layout.addLayout(name_row)
        
        # Port ve üye bilgisi
        port = self.room_data.get('port', '?')
        members = self.room_data.get('members', 1)
        details = QLabel(f"Port: {port} · {members} üye")
        details.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 10px;")
        info_layout.addWidget(details)
        
        layout.addLayout(info_layout, 1)
        
        # Sağ taraf - ayarlar butonu
        settings_btn = QPushButton("⚙")
        settings_btn.setFixedSize(24, 24)
        settings_btn.setToolTip("Oda Yönetimi")
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MUTED};
                border: none; border-radius: 4px; font-size: 12px;
            }}
            QPushButton:hover {{ background: {C.BG_PRIMARY}; color: {C.TEXT}; }}
        """)
        settings_btn.clicked.connect(lambda: self.settings_clicked.emit(self.room_data))
        layout.addWidget(settings_btn)
    
    def mousePressEvent(self, event):
        self.clicked.emit(self.room_data)
        super().mousePressEvent(event)


class MyRoomsPanel(QWidget):
    """Benim odalarım paneli - Kalıcı oda yönetimi"""
    
    room_selected = Signal(dict)
    create_room = Signal()
    
    # Oda verilerini kaydetmek için dosya yolu
    ROOMS_FILE = Path(__file__).parent.parent / "data" / "my_rooms.json"
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rooms: List[Dict] = []  # Kullanıcının sahip olduğu odalar
        self.active_room: str = ""  # Aktif oda adı
        self._room_cards: List[MyRoomCard] = []  # Kart referansları
        self._ensure_data_dir()
        self._load_rooms()  # Kaydedilmiş odaları yükle
        self._setup_ui()
    
    def _ensure_data_dir(self):
        """Data klasörünü oluştur"""
        self.ROOMS_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    def _load_rooms(self):
        """Kaydedilmiş odaları yükle"""
        try:
            if self.ROOMS_FILE.exists():
                with open(self.ROOMS_FILE, 'r', encoding='utf-8') as f:
                    self.rooms = json.load(f)
        except Exception:
            self.rooms = []
    
    def _save_rooms(self):
        """Odaları dosyaya kaydet"""
        try:
            with open(self.ROOMS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.rooms, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        
        # Başlık
        header = QHBoxLayout()
        title = QLabel("👑 ODALARIM")
        title.setStyleSheet(f"color: {C.GOLD}; font-size: 11px; font-weight: bold;")
        header.addWidget(title)
        header.addStretch()
        
        add_btn = QPushButton("+")
        add_btn.setFixedSize(20, 20)
        add_btn.setToolTip("Yeni oda oluştur")
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C.BG_TERTIARY}; color: {C.TEXT_MUTED};
                border: none; border-radius: 4px; font-size: 14px;
            }}
            QPushButton:hover {{ background: {C.BLURPLE}; color: white; }}
        """)
        add_btn.clicked.connect(self.create_room.emit)
        header.addWidget(add_btn)
        
        layout.addLayout(header)
        
        # Oda listesi scroll area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("border: none; background: transparent;")
        self.scroll.setMaximumHeight(200)
        
        self.rooms_container = QWidget()
        self.rooms_layout = QVBoxLayout(self.rooms_container)
        self.rooms_layout.setContentsMargins(0, 0, 0, 0)
        self.rooms_layout.setSpacing(6)
        
        # Placeholder
        self.placeholder = QLabel("Henüz oda oluşturmadınız")
        self.placeholder.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 12px;")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rooms_layout.addWidget(self.placeholder)
        
        self.rooms_layout.addStretch()
        self.scroll.setWidget(self.rooms_container)
        layout.addWidget(self.scroll)
        
        # Kaydedilmiş odaları göster
        self._update_ui()
    
    def add_room(self, room_data: dict):
        """Yeni oda ekle"""
        # Aynı isimde oda varsa güncelle
        for i, room in enumerate(self.rooms):
            if room.get('name') == room_data.get('name'):
                self.rooms[i] = room_data
                self._save_rooms()
                self._update_ui()
                return
        
        # Yeni oda ekle
        self.rooms.append(room_data)
        self._save_rooms()
        self._update_ui()
    
    def remove_room(self, room_name: str):
        """Oda sil"""
        self.rooms = [r for r in self.rooms if r.get('name') != room_name]
        self._save_rooms()
        self._update_ui()
    
    def get_room(self, room_name: str) -> Optional[Dict]:
        """Oda bilgisini getir"""
        for room in self.rooms:
            if room.get('name') == room_name:
                return room
        return None
    
    def _clear_cards(self):
        """Tüm oda kartlarını temizle"""
        for card in self._room_cards:
            try:
                card.deleteLater()
            except:
                pass
        self._room_cards.clear()
    
    def _update_ui(self):
        """UI'ı güncelle"""
        # Mevcut kartları temizle (placeholder ve stretch hariç)
        self._clear_cards()
        
        # Layout'taki eski widget'ları temizle (placeholder ve stretch hariç)
        while self.rooms_layout.count() > 2:
            item = self.rooms_layout.takeAt(1)  # Placeholder'dan sonrasını sil
            if item.widget() and item.widget() != self.placeholder:
                item.widget().deleteLater()
        
        if self.rooms:
            self.placeholder.hide()
            for room in self.rooms:
                is_active = room.get('name') == self.active_room
                card = MyRoomCard(room, is_active=is_active)
                card.clicked.connect(self._on_room_clicked)
                card.settings_clicked.connect(self._on_settings)
                self._room_cards.append(card)
                # Stretch'ten önce ekle
                self.rooms_layout.insertWidget(self.rooms_layout.count() - 1, card)
        else:
            self.placeholder.show()
    
    def set_active_room(self, room_name: str):
        """Aktif odayı belirle"""
        self.active_room = room_name
        self._update_ui()
    
    def _on_room_clicked(self, room_data):
        self.set_active_room(room_data.get('name', ''))
        self.room_selected.emit(room_data)
    
    def _on_settings(self, room_data):
        from client.dialogs import ModeratorPanel
        dialog = ModeratorPanel(room_data, ["user1", "user2"], self)
        dialog.exec()


class RoomInfoBar(QFrame):
    """Aktif oda bilgi çubuğu (üstte)"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setStyleSheet(f"""
            background: linear-gradient(90deg, {C.BLURPLE}22, transparent);
            border-bottom: 1px solid {C.BG_TERTIARY};
        """)
        self._setup_ui()
        self.hide()  # Başlangıçta gizli
    
    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)
        
        self.room_name = QLabel("# Oda")
        self.room_name.setStyleSheet(f"color: {C.TEXT}; font-weight: 600;")
        layout.addWidget(self.room_name)
        
        self.port_label = QLabel("📡 Port: -")
        self.port_label.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(self.port_label)
        
        self.members_label = QLabel("👥 0")
        self.members_label.setStyleSheet(f"color: {C.TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(self.members_label)
        
        self.encrypted_label = QLabel("🔐 Şifreli")
        self.encrypted_label.setStyleSheet(f"color: {C.GREEN}; font-size: 11px;")
        layout.addWidget(self.encrypted_label)
        
        layout.addStretch()
        
        self.owner_badge = QLabel("👑 Moderatör")
        self.owner_badge.setStyleSheet(f"""
            color: {C.GOLD}; font-size: 11px; font-weight: bold;
            background: {C.GOLD}22; padding: 2px 8px; border-radius: 10px;
        """)
        layout.addWidget(self.owner_badge)
    
    def update_info(self, room_data: dict, is_owner: bool = False):
        """Oda bilgilerini güncelle"""
        self.room_name.setText(f"# {room_data.get('name', 'Oda')}")
        self.port_label.setText(f"📡 Port: {room_data.get('port', '-')}")
        self.members_label.setText(f"👥 {room_data.get('members', 0)}")
        
        if room_data.get('is_encrypted'):
            self.encrypted_label.show()
        else:
            self.encrypted_label.hide()
        
        if is_owner:
            self.owner_badge.show()
        else:
            self.owner_badge.hide()
        
        self.show()
