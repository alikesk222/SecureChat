"""
Discord UI Ek Bileşenleri
Oda oluşturma, davet sistemi, moderatör paneli
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QPushButton, QCheckBox, QSpinBox, QListWidget, QTabWidget,
    QWidget, QFormLayout, QMessageBox, QFrame, QScrollArea
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

# Discord renkleri
class Colors:
    BG_PRIMARY = "#313338"
    BG_SECONDARY = "#2B2D31"
    BG_TERTIARY = "#1E1F22"
    TEXT = "#DBDEE1"
    TEXT_MUTED = "#949BA4"
    BLURPLE = "#5865F2"
    GREEN = "#57F287"
    RED = "#ED4245"
    YELLOW = "#FEE75C"


class CreateRoomDialog(QDialog):
    """Oda oluşturma dialogu"""
    
    room_created = Signal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yeni Oda Oluştur")
        self.setFixedSize(450, 550)
        self.setStyleSheet(f"background-color: {Colors.BG_PRIMARY}; color: {Colors.TEXT};")
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)
        
        # Başlık
        title = QLabel("🏠 Yeni Oda Oluştur")
        title.setStyleSheet(f"font-size: 20px; font-weight: bold; color: {Colors.TEXT};")
        layout.addWidget(title)
        
        # Form
        form = QFormLayout()
        form.setSpacing(12)
        
        # Oda adı
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Örn: Gizli Toplantı")
        self._style_input(self.name_input)
        form.addRow(self._label("ODA ADI"), self.name_input)
        
        # Port
        self.port_input = QSpinBox()
        self.port_input.setRange(1024, 65535)
        self.port_input.setValue(50000)
        self.port_input.setStyleSheet(f"""
            QSpinBox {{
                background: {Colors.BG_TERTIARY}; color: {Colors.TEXT};
                border: none; border-radius: 4px; padding: 8px;
            }}
        """)
        form.addRow(self._label("PORT"), self.port_input)
        
        # Şifre
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("İsteğe bağlı")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._style_input(self.password_input)
        form.addRow(self._label("ŞİFRE"), self.password_input)
        
        # Max üye
        self.max_members = QSpinBox()
        self.max_members.setRange(2, 100)
        self.max_members.setValue(50)
        self.max_members.setStyleSheet(self.port_input.styleSheet())
        form.addRow(self._label("MAX ÜYE"), self.max_members)
        
        layout.addLayout(form)
        
        # Ayarlar
        settings_label = QLabel("AYARLAR")
        settings_label.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 11px; font-weight: bold;")
        layout.addWidget(settings_label)
        
        self.private_check = QCheckBox("🔒 Özel Oda (Davet gerekli)")
        self.private_check.setChecked(True)
        self.private_check.setStyleSheet(f"color: {Colors.TEXT};")
        layout.addWidget(self.private_check)
        
        self.encrypted_check = QCheckBox("🔐 Uçtan Uca Şifreleme")
        self.encrypted_check.setChecked(True)
        self.encrypted_check.setStyleSheet(f"color: {Colors.TEXT};")
        layout.addWidget(self.encrypted_check)
        
        layout.addStretch()
        
        # Butonlar
        btn_layout = QHBoxLayout()
        
        cancel_btn = QPushButton("İptal")
        cancel_btn.setStyleSheet(f"""
            QPushButton {{ background: {Colors.BG_TERTIARY}; color: {Colors.TEXT};
                border: none; border-radius: 4px; padding: 12px 24px; }}
            QPushButton:hover {{ background: #3F4147; }}
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        create_btn = QPushButton("Oda Oluştur")
        create_btn.setStyleSheet(f"""
            QPushButton {{ background: {Colors.BLURPLE}; color: white;
                border: none; border-radius: 4px; padding: 12px 24px; font-weight: bold; }}
            QPushButton:hover {{ background: #4752C4; }}
        """)
        create_btn.clicked.connect(self._on_create)
        btn_layout.addWidget(create_btn)
        
        layout.addLayout(btn_layout)
    
    def _label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 11px; font-weight: bold;")
        return lbl
    
    def _style_input(self, widget):
        widget.setStyleSheet(f"""
            QLineEdit {{ background: {Colors.BG_TERTIARY}; color: {Colors.TEXT};
                border: none; border-radius: 4px; padding: 10px; }}
        """)
    
    def _on_create(self):
        if not self.name_input.text().strip():
            return
        
        data = {
            "name": self.name_input.text().strip(),
            "port": self.port_input.value(),
            "password": self.password_input.text() or None,
            "max_members": self.max_members.value(),
            "is_private": self.private_check.isChecked(),
            "is_encrypted": self.encrypted_check.isChecked()
        }
        self.room_created.emit(data)
        self.accept()


class JoinRoomDialog(QDialog):
    """Odaya katılma dialogu"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Odaya Katıl")
        self.setFixedSize(400, 350)
        self.setStyleSheet(f"background-color: {Colors.BG_PRIMARY}; color: {Colors.TEXT};")
        self._setup_ui()
        self.result_data = None
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)
        
        title = QLabel("🚀 Odaya Katıl")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title)
        
        # Tabs
        tabs = QTabWidget()
        tabs.setStyleSheet(f"""
            QTabWidget::pane {{ border: none; background: {Colors.BG_SECONDARY}; border-radius: 8px; }}
            QTabBar::tab {{ background: {Colors.BG_TERTIARY}; color: {Colors.TEXT_MUTED}; 
                padding: 8px 16px; border: none; }}
            QTabBar::tab:selected {{ background: {Colors.BLURPLE}; color: white; }}
        """)
        
        # Davet Kodu
        invite_tab = QWidget()
        invite_layout = QVBoxLayout(invite_tab)
        invite_layout.addWidget(QLabel("Davet kodunu girin:"))
        self.invite_input = QLineEdit()
        self.invite_input.setPlaceholderText("abc12XYZ")
        self.invite_input.setStyleSheet(f"background: {Colors.BG_TERTIARY}; padding: 10px; border-radius: 4px;")
        invite_layout.addWidget(self.invite_input)
        invite_layout.addStretch()
        tabs.addTab(invite_tab, "📨 Davet Kodu")
        
        # Sunucu:Port
        direct_tab = QWidget()
        direct_layout = QVBoxLayout(direct_tab)
        direct_layout.addWidget(QLabel("Sunucu adresi:"))
        self.host_input = QLineEdit("127.0.0.1")
        self.host_input.setStyleSheet(f"background: {Colors.BG_TERTIARY}; padding: 10px; border-radius: 4px;")
        direct_layout.addWidget(self.host_input)
        direct_layout.addWidget(QLabel("Port:"))
        self.port_input = QLineEdit()
        self.port_input.setPlaceholderText("50000")
        self.port_input.setStyleSheet(self.host_input.styleSheet())
        direct_layout.addWidget(self.port_input)
        direct_layout.addWidget(QLabel("Şifre (varsa):"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setStyleSheet(self.host_input.styleSheet())
        direct_layout.addWidget(self.password_input)
        direct_layout.addStretch()
        tabs.addTab(direct_tab, "🔗 Sunucu:Port")
        
        self.tabs = tabs
        layout.addWidget(tabs)
        
        # Katıl butonu
        join_btn = QPushButton("Katıl")
        join_btn.setStyleSheet(f"""
            QPushButton {{ background: {Colors.GREEN}; color: white;
                border: none; border-radius: 4px; padding: 12px; font-weight: bold; }}
            QPushButton:hover {{ background: #4ADE80; }}
        """)
        join_btn.clicked.connect(self._on_join)
        layout.addWidget(join_btn)
    
    def _on_join(self):
        if self.tabs.currentIndex() == 0:
            self.result_data = {"type": "invite", "code": self.invite_input.text().strip()}
        else:
            self.result_data = {
                "type": "direct",
                "host": self.host_input.text().strip(),
                "port": self.port_input.text().strip(),
                "password": self.password_input.text()
            }
        self.accept()


class InviteDialog(QDialog):
    """Davet oluşturma dialogu"""
    
    def __init__(self, room_name: str, invite_code: str, connection_str: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Arkadaşlarını Davet Et")
        self.setFixedSize(400, 300)
        self.setStyleSheet(f"background-color: {Colors.BG_PRIMARY}; color: {Colors.TEXT};")
        self._setup_ui(room_name, invite_code, connection_str)
    
    def _setup_ui(self, room_name, invite_code, connection_str):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)
        
        title = QLabel(f"📨 {room_name} - Davet")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)
        
        # Davet kodu
        layout.addWidget(QLabel("Davet Kodu:"))
        code_box = QLineEdit(invite_code)
        code_box.setReadOnly(True)
        code_box.setStyleSheet(f"""
            background: {Colors.BG_TERTIARY}; padding: 12px; border-radius: 4px;
            font-size: 18px; font-weight: bold; text-align: center;
        """)
        layout.addWidget(code_box)
        
        # Bağlantı bilgisi
        layout.addWidget(QLabel("veya Doğrudan Bağlantı:"))
        conn_box = QLineEdit(connection_str)
        conn_box.setReadOnly(True)
        conn_box.setStyleSheet(code_box.styleSheet())
        layout.addWidget(conn_box)
        
        layout.addStretch()
        
        close_btn = QPushButton("Tamam")
        close_btn.setStyleSheet(f"""
            QPushButton {{ background: {Colors.BLURPLE}; color: white;
                border: none; border-radius: 4px; padding: 10px; }}
        """)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


class ModeratorPanel(QDialog):
    """Moderatör kontrol paneli"""
    
    def __init__(self, room_info: dict, members: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚙️ Oda Yönetimi")
        self.setFixedSize(500, 500)
        self.setStyleSheet(f"background-color: {Colors.BG_PRIMARY}; color: {Colors.TEXT};")
        self._setup_ui(room_info, members)
    
    def _setup_ui(self, room_info, members):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Oda bilgisi
        info = QLabel(f"🏠 {room_info.get('name', 'Oda')} | Port: {room_info.get('port', '?')}")
        info.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(info)
        
        # Tabs
        tabs = QTabWidget()
        
        # Üyeler
        members_tab = QWidget()
        m_layout = QVBoxLayout(members_tab)
        self.member_list = QListWidget()
        self.member_list.setStyleSheet(f"background: {Colors.BG_SECONDARY}; border: none;")
        for m in members:
            self.member_list.addItem(f"👤 {m}")
        m_layout.addWidget(self.member_list)
        
        kick_btn = QPushButton("🚫 Seçili Üyeyi At")
        kick_btn.setStyleSheet(f"background: {Colors.RED}; color: white; padding: 8px; border-radius: 4px;")
        m_layout.addWidget(kick_btn)
        tabs.addTab(members_tab, "Üyeler")
        
        # Ayarlar
        settings_tab = QWidget()
        s_layout = QFormLayout(settings_tab)
        s_layout.addRow("Yeni Şifre:", QLineEdit())
        s_layout.addRow("Max Üye:", QSpinBox())
        tabs.addTab(settings_tab, "Ayarlar")
        
        layout.addWidget(tabs)
        
        close_btn = QPushButton("Kapat")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)
