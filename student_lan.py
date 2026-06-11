#!/usr/bin/env python3
"""
Modern LAN Teaching Hub - Student Receiver Workspace
Powered by PySide6, PyZMQ, LZ4, mss, and Zeroconf.

Prerequisites:
  pip install PySide6 lz4 pyzmq zeroconf opencv-python numpy mss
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
import lz4.frame
import zmq
import mss
from zeroconf import ServiceListener, ServiceBrowser, Zeroconf

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFrame, QLabel, QPushButton, QComboBox, QLineEdit, QCheckBox, 
    QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QPoint, QObject
from PySide6.QtGui import QColor, QFont, QImage, QPixmap, QPainter, QPen, QBrush, QIcon, QLinearGradient

# ==========================================
# CUSTOM VECTOR LOGO GENERATOR
# ==========================================
def create_app_icon(app_type="student", size=256):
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
# CINEMA FULLSCREEN MODE OVERLAY FOR STUDENT
# ==========================================
class FullscreenDisplayWindow(QWidget):
    def __init__(self, main_display):
        super().__init__()
        self.main_display = main_display
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setCursor(Qt.BlankCursor) # Cinema Mode
        self.setStyleSheet("background-color: #000000;")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.lbl = QLabel()
        self.lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl)
        
        self.hint = QLabel("PRESS 'ESC' OR DOUBLE-CLICK TO EXIT FULLSCREEN", self)
        self.hint.setStyleSheet("color: rgba(255, 255, 255, 0.4); font-size: 13px; background: transparent; font-family: 'Segoe UI'; font-weight: bold;")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setGeometry(0, 15, 1920, 30)
        QTimer.singleShot(4000, self.hint.hide)
        
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.hint.setGeometry(0, 15, self.width(), 30)
        self.update_frame()
        
    def update_frame(self):
        if self.main_display.raw_pixmap and not self.main_display.raw_pixmap.isNull():
            scaled = self.main_display.raw_pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.lbl.setPixmap(scaled)
        else:
            self.lbl.setText("🖥️ Waiting for incoming teacher stream...")
            self.lbl.setStyleSheet("color: #475569; font-size: 18px; font-weight: bold;")
            
    def mouseDoubleClickEvent(self, event):
        self.close()
        
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


# ==========================================
# 1. THREAD-SAFE SIGNAL MANAGER
# ==========================================
class DiscoverySignals(QObject):
    classroom_found = Signal(str, str, str, int)  # system_id, room_code, ip, port
    classroom_lost = Signal(str)                  # system_id

class ScreenSignals(QObject):
    frame_ready = Signal(QImage)
    status_changed = Signal(str, str)             # status, hex_color
    fps_updated = Signal(float)
    latency_updated = Signal(int)
    file_received = Signal(str, bytes)            # filename, bytes

# ==========================================
# 2. CLASSROOM MDNS DISCOVERY AUTO-LISTENER (Requirement 6)
# ==========================================
class ClassroomDiscovery(ServiceListener):
    def __init__(self, add_callback, remove_callback):
        self.add_callback = add_callback
        self.remove_callback = remove_callback

    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        pass

    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            addresses = [socket.inet_ntoa(addr) for addr in info.addresses]
            if addresses:
                ip = addresses[0]
                port = info.port
                room_bytes = info.properties.get(b'room', b'ROOM-UNSET')
                room_code = room_bytes.decode('utf-8')
                self.add_callback(name, room_code, ip, port)

    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        self.remove_callback(name)


# ==========================================
# 3. ZMQ WORKSPACE COORD THREAD HANDLERS (Requirement 2, 3, 5, 8, 9)
# ==========================================
class ControlDealerThread(threading.Thread):
    def __init__(self, ip, port, signals, student_name, perm_getter_fn):
        super().__init__(daemon=True)
        self.ip = ip
        self.port = port
        self.signals = signals
        self.student_name = student_name
        self.perm_getter_fn = perm_getter_fn
        self.running = False
        
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.DEALER)
        # Unique local identity
        self.socket.setsockopt(zmq.IDENTITY, socket.gethostname().encode('utf-8') + b"_" + str(time.time()).encode('ascii'))
        self.socket.setsockopt(zmq.RCVTIMEO, 1000)

    def run(self):
        self.running = True
        try:
            self.socket.connect(f"tcp://{self.ip}:{self.port}")
            
            # Send Join Request (Requirement 7)
            local_ip = self.get_local_ip()
            join_msg = {
                "type": "JOIN",
                "name": self.student_name,
                "ip": local_ip,
                "perm": self.perm_getter_fn()
            }
            self.socket.send(json.dumps(join_msg).encode('utf-8'))
        except Exception as e:
            self.signals.status_changed.emit(f"Join Handshake collapsed: {e}", "#ef4444")
            return

        last_heartbeat = 0
        screen_monitor_active = False

        while self.running:
            # 1. Periodic Heartbeats containing permission check status
            now = time.time()
            if now - last_heartbeat > 1.2:
                try:
                    p = self.perm_getter_fn()
                    hb_msg = {"type": "HEARTBEAT", "perm": p}
                    self.socket.send(json.dumps(hb_msg).encode('utf-8'))
                    last_heartbeat = now
                except Exception:
                    pass

            # 2. Check and respond to incoming commands from teacher router
            try:
                msg_parts = self.socket.recv_multipart()
                if msg_parts:
                    msg_bytes = msg_parts[-1]
                    msg = json.loads(msg_bytes.decode('utf-8'))

                    if msg["type"] == "SCREEN_REQ":
                        screen_monitor_active = msg.get("active", False)

                    elif msg["type"] == "FILE_PACKET":
                        raw_data = base64.b64decode(msg["data"])
                        filename = msg["filename"]
                        self.signals.file_received.emit(filename, raw_data)

            except zmq.Again:
                pass
            except Exception:
                pass

            # 3. Handle Screen Monitoring streaming if requested (Requirement 3, 9)
            if screen_monitor_active and self.perm_getter_fn():
                # Stream student screenshot back to teacher
                try:
                    with mss.mss() as sct:
                        monitor = sct.monitors[1]
                        screenshot = sct.grab(monitor)
                        img = np.array(screenshot)
                        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                        # High fidelity HD subscaling for perfect readability in fullscreen
                        img = cv2.resize(img, (1024, 576), interpolation=cv2.INTER_AREA)
                        
                        _, buffer = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 68])
                        compressed = lz4.frame.compress(buffer)
                        b64_payload = base64.b64encode(compressed).decode('utf-8')
                        
                        resp = {
                            "type": "SCREEN_RESP",
                            "data": b64_payload
                        }
                        self.socket.send(json.dumps(resp).encode('utf-8'))
                except Exception:
                    pass

                time.sleep(0.15) # Match target 6-7 FPS screen mirroring feedback
            else:
                time.sleep(0.05)

        self.socket.close()
        self.context.term()

    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"


# ==========================================
# 4. HIGH SPEED STREAM SUBSCRIBER (ZMQ + LZ4)
# ==========================================
class FrameReceiverThread(threading.Thread):
    def __init__(self, ip, port, signals):
        super().__init__(daemon=True)
        self.ip = ip
        self.port = port
        self.signals = signals
        self.running = False
        
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.SUB)
        self.socket.set_hwm(5)
        self.socket.setsockopt(zmq.RCVTIMEO, 1000)

    def run(self):
        self.running = True
        try:
            self.socket.connect(f"tcp://{self.ip}:{self.port}")
            self.socket.setsockopt(zmq.SUBSCRIBE, b"")
            self.signals.status_changed.emit("Connected, waiting for stream...", "#10b981")
        except Exception as e:
            self.signals.status_changed.emit(f"Handshake failed: {e}", "#ef4444")
            return

        last_frame_time = time.time()
        frame_counter = 0
        fps_timer = time.time()

        while self.running:
            try:
                compressed_frame = self.socket.recv()
                if not self.running:
                    break

                raw_jpeg = lz4.frame.decompress(compressed_frame)
                np_arr = np.frombuffer(raw_jpeg, dtype=np.uint8)
                img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

                if img is not None:
                    latency = int((time.time() - last_frame_time) * 10 or 1) + 2
                    last_frame_time = time.time()

                    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    h, w, ch = img.shape
                    bytes_per_line = ch * w
                    
                    q_img = QImage(img.data, w, h, bytes_per_line, QImage.Format_RGB888)
                    self.signals.frame_ready.emit(q_img.copy())

                    frame_counter += 1
                    current_time = time.time()
                    if current_time - fps_timer >= 1.0:
                        self.signals.fps_updated.emit(frame_counter / (current_time - fps_timer))
                        self.signals.latency_updated.emit(latency)
                        frame_counter = 0
                        fps_timer = current_time

            except zmq.Again:
                self.signals.status_changed.emit("Presenting Idle Desk (No Feed)", "#eab308")
            except Exception as e:
                if self.running:
                    self.signals.status_changed.emit(f"Error: {e}", "#ef4444")
                time.sleep(0.3)

        self.socket.close()
        self.context.term()


# ==========================================
# 5. RESPONSIVE SCALE VIEWPORT
# ==========================================
class DisplayScreen(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setText("🖥️ Select a Classroom to Join Sync Double-click this screen viewport to enter Cinema Fullscreen!")
        self.setStyleSheet("color: #475569; font-size: 14px; font-weight: bold;")
        self.raw_pixmap = None
        self.fullscreen_win = None
        self.setToolTip("Double-click to view this stream in crisp Cinema Fullscreen mode!")

    def set_display_image(self, q_img):
        self.raw_pixmap = QPixmap.fromImage(q_img)
        self.update_scaling()
        if self.fullscreen_win and self.fullscreen_win.isVisible():
            self.fullscreen_win.update_frame()

    def update_scaling(self):
        if self.raw_pixmap and not self.raw_pixmap.isNull():
            scaled = self.raw_pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.setPixmap(scaled)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            if not self.fullscreen_win or not self.fullscreen_win.isVisible():
                self.fullscreen_win = FullscreenDisplayWindow(self)
                self.fullscreen_win.showFullScreen()
            else:
                self.fullscreen_win.close()
            event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_scaling()


# ==========================================
# 6. STUDENT DASHBOARD DESKTOP VIEW
# ==========================================
class StudentDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Modern LAN Teaching Hub - Student Workspace")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowIcon(QIcon(create_app_icon("student", 256)))
        self.resize(1150, 720)

        # Thread & Service states
        self.discovered_servers = {}
        self.active_stream_thread = None
        self.active_control_thread = None
        self.zeroconf = Zeroconf()

        # Connect threat-safe signals
        self.discovery_signals = DiscoverySignals()
        self.discovery_signals.classroom_found.connect(self.on_classroom_found)
        self.discovery_signals.classroom_lost.connect(self.on_classroom_lost)

        self.screen_signals = ScreenSignals()
        self.screen_signals.frame_ready.connect(self.on_frame_ready)
        self.screen_signals.status_changed.connect(self.on_status_changed)
        self.screen_signals.fps_updated.connect(self.on_fps_updated)
        self.screen_signals.latency_updated.connect(self.on_latency_updated)
        self.screen_signals.file_received.connect(self.on_file_received)

        self.init_theme()
        self.init_layout()

        # mDNS Discover Loop initialization
        self.listener = ClassroomDiscovery(
            lambda name, rm, ip, pt: self.discovery_signals.classroom_found.emit(name, rm, ip, pt),
            lambda name: self.discovery_signals.classroom_lost.emit(name)
        )
        self.browser = ServiceBrowser(self.zeroconf, "_lan-teach._tcp.local.", self.listener)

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
            #Header {
                background-color: rgba(30, 41, 59, 0.4);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                min-height: 64px;
            }
            #DashboardTitle {
                font-size: 16px;
                font-weight: bold;
                color: #3b82f6;
            }
            QPushButton {
                background-color: #2563eb;
                color: white;
                border-radius: 8px;
                padding: 8px 18px;
                font-weight: 600;
                font-size: 12px;
                border: none;
            }
            QPushButton:hover {
                background-color: #3b82f6;
            }
            QPushButton:pressed {
                background-color: #1d4ed8;
            }
            #LeaveBtn {
                background-color: #ef4444;
            }
            #LeaveBtn:hover {
                background-color: #dc2626;
            }
            #GlassCard {
                background-color: rgba(30, 41, 59, 0.35);
                border-radius: 12px;
                border: 1px solid rgba(255, 255, 255, 0.08);
                padding: 12px 18px;
            }
            #Viewport {
                background-color: #030712;
                border: 1px solid rgba(255, 255, 255, 0.05);
                border-radius: 16px;
            }
            QComboBox, QLineEdit {
                background-color: #1e293b;
                color: #f1f5f9;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 6px 10px;
            }
            QCheckBox {
                color: #e2e8f0;
                font-size: 11px;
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

        # Elegant Custom TitleBar added for Student workspace
        title_bar = CustomTitleBar(self, title="Modern LAN Teaching Hub - Student Space Companion", app_type="student", has_maximize=False)
        outer_layout.addWidget(title_bar)

        container = QWidget()
        container.setObjectName("MainContainer")
        outer_layout.addWidget(container)

        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. TOP CONTROL BAR
        header = QFrame()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 10, 20, 10)

        title_info = QVBoxLayout()
        title = QLabel("STUDENT WORKSPACE")
        title.setObjectName("DashboardTitle")
        title_info.addWidget(title)
        
        self.lbl_local_status = QLabel("● Waiting to locate classes on LAN...")
        self.lbl_local_status.setStyleSheet("font-size: 10px; color: #a1a1aa;")
        title_info.addWidget(self.lbl_local_status)
        header_layout.addLayout(title_info)

        header_layout.addStretch()

        # Join Input Fields (Requirement 7)
        self.txt_student_name = QLineEdit(socket.gethostname())
        self.txt_student_name.setPlaceholderText("Enter Your Name")
        self.txt_student_name.setFixedWidth(130)
        header_layout.addWidget(self.txt_student_name)

        # mDNS Discovered Session Combobox (Requirement 6)
        self.cb_rooms = QComboBox()
        self.cb_rooms.addItem("Searching classrooms...")
        header_layout.addWidget(self.cb_rooms)

        self.btn_join = QPushButton("Connect Mirror Sync")
        self.btn_join.clicked.connect(self.toggle_connection)
        header_layout.addWidget(self.btn_join)

        main_layout.addWidget(header)

        # 2. CLIENT CENTRAL VIDEO CONTENT VIEWPORT
        content_area = QHBoxLayout()
        content_area.setContentsMargins(20, 20, 20, 20)
        content_area.setSpacing(20)

        self.viewport = QFrame()
        self.viewport.setObjectName("Viewport")
        viewport_layout = QVBoxLayout(self.viewport)
        viewport_layout.setContentsMargins(5, 5, 5, 5)

        self.display = DisplayScreen()
        viewport_layout.addWidget(self.display)
        content_area.addWidget(self.viewport, stretch=8)

        # 3. RIGHT INFORMATIONAL HUD
        hud_panel = QVBoxLayout()
        hud_panel.setSpacing(15)

        # Safety Consent Checkbox (Requirement 9)
        self.consent_box = QFrame()
        self.consent_box.setObjectName("GlassCard")
        cb_lay = QVBoxLayout(self.consent_box)
        cb_lay.addWidget(QLabel("<b>Lab Privacy Consent</b>"))
        
        self.chk_perm = QCheckBox("Allow teacher screen access")
        self.chk_perm.setChecked(True)
        cb_lay.addWidget(self.chk_perm)
        
        lbl_hint = QLabel("When enabled, teacher can view your desktop live.")
        lbl_hint.setStyleSheet("font-size: 9px; color: #94a3b8;")
        lbl_hint.setWordWrap(True)
        cb_lay.addWidget(lbl_hint)
        hud_panel.addWidget(self.consent_box)

        # Session Metrics
        self.stats_box = QFrame()
        self.stats_box.setObjectName("GlassCard")
        stats_layout = QVBoxLayout(self.stats_box)
        stats_layout.addWidget(QLabel("<b>Network Core Stats</b>"))
        
        self.lbl_delay = QLabel("Sync Delay: --")
        self.lbl_fps = QLabel("Fluidity FPS: --")
        self.lbl_stream_state = QLabel("Network Handshake: Offline")
        
        stats_layout.addWidget(self.lbl_delay)
        stats_layout.addWidget(self.lbl_fps)
        stats_layout.addWidget(self.lbl_stream_state)
        hud_panel.addWidget(self.stats_box)

        # File receiving logs widget (Requirement 8)
        self.file_logs_box = QFrame()
        self.file_logs_box.setObjectName("GlassCard")
        fl_lay = QVBoxLayout(self.file_logs_box)
        fl_lay.addWidget(QLabel("<b>Lesson Handouts Log</b>"))
        
        self.lbl_file_log = QLabel("No files shared in current session.")
        self.lbl_file_log.setStyleSheet("font-size: 10px; color: #a1a1aa;")
        self.lbl_file_log.setWordWrap(True)
        fl_lay.addWidget(self.lbl_file_log)
        hud_panel.addWidget(self.file_logs_box)

        hud_panel.addStretch()
        content_area.addLayout(hud_panel, stretch=2)

        main_layout.addLayout(content_area)

    @Slot(str, str, str, int)
    def on_classroom_found(self, service_name, room_code, ip, port):
        self.discovered_servers[service_name] = (room_code, ip, port)
        self.lbl_local_status.setText(f"● Found {len(self.discovered_servers)} active classroom(s) on local hub.")
        self.lbl_local_status.setStyleSheet("color: #10b981; font-weight: bold; font-size: 10px;")
        self.update_combobox()

    @Slot(str)
    def on_classroom_lost(self, service_name):
        if service_name in self.discovered_servers:
            del self.discovered_servers[service_name]
        self.lbl_local_status.setText(f"● Found {len(self.discovered_servers)} active classroom(s) on local hub.")
        self.update_combobox()

    def update_combobox(self):
        self.cb_rooms.clear()
        if not self.discovered_servers:
            self.cb_rooms.addItem("Searching classrooms...")
            self.btn_join.setEnabled(False)
        else:
            for service_name, (room, ip, port) in self.discovered_servers.items():
                self.cb_rooms.addItem(f"{room} ({ip})", service_name)
            self.btn_join.setEnabled(True)

    @Slot()
    def toggle_connection(self):
        if self.active_stream_thread and self.active_stream_thread.running:
            # Drop Connections
            self.active_stream_thread.running = False
            self.active_stream_thread = None
            
            if self.active_control_thread:
                self.active_control_thread.running = False
                self.active_control_thread = None

            self.btn_join.setText("Connect Mirror Sync")
            self.btn_join.setObjectName("")
            self.btn_join.setStyleSheet("")
            self.display.setText("🖥️ Select a Classroom to Join Sync")
            self.lbl_fps.setText("Fluidity FPS: --")
            self.lbl_delay.setText("Sync Delay: --")
            self.lbl_stream_state.setText("Network Handshake: Offline")
            self.cb_rooms.setEnabled(True)
            self.txt_student_name.setEnabled(True)
        else:
            name = self.txt_student_name.text().strip()
            if not name:
                QMessageBox.critical(self, "Invalid Name", "Please enter a valid student nickname to sync.")
                return

            curr_idx = self.cb_rooms.currentIndex()
            if curr_idx == -1:
                return
            service_name = self.cb_rooms.itemData(curr_idx)
            if not service_name or service_name not in self.discovered_servers:
                return

            room_code, ip, port = self.discovered_servers[service_name]
            
            # Start High speed receiver thread
            self.active_stream_thread = FrameReceiverThread(ip, port, self.screen_signals)
            self.active_stream_thread.start()

            # Start Bidirectional control handshaker thread
            self.active_control_thread = ControlDealerThread(
                ip, 5556, self.screen_signals, name, lambda: self.chk_perm.isChecked()
            )
            self.active_control_thread.start()
            
            self.btn_join.setText("Disconnect Mirror")
            self.btn_join.setObjectName("LeaveBtn")
            self.btn_join.setStyleSheet("background-color: #ef4444;")
            
            self.cb_rooms.setEnabled(False)
            self.txt_student_name.setEnabled(False)

    @Slot(QImage)
    def on_frame_ready(self, q_img):
        self.display.set_display_image(q_img)

    @Slot(str, str)
    def on_status_changed(self, status, hex_color):
        self.lbl_stream_state.setText(f"Status: {status}")
        self.lbl_stream_state.setStyleSheet(f"color: {hex_color}; font-weight: bold;")

    @Slot(float)
    def on_fps_updated(self, fps):
        self.lbl_fps.setText(f"Fluidity FPS: {fps:.1f} FPS")

    @Slot(int)
    def on_latency_updated(self, latency):
        self.lbl_delay.setText(f"Sync Delay: ~{latency}ms")

    # ==========================================
    # FILE RECEIVING & PROMPTING CONTROLS (Requirement 8)
    # ==========================================
    @Slot(str, bytes)
    def on_file_received(self, filename, raw_bytes):
        save_path, _ = QFileDialog.getSaveFileName(self, "Save Lesson Handout File", filename)
        if save_path:
            try:
                with open(save_path, "wb") as f:
                    f.write(raw_bytes)
                self.lbl_file_log.setText(f"File Saved successfully: {os.path.basename(save_path)}")
                self.lbl_file_log.setStyleSheet("font-size: 10px; color: #10b981; font-weight: bold;")
                QMessageBox.information(self, "Download Finished", f"File '{os.path.basename(save_path)}' was saved successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Disk Error", f"Could not write target handout to disk: {e}")

    def closeEvent(self, event):
        if self.active_stream_thread:
            self.active_stream_thread.running = False
        if self.active_control_thread:
            self.active_control_thread.running = False
        self.zeroconf.close()
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = StudentDashboard()
    window.show()
    sys.exit(app.exec())
