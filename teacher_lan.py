#!/usr/bin/env python3
"""
Modern LAN Teaching Hub - Teacher Administrator Application
Powered by PySide6, PyZMQ, MSS, LZ4, and Zeroconf.

Prerequisites:
  pip install PySide6 mss lz4 pyzmq zeroconf psutil opencv-python numpy
"""

import sys
import os
import socket
import threading
import time
import json
import base64
import numpy as np
import cv2
import mss
import lz4.frame
import zmq
import psutil
from zeroconf import ServiceInfo, Zeroconf

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFrame, QLabel, QPushButton, QLineEdit, QScrollArea, QGridLayout,
    QComboBox, QFileDialog, QCheckBox, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QPoint, QObject
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QImage, QPixmap, QCursor, QIcon, QLinearGradient

# ==========================================
# CUSTOM VECTOR LOGO GENERATOR
# ==========================================
def create_app_icon(app_type="teacher", size=256):
    """Generates a professional high-fidelity vector icon dynamically."""
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    
    # Draw dark circular background plate with soft borders
    glow_brush = QBrush(QColor(15, 23, 42))  # slate-900 depth
    painter.setBrush(glow_brush)
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(0, 0, size, size, size * 0.22, size * 0.22)
    
    # Base gradient setup
    gradient = QLinearGradient(0, size * 0.1, size, size * 0.9)
    if app_type == "teacher":
        gradient.setColorAt(0.0, QColor(59, 130, 246))  # Royal Blue
        gradient.setColorAt(1.0, QColor(16, 185, 129))  # Connect Emerald
    else:
        gradient.setColorAt(0.0, QColor(244, 63, 94))   # Rose
        gradient.setColorAt(1.0, QColor(249, 115, 22))  # Orange
        
    pen = QPen(QBrush(gradient), max(3.0, size / 14))
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    
    if app_type == "teacher":
        margin = size * 0.22
        # Main orbit ring
        painter.drawEllipse(margin, margin, size - 2*margin, size - 2*margin)
        
        # Center server/teacher nodes
        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.NoPen)
        core_r = size * 0.13
        painter.drawEllipse(size/2 - core_r, size/2 - core_r, core_r*2, core_r*2)
        
        # Connection satellites (top, bottom, left, right status points)
        sat_r = size * 0.05
        painter.drawEllipse(size/2 - sat_r, margin - sat_r, sat_r*2, sat_r*2)
        painter.drawEllipse(size/2 - sat_r, size - margin - sat_r, sat_r*2, sat_r*2)
        painter.drawEllipse(margin - sat_r, size/2 - sat_r, sat_r*2, sat_r*2)
        painter.drawEllipse(size - margin - sat_r, size/2 - sat_r, sat_r*2, sat_r*2)
    else:
        margin = size * 0.25
        # Screen frame
        painter.drawRoundedRect(margin, margin + size*0.02, size - 2*margin, size - 2.2*margin, size*0.06, size*0.06)
        
        # Live antenna line / network nodes inside the screen
        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(size/2 - size*0.05, size/2 - size*0.07, size*0.1, size*0.1)
        
        # Monitor stand
        painter.setPen(pen)
        painter.drawLine(size*0.4, size*0.75, size*0.45, size*0.82)
        painter.drawLine(size*0.6, size*0.75, size*0.55, size*0.82)
        painter.drawRoundedRect(size*0.3, size*0.82, size*0.4, size*0.04, size*0.02, size*0.02)
        
    painter.end()
    return QPixmap.fromImage(image)


# ==========================================
# CUSTOM FRAMELESS TITLE BAR COMPONENT
# ==========================================
class CustomTitleBar(QWidget):
    def __init__(self, parent, title="", app_type="teacher", has_maximize=True):
        super().__init__(parent)
        self.parent = parent
        self.has_maximize = has_maximize
        self.dragging = False
        self.drag_position = QPoint()
        
        self.setFixedHeight(44)
        border_clr = "#10b981" if app_type == "teacher" else "#f43f5e"
        
        self.setStyleSheet(f"""
            QWidget {{
                background-color: #0f172a;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }}
            QLabel {{
                font-family: 'Inter', system-ui, sans-serif;
                font-size: 11px;
                font-weight: 700;
                color: #e2e8f0;
                border: none;
                background: transparent;
                letter-spacing: 0.5px;
            }}
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 4px;
                color: #64748b;
                font-size: 11px;
                font-family: 'Segoe UI', Arial, sans-serif;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.06);
                color: #f1f5f9;
            }}
            QPushButton#close_btn:hover {{
                background-color: #ef4444;
                color: #ffffff;
            }}
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 0, 10, 0)
        layout.setSpacing(6)
        
        self.logo_lbl = QLabel()
        self.logo_lbl.setFixedSize(22, 22)
        self.logo_lbl.setScaledContents(True)
        self.logo_lbl.setPixmap(create_app_icon(app_type, 64))
        layout.addWidget(self.logo_lbl)
        
        layout.addSpacing(4)
        
        self.status_light = QLabel("●")
        self.status_light.setStyleSheet(f"color: {border_clr}; font-size: 13px; font-weight: bold; background: transparent;")
        layout.addWidget(self.status_light)
        
        self.title_lbl = QLabel(title.upper())
        layout.addWidget(self.title_lbl)
        
        layout.addStretch()
        
        self.min_btn = QPushButton("—")
        self.min_btn.setFixedSize(36, 26)
        self.min_btn.clicked.connect(self.parent.showMinimized)
        layout.addWidget(self.min_btn)
        
        if self.has_maximize:
            self.max_btn = QPushButton("❐")
            self.max_btn.setFixedSize(36, 26)
            self.max_btn.clicked.connect(self.toggle_maximize)
            layout.addWidget(self.max_btn)
            
        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("close_btn")
        self.close_btn.setFixedSize(36, 26)
        self.close_btn.clicked.connect(self.parent.close)
        layout.addWidget(self.close_btn)
        
    def toggle_maximize(self):
        if self.parent.isMaximized():
            self.parent.showNormal()
        else:
            self.parent.showMaximized()
            
    def mouseDoubleClickEvent(self, event):
        if self.has_maximize and event.button() == Qt.LeftButton:
            self.toggle_maximize()
            event.accept()
            
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.drag_position = event.globalPosition().toPoint() - self.parent.frameGeometry().topLeft()
            event.accept()
            
    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.dragging:
            self.parent.move(event.globalPosition().toPoint() - self.drag_position)
            event.accept()
            
    def mouseReleaseEvent(self, event):
        self.dragging = False


# ==========================================
# DOUBLE-CLICKABLE VIEWPORT DETECTOR
# ==========================================
class DoubleClickableLabel(QLabel):
    double_clicked = Signal()
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit()
            event.accept()


# ==========================================
# FULLSCREEN MONITOR DIALOG FOR TEACHER
# ==========================================
class FullscreenStudentViewerWindow(QWidget):
    def __init__(self, main_dashboard):
        super().__init__()
        self.main_dashboard = main_dashboard
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setCursor(Qt.BlankCursor) # Cinema Mode
        self.setStyleSheet("background-color: #020617;")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.lbl = QLabel()
        self.lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl)
        
        self.hint = QLabel("PRESS 'ESC' OR DOUBLE-CLICK TO EXIT OBSERVATION FULLSCREEN", self)
        self.hint.setStyleSheet("color: rgba(255, 255, 255, 0.4); font-size: 13px; background: transparent; font-family: 'Segoe UI'; font-weight: bold;")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setGeometry(0, 15, 1920, 30)
        QTimer.singleShot(4000, self.hint.hide)
        
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.hint.setGeometry(0, 15, self.width(), 30)
        self.update_frame()
        
    def update_frame(self, pix=None):
        if pix is None:
            pix = self.main_dashboard.last_student_pixmap
            
        if pix and not pix.isNull():
            scaled = pix.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.lbl.setPixmap(scaled)
        else:
            self.lbl.setText("📡 Waiting for Remote Desktop Feed stream...")
            self.lbl.setStyleSheet("color: #64748b; font-size: 18px; font-weight: bold;")
            
    def mouseDoubleClickEvent(self, event):
        self.close()
        
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


# ==========================================
# 1. THREAD-SAFE QT SIGNAL MANAGERS
# ==========================================
class HubSignals(QObject):
    student_joined = Signal(str, str, str, bool)    # uuid, name, ip, screen_perm
    student_heartbeat = Signal(str, bool)          # uuid, screen_perm
    student_left = Signal(str)                     # uuid
    student_screen_frame = Signal(str, QImage)     # uuid, image
    stats_updated = Signal(float, float)           # cpu, ram

# ==========================================
# 2. LAN DISCOVERY AGENT (mDNS / Zeroconf)
# ==========================================
class LANDiscovery:
    def __init__(self):
        self.zeroconf = Zeroconf()
        self.info = None

    def advertise_teacher(self, port, room_code):
        self.stop_advertising()
        desc = {'path': '/teacher', 'room': room_code}
        local_ip = self.get_local_ip()
        
        self.info = ServiceInfo(
            "_lan-teach._tcp.local.",
            f"{room_code}._lan-teach._tcp.local.",
            addresses=[socket.inet_aton(local_ip)],
            port=port,
            properties=desc,
        )
        self.zeroconf.register_service(self.info)

    def stop_advertising(self):
        if self.info:
            try:
                self.zeroconf.unregister_service(self.info)
            except Exception:
                pass
            self.info = None

    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def close(self):
        self.stop_advertising()
        self.zeroconf.close()


# ==========================================
# 3. HIGH SPEED BROADCASTER WITH CURSOR
# ==========================================
class TeacherStreamer:
    def __init__(self, host='0.0.0.0', port=5555):
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.PUB)
        self.socket.set_hwm(5)
        self.socket.bind(f"tcp://{host}:{port}")
        self.running = False
        self.quality = 80
        self.fps = 30
        self.scale_factor = 0.80
        self.monitor_index = 1  # 1 is primary monitor by default

    def set_config(self, quality_mode="High", fps=30):
        self.fps = fps
        if quality_mode == "Low":
            self.quality = 45
            self.scale_factor = 0.5
        elif quality_mode == "Medium":
            self.quality = 65
            self.scale_factor = 0.7
        elif quality_mode == "High":
            self.quality = 80
            self.scale_factor = 0.9
        elif quality_mode == "Ultra":
            self.quality = 95
            self.scale_factor = 1.0

    def set_monitor(self, index):
        self.monitor_index = index

    def start(self):
        if not self.running:
            self.running = True
            threading.Thread(target=self._stream_loop, daemon=True).start()

    def stop(self):
        self.running = False

    def _stream_loop(self):
        interval = 1.0 / self.fps
        with mss.mss() as sct:
            while self.running:
                start_time = time.time()
                
                # Fetch selected monitor details dynamically (handles physical changes gracefully)
                idx = self.monitor_index
                if idx < len(sct.monitors):
                    monitor = sct.monitors[idx]
                else:
                    monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                
                # 1. Capture Desktop Frame
                screenshot = sct.grab(monitor)
                img = np.array(screenshot)
                img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                
                # 2. Render Presenter's Mouse Cursor as a premium standard arrow with outer ring highlight
                cursor_pos = QCursor.pos()
                rx = cursor_pos.x() - monitor['left']
                ry = cursor_pos.y() - monitor['top']
                
                if 0 <= rx < monitor['width'] and 0 <= ry < monitor['height']:
                    # Draw a nice modern blue highlight halo underneath the cursor arrow for premium visibility
                    cv2.circle(img, (rx, ry), 12, (59, 130, 246), -1)      # High-contrast highlight halo
                    cv2.circle(img, (rx, ry), 14, (255, 255, 255), 2)      # Soft white outer ring
                    
                    # Classic white mouse cursor arrow shape with a crisp dark outline
                    arrow_vertices = np.array([
                        [rx, ry],
                        [rx, ry + 16],
                        [rx + 4, ry + 12],
                        [rx + 8, ry + 20],
                        [rx + 11, ry + 18],
                        [rx + 7, ry + 10],
                        [rx + 12, ry + 10]
                    ], np.int32)
                    
                    # Crisp white fill inside the arrow
                    cv2.fillPoly(img, [arrow_vertices], (255, 255, 255))
                    # Thin dark high-contrast vector border
                    cv2.polylines(img, [arrow_vertices], True, (15, 23, 42), 1)
                
                # 3. Resize DownScale
                if self.scale_factor < 1.0:
                    w = int(img.shape[1] * self.scale_factor)
                    h = int(img.shape[0] * self.scale_factor)
                    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)

                # 4. LZ4 compression
                _, buffer = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
                compressed = lz4.frame.compress(buffer)
                
                try:
                    self.socket.send(compressed)
                except Exception:
                    pass

                elapsed = time.time() - start_time
                wait_time = max(0.001, interval - elapsed)
                time.sleep(wait_time)


# ==========================================
# 4. ZMQ ROUTER COMMANDS CONTROL HUB
# ==========================================
class ControlHubThread(threading.Thread):
    def __init__(self, signals, host="0.0.0.0", port=5556):
        super().__init__(daemon=True)
        self.signals = signals
        self.host = host
        self.port = port
        self.running = False
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.ROUTER)
        self.socket.bind(f"tcp://{self.host}:{self.port}")

    def run(self):
        self.running = True
        while self.running:
            try:
                # Receive multi-part frame identity + message
                parts = self.socket.recv_multipart(flags=zmq.NOBLOCK)
                if not parts or len(parts) < 2:
                    continue
                identity = parts[0]
                message_bytes = parts[-1]
                msg_str = message_bytes.decode('utf-8')
                msg = json.loads(msg_str)
                uuid_str = identity.hex()

                if msg["type"] == "JOIN":
                    self.signals.student_joined.emit(uuid_str, msg["name"], msg.get("ip", "Unknown"), msg.get("perm", False))
                    # Respond approval
                    ack = {"type": "JOIN_ACK", "status": "approved"}
                    self.socket.send_multipart([identity, json.dumps(ack).encode('utf-8')])

                elif msg["type"] == "HEARTBEAT":
                    self.signals.student_heartbeat.emit(uuid_str, msg.get("perm", False))

                elif msg["type"] == "SCREEN_RESP":
                    img_data = base64.b64decode(msg["data"])
                    raw_jpeg = lz4.frame.decompress(img_data)
                    np_arr = np.frombuffer(raw_jpeg, dtype=np.uint8)
                    img_cv = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                    if img_cv is not None:
                        img_rgb = cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB)
                        h, w, ch = img_rgb.shape
                        q_img = QImage(img_rgb.data, w, h, ch * w, QImage.Format_RGB888)
                        self.signals.student_screen_frame.emit(uuid_str, q_img.copy())

            except zmq.Again:
                time.sleep(0.05)
            except Exception as e:
                time.sleep(0.05)

    def send_command(self, uuid_hex, payload):
        try:
            identity = bytes.fromhex(uuid_hex)
            self.socket.send_multipart([identity, json.dumps(payload).encode('utf-8')])
        except Exception:
            pass

    def stop(self):
        self.running = False
        self.socket.close()
        self.context.term()


# ==========================================
# 5. DRAWING CANVAS / ANNOTATOR WIDGET
# ==========================================
class DrawingOverlay(QWidget):
    def __init__(self, parent=None, is_standalone=False):
        super().__init__(parent)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.is_standalone = is_standalone
        self.bg_mode = "transparent" # "transparent", "black", "white"
        self.tool = "pen" # "pen", "highlighter", "eraser"
        
        self.drawing = False
        self.lines = [] # list of (list of QPoint, QColor, width)
        self.current_line = []
        
        # Pen (Writing tool) parameters
        self.pen_color = QColor(244, 63, 94) # Rose Red
        self.pen_width = 4
        
        # Highlighter (Explaining tool) parameters - beautiful semi-transparent gold glow
        self.hl_color = QColor(234, 179, 8, 120)
        self.hl_width = 18
        
        self.setMouseTracking(True)
        self.init_ui()

    def init_ui(self):
        # Create a floating horizontal toolbar
        self.toolbar = QFrame(self)
        self.toolbar.setObjectName("DrawingToolbar")
        self.toolbar.setStyleSheet("""
            #DrawingToolbar {
                background-color: rgba(15, 23, 42, 0.95);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 10px;
            }
            QPushButton {
                background-color: transparent;
                color: #cbd5e1;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
                color: white;
            }
            QPushButton[active="true"] {
                background-color: #2563eb;
                color: white;
            }
            QLabel {
                color: #94a3b8;
                font-size: 10px;
                font-weight: bold;
                padding: 0 4px;
            }
        """)
        
        lay = QHBoxLayout(self.toolbar)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(6)
        
        title = QLabel("🎨 BOARD TOOLS:")
        lay.addWidget(title)
        
        self.btn_pen = QPushButton("🖊️ Write")
        self.btn_pen.clicked.connect(lambda: self.set_tool("pen"))
        self.btn_pen.setProperty("active", "true")
        lay.addWidget(self.btn_pen)
        
        self.btn_hl = QPushButton("💡 Explain")
        self.btn_hl.clicked.connect(lambda: self.set_tool("highlighter"))
        self.btn_hl.setProperty("active", "false")
        lay.addWidget(self.btn_hl)
        
        self.btn_eraser = QPushButton("🧽 Eraser")
        self.btn_eraser.clicked.connect(lambda: self.set_tool("eraser"))
        self.btn_eraser.setProperty("active", "false")
        lay.addWidget(self.btn_eraser)
        
        lay.addWidget(QLabel("|"))
        
        self.btn_bg = QPushButton("🌓 Canvas Background")
        self.btn_bg.clicked.connect(self.toggle_background)
        lay.addWidget(self.btn_bg)
        
        self.btn_undo = QPushButton("↩️ Undo")
        self.btn_undo.clicked.connect(self.undo)
        lay.addWidget(self.btn_undo)
        
        self.btn_clear = QPushButton("🗑️ Clear")
        self.btn_clear.clicked.connect(self.clear)
        lay.addWidget(self.btn_clear)
        
        lay.addWidget(QLabel("|"))
        
        self.btn_exit = QPushButton("❌ Exit")
        self.btn_exit.clicked.connect(self.close_canvas)
        lay.addWidget(self.btn_exit)
        
        self.toolbar.adjustSize()
        self.position_toolbar()

    def position_toolbar(self):
        tw = self.toolbar.width()
        th = self.toolbar.height()
        self.toolbar.setGeometry((self.width() - tw) // 2, 12, tw, th)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.position_toolbar()

    def set_tool(self, tool_name):
        self.tool = tool_name
        
        # Update active states for styles
        self.btn_pen.setProperty("active", "true" if tool_name == "pen" else "false")
        self.btn_hl.setProperty("active", "true" if tool_name == "highlighter" else "false")
        self.btn_eraser.setProperty("active", "true" if tool_name == "eraser" else "false")
        
        # Force stylesheet updates
        self.btn_pen.style().unpolish(self.btn_pen)
        self.btn_pen.style().polish(self.btn_pen)
        self.btn_hl.style().unpolish(self.btn_hl)
        self.btn_hl.style().polish(self.btn_hl)
        self.btn_eraser.style().unpolish(self.btn_eraser)
        self.btn_eraser.style().polish(self.btn_eraser)
        
        if tool_name == "eraser":
            self.setCursor(Qt.PointingHandCursor)
        elif tool_name == "highlighter":
            self.setCursor(Qt.SizeAllCursor)
        else:
            self.setCursor(Qt.CrossCursor)
            
        self.update()

    def toggle_background(self):
        # Cylce through transparent -> black -> white
        if self.bg_mode == "transparent":
            self.bg_mode = "black"
        elif self.bg_mode == "black":
            self.bg_mode = "white"
        else:
            self.bg_mode = "transparent"
        self.update()

    def clear(self):
        self.lines = []
        self.update()

    def undo(self):
        if self.lines:
            self.lines.pop()
            self.update()

    def close_canvas(self):
        self.close()
        if self.is_standalone and self.parent():
            try:
                self.parent().close()
            except Exception:
                pass

    def erase_strokes_near(self, pos):
        px, py = pos.x(), pos.y()
        threshold_sq = 625 # 25px * 25px tolerance for easy stroke removal
        
        new_lines = []
        for line, color, width in self.lines:
            is_close = False
            for pt in line:
                dx = pt.x() - px
                dy = pt.y() - py
                if dx*dx + dy*dy < threshold_sq:
                    is_close = True
                    break
            if not is_close:
                new_lines.append((line, color, width))
                
        if len(new_lines) != len(self.lines):
            self.lines = new_lines
            self.update()

    def mousePressEvent(self, event):
        # Ignore clicks inside toolbar boundaries to allow button clicks
        if self.toolbar.geometry().contains(event.position().toPoint()):
            event.ignore()
            return
            
        if event.button() == Qt.LeftButton:
            self.drawing = True
            pos = event.position().toPoint()
            if self.tool == "eraser":
                self.erase_strokes_near(pos)
            else:
                self.current_line = [pos]
            self.update()

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and self.drawing:
            pos = event.position().toPoint()
            if self.tool == "eraser":
                self.erase_strokes_near(pos)
            else:
                self.current_line.append(pos)
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.drawing:
            self.drawing = False
            if self.tool == "eraser":
                pass
            else:
                color = self.pen_color if self.tool == "pen" else self.hl_color
                width = self.pen_width if self.tool == "pen" else self.hl_width
                self.lines.append((list(self.current_line), color, width))
                self.current_line = []
            self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close_canvas()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        if self.bg_mode == "black":
            painter.fillRect(self.rect(), QColor(11, 15, 25))
        elif self.bg_mode == "white":
            painter.fillRect(self.rect(), QColor(248, 250, 252))
            
        for line, color, width in self.lines:
            pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            for i in range(len(line) - 1):
                painter.drawLine(line[i], line[i+1])
                
        if len(self.current_line) > 1:
            color = self.pen_color if self.tool == "pen" else self.hl_color
            width = self.pen_width if self.tool == "pen" else self.hl_width
            pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            for i in range(len(self.current_line) - 1):
                painter.drawLine(self.current_line[i], self.current_line[i+1])


# ==========================================
# 6. TEACHER DASHBOARD GUI WINDOW
# ==========================================
class TeacherDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Modern LAN Teaching Hub - Teacher Administration Console")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowIcon(QIcon(create_app_icon("teacher", 256)))
        self.resize(1300, 850)

        # Internal registries
        self.room_code = "ROOM-786"
        self.students = {}  # uuid -> {name, ip, perm_status, last_seen, card_widget}
        self.active_monitored_uuid = None
        self.last_student_pixmap = None
        self.remote_fullscreen_win = None

        # Sockets & Threading setup
        self.hub_signals = HubSignals()
        self.hub_signals.student_joined.connect(self.on_student_joined)
        self.hub_signals.student_heartbeat.connect(self.on_student_heartbeat)
        self.hub_signals.student_left.connect(self.on_student_left)
        self.hub_signals.student_screen_frame.connect(self.on_student_frame)

        self.discovery = LANDiscovery()
        self.streamer = TeacherStreamer()
        self.control_hub = ControlHubThread(self.hub_signals)

        # Whiteboard reference
        self.whiteboard = None

        self.init_theme()
        self.init_layout()

        # Monitoring timers
        self.reaper_timer = QTimer()
        self.reaper_timer.timeout.connect(self.prune_disconnected_students)
        self.reaper_timer.start(1500)

        self.stats_timer = QTimer()
        self.stats_timer.timeout.connect(self.update_telemetries)
        self.stats_timer.start(1000)

        # Standard initial advertisement
        self.start_hub_node()

    def init_theme(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0f172a;
                font-family: 'Inter', system-ui, sans-serif;
            }
            #OuterContainer {
                border: 1px solid #1e293b;
                background-color: #0f172a;
            }
            QLabel {
                color: #e2e8f0;
            }
            #Sidebar {
                background-color: rgba(30, 41, 59, 0.45);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }
            #MainContainer {
                background-color: #0b0f19;
            }
            #GlassCard {
                background-color: rgba(255, 255, 255, 0.04);
                border-radius: 12px;
                border: 1px solid rgba(255, 255, 255, 0.08);
                padding: 12px;
            }
            #ActiveBanner {
                background-color: rgba(59, 130, 246, 0.1);
                border: 1px solid rgba(59, 130, 246, 0.2);
                border-radius: 10px;
                padding: 8px 12px;
            }
            QPushButton {
                background-color: #2563eb;
                color: white;
                border-radius: 8px;
                padding: 8px 15px;
                font-weight: bold;
                font-size: 12px;
                border: none;
            }
            QPushButton:hover {
                background-color: #3b82f6;
            }
            QPushButton:pressed {
                background-color: #1d4ed8;
            }
            #StopBtn {
                background-color: #ef4444;
            }
            #StopBtn:hover {
                background-color: #f43f5e;
            }
            #ActionBtn {
                background-color: rgba(255, 255, 255, 0.1);
                color: #cbd5e1;
                border: 1px solid rgba(255, 255, 255, 0.1);
            }
            #ActionBtn:hover {
                background-color: rgba(255, 255, 255, 0.2);
            }
            QLineEdit, QComboBox {
                background-color: #1e293b;
                color: #f1f5f9;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 6px 10px;
            }
            /* Dark styled premium readable QMessageBox and dialog popups */
            QMessageBox, QDialog {
                background-color: #0f172a;
                border: 1px solid #1e293b;
            }
            QMessageBox QLabel, QDialog QLabel {
                color: #f1f5f9;
                font-size: 13px;
                font-weight: 500;
                min-width: 250px;
            }
            QMessageBox QPushButton, QDialog QPushButton {
                background-color: #2563eb;
                color: white;
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 11px;
                font-weight: bold;
                min-width: 75px;
            }
            QMessageBox QPushButton:hover, QDialog QPushButton:hover {
                background-color: #3b82f6;
            }
        """)

    def init_layout(self):
        outer_widget = QWidget()
        outer_widget.setObjectName("OuterContainer")
        self.setCentralWidget(outer_widget)
        outer_layout = QVBoxLayout(outer_widget)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # Elegant Custom TitleBar added
        title_bar = CustomTitleBar(self, title="Modern LAN Teaching Hub - Teacher Administration Console", app_type="teacher")
        outer_layout.addWidget(title_bar)

        container = QWidget()
        container.setObjectName("MainContainer")
        outer_layout.addWidget(container)

        main_layout = QHBoxLayout(container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. COLLAPSIBLE LEFT SIDEBAR
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(270)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(15, 20, 15, 20)
        side_layout.setSpacing(15)

        # Logo Header
        logo_area = QVBoxLayout()
        logo_title = QLabel("TEACHER DESK")
        logo_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #3b82f6; letter-spacing: 1px;")
        logo_area.addWidget(logo_title)
        logo_sub = QLabel("● Real-Time Interactive Controller")
        logo_sub.setStyleSheet("font-size: 11px; color: #10b981; font-weight: 600;")
        logo_area.addWidget(logo_sub)
        side_layout.addLayout(logo_area)

        # Custom Session Code Creator (Requirement 1)
        code_box = QFrame()
        code_box.setObjectName("GlassCard")
        cb_lay = QVBoxLayout(code_box)
        cb_lay.addWidget(QLabel("<b>Room Session Configuration</b>"))
        
        self.txt_room_code = QLineEdit(self.room_code)
        self.txt_room_code.setPlaceholderText("Set Room Code (e.g. ROOM-786)")
        cb_lay.addWidget(self.txt_room_code)
        
        btn_apply_code = QPushButton("Publish Session Code")
        btn_apply_code.setObjectName("ActionBtn")
        btn_apply_code.clicked.connect(self.apply_custom_room_code)
        cb_lay.addWidget(btn_apply_code)
        side_layout.addWidget(code_box)

        # Streaming Controls
        stream_grp = QFrame()
        stream_grp.setObjectName("GlassCard")
        st_lay = QVBoxLayout(stream_grp)
        st_lay.addWidget(QLabel("<b>Screen Streaming Controls</b>"))
        
        lbl_sc = QLabel("<font color='#94a3b8'>Select Monitor / Display Source:</font>")
        lbl_sc.setStyleSheet("font-size: 11px;")
        st_lay.addWidget(lbl_sc)
        self.cb_screen = QComboBox()
        try:
            with mss.mss() as sct:
                count = len(sct.monitors)
                if count > 1:
                    self.cb_screen.addItem("🖥️ Unified Desktop", 0)
                    for i in range(1, count):
                        self.cb_screen.addItem(f"🖥️ Monitor {i} (Primary)" if i == 1 else f"🖥️ Monitor {i}", i)
                else:
                    self.cb_screen.addItem("🖥️ Primary Monitor", 1)
        except Exception:
            self.cb_screen.addItem("🖥️ Primary Monitor", 1)
        self.cb_screen.currentIndexChanged.connect(self.screen_source_changed)
        st_lay.addWidget(self.cb_screen)
        
        self.btn_cast = QPushButton("🖥️ Start Screen Share & Draw")
        self.btn_cast.clicked.connect(self.toggle_stream_share)
        st_lay.addWidget(self.btn_cast)

        self.btn_board = QPushButton("🎨 Launch Digital Board")
        self.btn_board.setObjectName("ActionBtn")
        self.btn_board.clicked.connect(self.toggle_whiteboard)
        st_lay.addWidget(self.btn_board)
        side_layout.addWidget(stream_grp)

        # Video Tuning Settings
        tune_grp = QFrame()
        tune_grp.setObjectName("GlassCard")
        tu_lay = QVBoxLayout(tune_grp)
        tu_lay.addWidget(QLabel("<b>Fluidity Quality Modes</b>"))
        
        self.cb_qual = QComboBox()
        self.cb_qual.addItems(["Low", "Medium", "High", "Ultra"])
        self.cb_qual.setCurrentText("High")
        self.cb_qual.currentTextChanged.connect(self.config_changed)
        tu_lay.addWidget(self.cb_qual)

        self.cb_fps = QComboBox()
        self.cb_fps.addItems(["15 FPS", "30 FPS", "60 FPS"])
        self.cb_fps.setCurrentText("30 FPS")
        self.cb_fps.currentTextChanged.connect(self.config_changed)
        tu_lay.addWidget(self.cb_fps)
        side_layout.addWidget(tune_grp)

        side_layout.addStretch()

        # Telemetries System Indicators
        self.lbl_cpu_tele = QLabel("Device CPU Load: --")
        self.lbl_ram_tele = QLabel("RAM Load: --")
        self.lbl_client_count = QLabel("Active Peers: 0 Synerged")
        self.lbl_cpu_tele.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lbl_ram_tele.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lbl_client_count.setStyleSheet("font-size: 12px; font-weight: bold; color: #f59e0b;")
        
        side_layout.addWidget(self.lbl_cpu_tele)
        side_layout.addWidget(self.lbl_ram_tele)
        side_layout.addWidget(self.lbl_client_count)

        main_layout.addWidget(sidebar)

        # 2. CENTRAL ACTIVE WORKSPACE CONTAINER
        workspace = QFrame()
        workspace.setObjectName("MainContainer")
        work_lay = QVBoxLayout(workspace)
        work_lay.setContentsMargins(25, 25, 25, 25)

        # Status Strip Header
        head_lay = QHBoxLayout()
        self.lbl_hub_status = QLabel("Server Online and Sync Active")
        self.lbl_hub_status.setStyleSheet("font-size: 18px; font-weight: bold; color: #f8fafc;")
        head_lay.addWidget(self.lbl_hub_status)
        head_lay.addStretch()
        
        self.ban_cast_flag = QLabel("📡 STREAM OFF")
        self.ban_cast_flag.setObjectName("ActiveBanner")
        self.ban_cast_flag.setStyleSheet("color: #a1a1aa; font-weight: bold; font-size: 11px;")
        head_lay.addWidget(self.ban_cast_flag)
        work_lay.addLayout(head_lay)

        work_lay.addSpacing(15)

        # Left/Right Split Workspace panels
        panels_lay = QHBoxLayout()
        panels_lay.setSpacing(20)

        # Left Panel - Real-time Connected Lab Grid (Requirements 2, 3, 5)
        left_grid_col = QVBoxLayout()
        
        header_bar_lay = QHBoxLayout()
        header_title_lbl = QLabel("<b>STUDENT COMPUTERS REGISTRY</b> (Active Sync Queue)")
        header_bar_lay.addWidget(header_title_lbl)
        
        self.btn_broadcast_file = QPushButton("📤 Broadcast File to All Students")
        self.btn_broadcast_file.setObjectName("ActionBtn")
        self.btn_broadcast_file.setFixedWidth(200)
        self.btn_broadcast_file.clicked.connect(self.trigger_share_file_all)
        header_bar_lay.addWidget(self.btn_broadcast_file)
        
        left_grid_col.addLayout(header_bar_lay)
        
        scroll_grid = QScrollArea()
        scroll_grid.setWidgetResizable(True)
        scroll_grid.setStyleSheet("background: transparent; border: none;")
        
        self.grid_container = QWidget()
        self.grid_container.setStyleSheet("background: transparent;")
        self.students_grid = QGridLayout(self.grid_container)
        self.students_grid.setSpacing(15)
        self.students_grid.setContentsMargins(0, 0, 0, 0)
        self.students_grid.setAlignment(Qt.AlignTop | Qt.AlignLeft) # Left align top cards beautifully
        
        scroll_grid.setWidget(self.grid_container)
        left_grid_col.addWidget(scroll_grid)
        panels_lay.addLayout(left_grid_col, stretch=5)

        # Right Panel - Live Monitor Feed viewport for requested student screen (Requirement 3, 9)
        self.right_monitor = QFrame()
        self.right_monitor.setObjectName("GlassCard")
        self.right_monitor.setMinimumWidth(320)
        self.right_monitor.setMaximumWidth(450)
        
        monitor_lay = QVBoxLayout(self.right_monitor)
        
        monitor_title = QLabel("💻 REMOTE SCREEN LIVE MONITOR")
        monitor_title.setStyleSheet("font-size: 12px; font-weight: bold; color: #60a5fa;")
        monitor_lay.addWidget(monitor_title)
        
        self.lbl_monitor_stat = QLabel("Select a student to acquire desk mirror stream")
        self.lbl_monitor_stat.setStyleSheet("font-size: 11px; color: #a1a1aa; italic: true;")
        monitor_lay.addWidget(self.lbl_monitor_stat)

        # Screensholder Panel
        self.img_student_viewport = DoubleClickableLabel()
        self.img_student_viewport.setAlignment(Qt.AlignCenter)
        self.img_student_viewport.setStyleSheet("background-color: #030712; border-radius: 8px; border: 1px dashed rgba(255,255,255,0.15);")
        self.img_student_viewport.setMinimumHeight(240)
        self.img_student_viewport.setToolTip("Double-click this screen to open Cinema Fullscreen view!")
        self.img_student_viewport.double_clicked.connect(self.toggle_remote_observation_fullscreen)
        monitor_lay.addWidget(self.img_student_viewport)

        self.btn_full_monitor = QPushButton("🔍 Fullscreen Observation")
        self.btn_full_monitor.setObjectName("ActionBtn")
        self.btn_full_monitor.clicked.connect(self.toggle_remote_observation_fullscreen)
        self.btn_full_monitor.setEnabled(False)
        monitor_lay.addWidget(self.btn_full_monitor)

        self.btn_stop_monitor = QPushButton("Close Remote Observation Feed")
        self.btn_stop_monitor.setObjectName("StopBtn")
        self.btn_stop_monitor.clicked.connect(self.close_remote_monitoring)
        self.btn_stop_monitor.setEnabled(False)
        monitor_lay.addWidget(self.btn_stop_monitor)

        panels_lay.addWidget(self.right_monitor, stretch=3)

        work_lay.addLayout(panels_lay)
        main_layout.addWidget(workspace)

    def start_hub_node(self):
        # Fire LAN Discovery & Streaming engines
        self.discovery.advertise_teacher(5555, self.room_code)
        self.control_hub.start()

    # ==========================================
    # REGISTRY MANAGEMENT & HEARTBEATS
    # ==========================================
    @Slot(str, str, str, bool)
    def on_student_joined(self, uuid_hex, name, ip, mask):
        if uuid_hex in self.students:
            # Drop old widget
            card = self.students[uuid_hex].get("card_widget")
            if card:
                card.setParent(None)

        self.students[uuid_hex] = {
            "name": name,
            "ip": ip,
            "perm": mask,
            "last_seen": time.time(),
            "card_widget": None
        }
        self.rebuild_students_matrix()

    @Slot(str, bool)
    def on_student_heartbeat(self, uuid_hex, mask):
        if uuid_hex in self.students:
            self.students[uuid_hex]["last_seen"] = time.time()
            # If student dynamically changes permissions, keep track
            if self.students[uuid_hex]["perm"] != mask:
                self.students[uuid_hex]["perm"] = mask
                self.rebuild_students_matrix()

    @Slot(str)
    def on_student_left(self, uuid_hex):
        if uuid_hex in self.students:
            card = self.students[uuid_hex].get("card_widget")
            if card:
                card.setParent(None)
            del self.students[uuid_hex]
            
            if self.active_monitored_uuid == uuid_hex:
                self.close_remote_monitoring()
            self.rebuild_students_matrix()

    def prune_disconnected_students(self):
        now = time.time()
        to_prune = []
        for uuid_hex, dat in self.students.items():
            if now - dat["last_seen"] > 4.5: # 4.5 seconds threshold
                to_prune.append(uuid_hex)

        for uuid_hex in to_prune:
            self.on_student_left(uuid_hex)

    # ==========================================
    # FILE SHARING CORE LOGIC (Requirement 5)
    # ==========================================
    def trigger_share_file(self, uuid_hex):
        if uuid_hex not in self.students:
            return
        
        student_name = self.students[uuid_hex]["name"]
        file_path, _ = QFileDialog.getOpenFileName(self, f"Select File to Send to {student_name}")
        if not file_path:
            return

        try:
            filename = os.path.basename(file_path)
            with open(file_path, "rb") as f:
                raw_bytes = f.read()

            # Pack raw file packet
            payload = base64.b64encode(raw_bytes).decode('utf-8')
            msg = {
                "type": "FILE_PACKET",
                "filename": filename,
                "data": payload
            }
            # Unicast targeted deployment to student pipeline via control socket router
            self.control_hub.send_command(uuid_hex, msg)
            QMessageBox.information(self, "Transfer Succeeded", f"Standard file '{filename}' was sent specifically to {student_name}.")
        except Exception as e:
            QMessageBox.critical(self, "Transfer Fatal Failure", f"Unicast pipeline collapsed. Details: {e}")

    # ==========================================
    # MONITORING MIRRORS CORE LOGIC (Requirement 3, 9)
    # ==========================================
    def trigger_share_file_all(self):
        if not self.students:
            QMessageBox.warning(self, "No Connected Students", "There are currently no connected student stations to broadcast to.")
            return

        file_path, _ = QFileDialog.getOpenFileName(self, "Select File to Broadcast to All Connected Students")
        if not file_path:
            return

        try:
            filename = os.path.basename(file_path)
            with open(file_path, "rb") as f:
                raw_bytes = f.read()

            # Pack raw file packet
            payload = base64.b64encode(raw_bytes).decode('utf-8')
            msg = {
                "type": "FILE_PACKET",
                "filename": filename,
                "data": payload
            }
            # Broadcast to all connected students
            count = 0
            for uuid_hex in list(self.students.keys()):
                self.control_hub.send_command(uuid_hex, msg)
                count += 1
                
            QMessageBox.information(self, "Broadcast Succeeded", f"Standard file '{filename}' was sent to all {count} active student stations.")
        except Exception as e:
            QMessageBox.critical(self, "Broadcast Fatal Failure", f"Bulk distribution collapsed. Details: {e}")

    # ==========================================
    # MONITORING MIRRORS CORE LOGIC (Requirement 3, 9)
    # ==========================================
    def toggle_remote_monitoring(self, uuid_hex):
        if uuid_hex not in self.students:
            return

        # Explicit screen authorization checking on teacher dashboard
        if not self.students[uuid_hex]["perm"]:
            QMessageBox.warning(self, "Permission Refused", f"Student '{self.students[uuid_hex]['name']}' has checked off/denied screen view permission request.")
            return

        # Turn active monitors request on
        if self.active_monitored_uuid:
            # Terminate current screen request
            self.control_hub.send_command(self.active_monitored_uuid, {"type": "SCREEN_REQ", "active": False})

        self.active_monitored_uuid = uuid_hex
        self.control_hub.send_command(uuid_hex, {"type": "SCREEN_REQ", "active": True})
        
        self.lbl_monitor_stat.setText(f"Synchronizing active screen mirror feedback of: {self.students[uuid_hex]['name']}")
        self.btn_stop_monitor.setEnabled(True)
        self.btn_full_monitor.setEnabled(True)

    def close_remote_monitoring(self):
        if self.active_monitored_uuid:
            self.control_hub.send_command(self.active_monitored_uuid, {"type": "SCREEN_REQ", "active": False})
        self.active_monitored_uuid = None
        self.lbl_monitor_stat.setText("Select a student to acquire desk mirror stream")
        self.img_student_viewport.clear()
        self.img_student_viewport.setPixmap(QPixmap()) # Reset viewport
        self.btn_stop_monitor.setEnabled(False)
        self.btn_full_monitor.setEnabled(False)
        self.last_student_pixmap = None
        if self.remote_fullscreen_win:
            self.remote_fullscreen_win.close()

    def toggle_remote_observation_fullscreen(self):
        if not self.active_monitored_uuid:
            return
            
        if not self.remote_fullscreen_win or not self.remote_fullscreen_win.isVisible():
            self.remote_fullscreen_win = FullscreenStudentViewerWindow(self)
            self.remote_fullscreen_win.showFullScreen()
        else:
            self.remote_fullscreen_win.close()

    @Slot(str, QImage)
    def on_student_frame(self, uuid_hex, q_img):
        if self.active_monitored_uuid == uuid_hex:
            pix = QPixmap.fromImage(q_img)
            self.last_student_pixmap = pix
            scaled = pix.scaled(self.img_student_viewport.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.img_student_viewport.setPixmap(scaled)
            if self.remote_fullscreen_win and self.remote_fullscreen_win.isVisible():
                self.remote_fullscreen_win.update_frame(pix)

    # ==========================================
    # GUI LAYOUT REFITTING MATRIX BUILDER
    # ==========================================
    def rebuild_students_matrix(self):
        # Pure dynamic layout matrix re-adjuster without static placeholders
        for i in reversed(range(self.students_grid.count())):
            w = self.students_grid.itemAt(i).widget()
            if w is not None:
                w.setParent(None)

        self.lbl_client_count.setText(f"Active Peers: {len(self.students)} Synced")

        if not self.students:
            placeholder = QLabel("🖥️ Wait for Student Consoles to join your LAN room...")
            placeholder.setAlignment(Qt.AlignCenter)
            placeholder.setStyleSheet("color: #475569; font-size: 14px; font-weight: bold; margin-top: 50px;")
            self.students_grid.addWidget(placeholder, 0, 0)
            return

        row = 0
        col = 0
        # Dynamically calculate adaptive columns to support smooth layout with 20+ students
        container_width = self.grid_container.width()
        cols_count = max(2, container_width // 240) if container_width > 100 else 2

        for uuid_hex, dat in self.students.items():
            card = QFrame()
            card.setObjectName("GlassCard")
            card.setMinimumWidth(220) # Ensure content fits neatly without overlapping
            card.setStyleSheet("background-color: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255,255,255,0.08);")
            
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(10, 10, 10, 10)
            c_lay.setSpacing(8)

            ico_row = QHBoxLayout()
            ico_shld = QLabel()
            ico_shld.setPixmap(self.create_color_dot("#10b981" if dat["perm"] else "#ef4444"))
            ico_row.addWidget(ico_shld)
            
            n_lbl = QLabel(f"<b>{dat['name']}</b>")
            n_lbl.setStyleSheet("font-size: 13px;")
            ico_row.addWidget(n_lbl)
            ico_row.addStretch()
            c_lay.addLayout(ico_row)

            ip_lbl = QLabel(f"LAN IP: {dat['ip']}")
            ip_lbl.setStyleSheet("font-size: 10px; color: #a1a1aa;")
            c_lay.addWidget(ip_lbl)

            perm_lbl = QLabel("Screen Access Allowed" if dat["perm"] else "Screen Access FORBIDDEN")
            perm_lbl.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {'#10b981' if dat['perm'] else '#ef4444'};")
            c_lay.addWidget(perm_lbl)

            # Interactive buttons section
            but_lay = QHBoxLayout()
            
            btn_file = QPushButton("📤 File Share")
            btn_file.setObjectName("ActionBtn")
            btn_file.clicked.connect(lambda checked=False, uid=uuid_hex: self.trigger_share_file(uid))
            but_lay.addWidget(btn_file)

            btn_mon = QPushButton("🖥️ Observe")
            btn_mon.setObjectName("ActionBtn")
            btn_mon.clicked.connect(lambda checked=False, uid=uuid_hex: self.toggle_remote_monitoring(uid))
            btn_mon.setEnabled(dat["perm"])
            but_lay.addWidget(btn_mon)

            c_lay.addLayout(but_lay)

            dat["card_widget"] = card
            self.students_grid.addWidget(card, row, col)
            col += 1
            if col >= cols_count:
                col = 0
                row += 1

    def create_color_dot(self, hex_color):
        pix = QPixmap(10, 10)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor(hex_color)))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(0, 0, 10, 10)
        painter.end()
        return pix

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Dynamic responsive re-layout on resize
        self.rebuild_students_matrix()

    # ==========================================
    # HANDLERS SETTINGS & MODES
    # ==========================================
    @Slot()
    def apply_custom_room_code(self):
        new_code = self.txt_room_code.text().strip().upper()
        if not new_code:
            QMessageBox.critical(self, "Invalid Parameters", "Please enter a non-empty classroom session code.")
            return

        self.room_code = new_code
        self.lbl_hub_status.setText(f"Hosting Session [{self.room_code}] Live")
        # Reregister LAN mDNS parameters
        self.discovery.advertise_teacher(5555, self.room_code)
        QMessageBox.information(self, "Advertising Rebuilt", f"Classroom session code is updated to [{self.room_code}] and visible on LAN loop.")

    @Slot()
    def screen_source_changed(self):
        idx = self.cb_screen.currentData()
        if idx is not None:
            self.streamer.set_monitor(idx)

    @Slot()
    def toggle_stream_share(self):
        if self.streamer.running:
            self.streamer.stop()
            self.btn_cast.setText("🖥️ Start Screen Share & Draw")
            self.btn_cast.setStyleSheet("background-color: #2563eb;")
            self.ban_cast_flag.setText("📡 STREAM OFF")
            self.ban_cast_flag.setStyleSheet("color: #a1a1aa; font-weight: bold; font-size: 11px;")
            if self.whiteboard:
                self.whiteboard.close()
                self.whiteboard = None
        else:
            self.config_changed()
            self.streamer.start()
            self.btn_cast.setText("🟥 Terminate Screen Cast")
            self.btn_cast.setStyleSheet("background-color: #dc2626;")
            self.ban_cast_flag.setText("📡 LIVE DRAW ACTIVE")
            self.ban_cast_flag.setStyleSheet("color: #ef4444; font-weight: bold; font-size: 11px; background-color: rgba(239, 68, 68, 0.15);")
            
            # Embed digital drawing board overlay layers on screen capture pipelines
            self.whiteboard = DrawingOverlay()
            self.whiteboard.showFullScreen()

    @Slot()
    def toggle_whiteboard(self):
        # Dedicated standalone Canvas Window
        self.canvas_win = QWidget()
        self.canvas_win.setWindowTitle("Interactive Whiteboard Canvas")
        self.canvas_win.setStyleSheet("background-color: #0b0f19;")
        self.canvas_win.resize(1024, 720)
        
        wv = QVBoxLayout(self.canvas_win)
        wv.setContentsMargins(0, 0, 0, 0)
        
        canvas = DrawingOverlay(self.canvas_win, is_standalone=True)
        canvas.bg_mode = "black" # Default background mode for the writing board
        canvas.set_tool("pen")
        wv.addWidget(canvas)
        
        self.canvas_win.show()

    @Slot()
    def config_changed(self):
        quality = self.cb_qual.currentText()
        fps_text = self.cb_fps.currentText()
        fps = int(fps_text.split(" ")[0])
        self.streamer.set_config(quality, fps)

    def update_telemetries(self):
        try:
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            self.lbl_cpu_tele.setText(f"Device CPU Load: {cpu:.1f}%")
            self.lbl_ram_tele.setText(f"RAM Load: {ram:.1f}%")
        except Exception:
            pass

    def closeEvent(self, event):
        self.streamer.stop()
        self.control_hub.stop()
        self.discovery.close()
        if self.whiteboard:
            self.whiteboard.close()
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    dashboard = TeacherDashboard()
    dashboard.show()
    sys.exit(app.exec())
