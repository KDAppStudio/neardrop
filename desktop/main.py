"""
NearDrop — Desktop App (Windows)
PyQt6 UI wrapping the WiFi HTTP server.

Run:  python main.py
"""

import sys
import os
from pathlib import Path
from io import BytesIO

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QListWidget, QListWidgetItem,
    QSystemTrayIcon, QMenu, QFrame, QSizePolicy,
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtGui import QPixmap, QIcon, QFont, QColor, QPainter, QBrush

import qrcode
from server import ServerThread, get_local_ip, DEFAULT_PORT

# ── defaults ────────────────────────────────────────────────────────────────
DEFAULT_SAVE_DIR = str(Path.home() / "Pictures" / "NearDrop")
PORT = DEFAULT_PORT

# ── thread-safe signal bridge ────────────────────────────────────────────────
class _Signals(QObject):
    file_received = pyqtSignal(str, int)   # (file_path, size_bytes)


# ── helpers ──────────────────────────────────────────────────────────────────
def _make_tray_icon() -> QIcon:
    """Create a simple blue square icon programmatically."""
    px = QPixmap(32, 32)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QBrush(QColor("#3b82f6")))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(0, 0, 32, 32, 8, 8)
    p.end()
    return QIcon(px)


def _fmt_size(b: int) -> str:
    if b < 1024 * 1024:
        return f"{b / 1024:.1f} KB"
    return f"{b / (1024 * 1024):.1f} MB"


def _file_icon(path: str) -> str:
    ext = Path(path).suffix.lower()
    return "🎬" if ext in (".mp4", ".mov", ".avi", ".mkv", ".hevc") else "📷"


# ── main window ──────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.save_dir = Path(DEFAULT_SAVE_DIR)
        self.save_dir.mkdir(parents=True, exist_ok=True)

        self._signals = _Signals()
        self._signals.file_received.connect(self._on_file_received)
        self._server: ServerThread | None = None

        self.setWindowTitle("NearDrop")
        self.setMinimumWidth(480)
        self.setFixedWidth(480)
        self._apply_stylesheet()
        self._build_ui()
        self._build_tray()
        self._start_server()

    # ── stylesheet ────────────────────────────────────────────────────────────
    def _apply_stylesheet(self):
        self.setStyleSheet("""
            QMainWindow, QWidget#central {
                background: #f8fafc;
            }
            QLabel#title {
                font-size: 22px;
                font-weight: 700;
                color: #0f172a;
            }
            QFrame#card {
                background: white;
                border: 1px solid #e2e8f0;
                border-radius: 14px;
            }
            QFrame#folder_row {
                background: #f1f5f9;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
            }
            QListWidget {
                border: 1px solid #e2e8f0;
                border-radius: 10px;
                background: white;
                font-size: 12px;
                color: #374151;
            }
            QListWidget::item {
                padding: 9px 14px;
                border-bottom: 1px solid #f1f5f9;
            }
            QListWidget::item:selected {
                background: #eff6ff;
                color: #1d4ed8;
            }
            QPushButton#change_btn {
                background: #3b82f6;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton#change_btn:hover { background: #2563eb; }
            QPushButton#open_btn {
                background: white;
                color: #374151;
                border: 1px solid #d1d5db;
                border-radius: 9px;
                padding: 11px;
                font-size: 13px;
            }
            QPushButton#open_btn:hover { background: #f9fafb; }
        """)

    # ── UI build ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        # ── header ────────────────────────────────────────────────────────────
        title = QLabel("NearDrop")
        title.setObjectName("title")
        root.addWidget(title)

        self.status_lbl = QLabel("● Starting server…")
        self.status_lbl.setFont(QFont("Segoe UI", 10))
        self.status_lbl.setStyleSheet("color: #f59e0b;")
        root.addWidget(self.status_lbl)

        # ── QR code card ──────────────────────────────────────────────────────
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 20, 20, 16)
        card_layout.setSpacing(8)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.qr_lbl = QLabel("Generating…")
        self.qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_lbl.setFixedSize(220, 220)
        card_layout.addWidget(self.qr_lbl, alignment=Qt.AlignmentFlag.AlignHCenter)

        scan_hint = QLabel("Scan with your phone to connect")
        scan_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scan_hint.setStyleSheet("color: #6b7280; font-size: 12px;")
        card_layout.addWidget(scan_hint)

        self.url_lbl = QLabel()
        self.url_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.url_lbl.setStyleSheet(
            "color: #2563eb; font-family: 'Courier New'; font-size: 13px; font-weight: 700;"
        )
        self.url_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card_layout.addWidget(self.url_lbl)

        or_lbl = QLabel("or type the address above in your phone's browser")
        or_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        or_lbl.setStyleSheet("color: #9ca3af; font-size: 11px;")
        card_layout.addWidget(or_lbl)

        root.addWidget(card)

        # ── save folder row ───────────────────────────────────────────────────
        folder_row = QFrame()
        folder_row.setObjectName("folder_row")
        fr_layout = QHBoxLayout(folder_row)
        fr_layout.setContentsMargins(12, 10, 12, 10)
        fr_layout.setSpacing(8)

        folder_icon = QLabel("📁")
        folder_icon.setFixedWidth(22)
        fr_layout.addWidget(folder_icon)

        self.folder_lbl = QLabel(str(self.save_dir))
        self.folder_lbl.setStyleSheet("color: #374151; font-size: 11px;")
        self.folder_lbl.setWordWrap(True)
        self.folder_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        fr_layout.addWidget(self.folder_lbl)

        change_btn = QPushButton("Change")
        change_btn.setObjectName("change_btn")
        change_btn.setFixedWidth(72)
        change_btn.clicked.connect(self._change_folder)
        fr_layout.addWidget(change_btn)

        root.addWidget(folder_row)

        # ── recent files ──────────────────────────────────────────────────────
        files_hdr = QLabel("Recent Files")
        files_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a;")
        root.addWidget(files_hdr)

        self.files_list = QListWidget()
        self.files_list.setMaximumHeight(210)
        self.files_list.setSpacing(0)
        root.addWidget(self.files_list)

        # placeholder when empty
        self._empty_lbl = QLabel("No files received yet…")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setStyleSheet("color: #9ca3af; font-size: 12px; padding: 20px;")
        root.addWidget(self._empty_lbl)

        # ── open folder button ────────────────────────────────────────────────
        open_btn = QPushButton("📂  Open Save Folder")
        open_btn.setObjectName("open_btn")
        open_btn.clicked.connect(self._open_folder)
        root.addWidget(open_btn)

    # ── system tray ───────────────────────────────────────────────────────────
    def _build_tray(self):
        icon = _make_tray_icon()
        self.setWindowIcon(icon)

        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip("NearDrop — server running")

        menu = QMenu()
        menu.addAction("Show Window").triggered.connect(self._show_window)
        menu.addSeparator()
        menu.addAction("Quit").triggered.connect(QApplication.quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    # ── server ────────────────────────────────────────────────────────────────
    def _start_server(self):
        ip = get_local_ip()
        url = f"http://{ip}:{PORT}"

        self.url_lbl.setText(url)
        self._update_qr(url)
        self.status_lbl.setText(f"● Running  —  {ip}:{PORT}")
        self.status_lbl.setStyleSheet("color: #10b981; font-weight: 600;")

        def _callback(path, size):
            self._signals.file_received.emit(path, size)

        self._server = ServerThread(
            save_dir=self.save_dir,
            port=PORT,
            on_file_received=_callback,
        )
        self._server.start()

    def _update_qr(self, url: str):
        qr = qrcode.QRCode(version=1, box_size=8, border=3)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0f172a", back_color="white")

        buf = BytesIO()
        img.save(buf, format="PNG")

        px = QPixmap()
        px.loadFromData(buf.getvalue())
        px = px.scaled(
            220, 220,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.qr_lbl.setPixmap(px)

    # ── slots ─────────────────────────────────────────────────────────────────
    def _on_file_received(self, path: str, size_bytes: int):
        name = Path(path).name
        size_str = _fmt_size(size_bytes)
        icon = _file_icon(path)

        item = QListWidgetItem(f"  {icon}  {name}    {size_str}")
        item.setToolTip(path)
        self.files_list.insertItem(0, item)

        # keep max 50 entries
        while self.files_list.count() > 50:
            self.files_list.takeItem(self.files_list.count() - 1)

        # hide placeholder, show list
        self._empty_lbl.setVisible(False)
        self.files_list.setVisible(True)

        self._tray.showMessage(
            "File received",
            f"{name}  ({size_str})",
            QSystemTrayIcon.MessageIcon.Information,
            3000,
        )

    def _change_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Save Folder", str(self.save_dir)
        )
        if not folder:
            return
        self.save_dir = Path(folder)
        self.folder_lbl.setText(folder)

        # restart server with new folder
        if self._server:
            self._server.stop()
        self._start_server()

    def _open_folder(self):
        self.save_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(str(self.save_dir))

    def _show_window(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_window()

    # ── close → minimise to tray ──────────────────────────────────────────────
    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self._tray.showMessage(
            "NearDrop",
            "Minimised to tray — server still running.",
            QSystemTrayIcon.MessageIcon.Information,
            2500,
        )


# ── entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("NearDrop")
    app.setQuitOnLastWindowClosed(False)   # keep alive in tray

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
