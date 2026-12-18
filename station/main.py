import sys
import math
import serial
import time
import argparse
from math import tanh
from collections import deque
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout,
    QVBoxLayout, QLabel, QGridLayout, QFrame
)

parser = argparse.ArgumentParser(description='Lora Telemetry Station')
parser.add_argument('--port', type=str, default='COM3', help='Serial port for telemetry data')
args = parser.parse_args()

_port = args.port  # Default serial port for telemetry data


# ==========================================
# 1. Threaded Serial Reader (Prevents UI Lag)
# ==========================================
class SerialThread(QThread):
    # Custom signal: (packet_num, throttle, steering, motor_temp, esc_temp, battery_voltage, waterIn_temp, waterOut_temp, flood, time_stamp)
    data_received = pyqtSignal(int, float, float, float, float, float, float, float, float, str)

    def __init__(self, port=_port, baudrate=9600):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.running = True

    def run(self):
        try:
            ser = serial.Serial(self.port, self.baudrate, timeout=0.1)
            ser.reset_input_buffer()
            buffer = ""
            while self.running:
                if ser.in_waiting:
                    raw_data = ser.read(ser.in_waiting)
                    buffer += raw_data.decode('utf-8', errors='replace')

                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        decoded_data = line.strip('\r').strip()

                        if '|' in decoded_data:
                            parts = decoded_data.split('|')
                            if len(parts) >= 10:
                                try:
                                    packet_num = int(parts[0])
                                    throttle = -100 * tanh(pow((float(parts[1]) - 1480) / 260, 3))
                                    steering = -50 * tanh(pow((float(parts[2]) - 1480) / 325, 3))
                                    motor_temp = float(parts[3])
                                    esc_temp = float(parts[4])
                                    battery_voltage = float(parts[5])
                                    waterIn_temp = float(parts[6])
                                    waterOut_temp = float(parts[7])
                                    flood = float(parts[8])
                                    time_stamp = parts[9]

                                    self.data_received.emit(
                                        packet_num, throttle, steering, motor_temp,
                                        esc_temp, battery_voltage, waterIn_temp,
                                        waterOut_temp, flood, time_stamp
                                    )
                                except ValueError:
                                    continue
                time.sleep(0.005)
            ser.close()
        except Exception as e:
            print(f"Serial Error: {e}")

    def stop(self):
        self.running = False
        self.wait()


# ==========================================
# 2. Dual-Trace Telemetry Graph Widget (Throttle & Steering)
# ==========================================
class TelemetryGraph(QWidget):
    def __init__(self, title="THROTTLE & STEERING", min_val=-100, max_val=100, max_samples=500, parent=None):
        super().__init__(parent)
        self.title = title
        self.min_val = min_val
        self.max_val = max_val
        self.max_samples = max_samples
        self.start_time = time.time()

        self.throttle_buffer = deque(maxlen=self.max_samples)
        self.steering_buffer = deque(maxlen=self.max_samples)
        self.time_buffer = deque(maxlen=self.max_samples)
        self.setMinimumSize(400, 200)

    def set_values(self, throttle, steering, timestamp=None, trigger_repaint=False):
        clamped_thr = max(self.min_val, min(self.max_val, throttle))
        clamped_str = max(self.min_val, min(self.max_val, steering))

        t_val = time.time() - self.start_time if timestamp is None else timestamp

        self.throttle_buffer.append(clamped_thr)
        self.steering_buffer.append(clamped_str)
        self.time_buffer.append(t_val)
        if trigger_repaint:
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        padding_left = 50
        padding_right = 20
        padding_top = 40
        padding_bottom = 35

        width = self.width()
        height = self.height()

        graph_x = padding_left
        graph_y = padding_top
        graph_w = width - padding_left - padding_right
        graph_h = height - padding_top - padding_bottom

        # Background Outer Box
        painter.setBrush(QColor(25, 25, 30))
        painter.setPen(QPen(QColor(60, 60, 70), 1))
        painter.drawRect(0, 0, width, height)

        # Graph Canvas Inner Area Fill
        painter.setBrush(QColor(15, 15, 20))
        painter.setPen(QPen(QColor(80, 80, 90), 2))
        painter.drawRect(graph_x, graph_y, graph_w, graph_h)

        # Title
        painter.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        painter.setPen(QColor(200, 200, 200))
        painter.drawText(padding_left, 25, f"{self.title}")

        # Live Dual Readout (Top Right)
        curr_thr = self.throttle_buffer[-1] if self.throttle_buffer else 0.0
        curr_str = self.steering_buffer[-1] if self.steering_buffer else 0.0

        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        # Throttle (Cyan)
        painter.setPen(QColor(0, 200, 255))
        painter.drawText(width - padding_right - 250, 10, 120, 20, Qt.AlignmentFlag.AlignRight, f"THR: {curr_thr:.1f}%")
        # Steering (Yellow-Gold)
        painter.setPen(QColor(255, 191, 0))
        painter.drawText(width - padding_right - 120, 10, 120, 20, Qt.AlignmentFlag.AlignRight, f"STR: {curr_str:.1f}°")

        # Grid Lines & Y-Axis Scale
        grid_pen = QPen(QColor(45, 45, 55), 1, Qt.PenStyle.DashLine)
        text_pen = QColor(130, 130, 140)
        painter.setFont(QFont("Arial", 8))

        num_horizontal_divisions = 8
        for i in range(num_horizontal_divisions + 1):
            ratio = i / num_horizontal_divisions
            y = graph_y + graph_h - (ratio * graph_h)
            val = self.min_val + ratio * (self.max_val - self.min_val)

            painter.setPen(grid_pen)
            painter.drawLine(int(graph_x), int(y), int(graph_x + graph_w), int(y))

            painter.setPen(text_pen)
            painter.drawText(5, int(y + 4), padding_left - 10, 15, Qt.AlignmentFlag.AlignRight, f"{val:.0f}")

            if val == 50 or val == -50:
                painter.drawText(width - padding_right - 40, int(y + 4), 50, 15, Qt.AlignmentFlag.AlignRight, "R" if val == 50 else "L")

        # X-Axis Time Markers
        num_time_divisions = 6
        window_seconds = getattr(self, "window_seconds", 20.0)
        t_end = self.time_buffer[-1] if self.time_buffer else 0.0
        t_start = t_end - window_seconds

        for i in range(num_time_divisions + 1):
            ratio = i / num_time_divisions
            x = graph_x + ratio * graph_w

            painter.setPen(grid_pen)
            painter.drawLine(int(x), int(graph_y), int(x), int(graph_y + graph_h))

            rel_time = -window_seconds * (1.0 - ratio)
            time_str = f"{rel_time:.0f}s" if rel_time < 0 else "0s"

            painter.setPen(text_pen)
            painter.drawText(int(x - 25), int(graph_y + graph_h + 5), 50, 15, Qt.AlignmentFlag.AlignCenter, time_str)

        # Plot Data Lines (clipped to the graph area)
        if len(self.throttle_buffer) > 1:
            painter.save()
            painter.setClipRect(graph_x, graph_y, graph_w, graph_h)

            path_thr = QPainterPath()
            path_str = QPainterPath()
            started = False
            prev = None  # last sample that fell before the visible window
            val_range = max(1.0, self.max_val - self.min_val)

            def to_y(v):
                return graph_y + graph_h - (((v - self.min_val) / val_range) * graph_h)

            for t, thr, strg in zip(self.time_buffer, self.throttle_buffer, self.steering_buffer):
                if t < t_start:
                    prev = (t, thr, strg)
                    continue
                x = graph_x + ((t - t_start) / window_seconds) * graph_w
                if not started:
                    if prev is not None:
                        # connect from the off-screen sample so the line reaches the left edge
                        px = graph_x + ((prev[0] - t_start) / window_seconds) * graph_w
                        path_thr.moveTo(px, to_y(prev[1]))
                        path_str.moveTo(px, to_y(prev[2]))
                        path_thr.lineTo(x, to_y(thr))
                        path_str.lineTo(x, to_y(strg))
                    else:
                        path_thr.moveTo(x, to_y(thr))
                        path_str.moveTo(x, to_y(strg))
                    started = True
                else:
                    path_thr.lineTo(x, to_y(thr))
                    path_str.lineTo(x, to_y(strg))

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 200, 255), 2))
            painter.drawPath(path_thr)
            painter.setPen(QPen(QColor(255, 191, 0), 2))
            painter.drawPath(path_str)
            painter.restore()


# ==========================================
# 3. Temperature Graph (Motor & ESC)
# ==========================================
class TemperatureGraph(QWidget):
    def __init__(self, title="MOTOR & ESC TEMPERATURES", min_val=0, max_val=100, max_samples=500, parent=None):
        super().__init__(parent)
        self.title = title
        self.min_val = min_val
        self.max_val = max_val
        self.max_samples = max_samples
        self.start_time = time.time()

        self.motor_temp_buffer = deque(maxlen=self.max_samples)
        self.esc_temp_buffer = deque(maxlen=self.max_samples)
        self.time_buffer = deque(maxlen=self.max_samples)
        self.setMinimumSize(400, 200)

    def set_values(self, motor_temp, esc_temp, timestamp=None, trigger_repaint=False):
        clamped_motor = max(self.min_val, min(self.max_val, motor_temp))
        clamped_esc = max(self.min_val, min(self.max_val, esc_temp))

        t_val = time.time() - self.start_time if timestamp is None else timestamp

        self.motor_temp_buffer.append(clamped_motor)
        self.esc_temp_buffer.append(clamped_esc)
        self.time_buffer.append(t_val)
        if trigger_repaint:
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        padding_left = 50
        padding_right = 20
        padding_top = 40
        padding_bottom = 35

        width = self.width()
        height = self.height()

        graph_x = padding_left
        graph_y = padding_top
        graph_w = width - padding_left - padding_right
        graph_h = height - padding_top - padding_bottom

        # Background Outer Box
        painter.setBrush(QColor(25, 25, 30))
        painter.setPen(QPen(QColor(60, 60, 70), 1))
        painter.drawRect(0, 0, width, height)

        # Graph Canvas Inner Area
        painter.setBrush(QColor(15, 15, 20))
        painter.setPen(QPen(QColor(80, 80, 90), 2))
        painter.drawRect(graph_x, graph_y, graph_w, graph_h)

        # Title
        painter.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        painter.setPen(QColor(200, 200, 200))
        painter.drawText(padding_left, 25, f"{self.title}")

        # Live Readouts (Top Right)
        curr_motor = self.motor_temp_buffer[-1] if self.motor_temp_buffer else 0.0
        curr_esc = self.esc_temp_buffer[-1] if self.esc_temp_buffer else 0.0

        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        # Motor Temp (Coral Red)
        painter.setPen(QColor(255, 85, 85))
        painter.drawText(width - padding_right - 250, 10, 120, 20, Qt.AlignmentFlag.AlignRight, f"MOTOR: {curr_motor:.1f}°C")
        # ESC Temp (Orange)
        painter.setPen(QColor(255, 170, 0))
        painter.drawText(width - padding_right - 120, 10, 120, 20, Qt.AlignmentFlag.AlignRight, f"ESC: {curr_esc:.1f}°C")

        # Grid Lines & Y-Axis Scale
        grid_pen = QPen(QColor(45, 45, 55), 1, Qt.PenStyle.DashLine)
        text_pen = QColor(130, 130, 140)
        painter.setFont(QFont("Arial", 8))

        num_horizontal_divisions = 5
        for i in range(num_horizontal_divisions + 1):
            ratio = i / num_horizontal_divisions
            y = graph_y + graph_h - (ratio * graph_h)
            val = self.min_val + ratio * (self.max_val - self.min_val)

            painter.setPen(grid_pen)
            painter.drawLine(int(graph_x), int(y), int(graph_x + graph_w), int(y))

            painter.setPen(text_pen)
            painter.drawText(5, int(y + 4), padding_left - 10, 15, Qt.AlignmentFlag.AlignRight, f"{val:.0f}°C")

        # --- Replace X-Axis Time Markers ---
        num_time_divisions = 6
        window_seconds = getattr(self, "window_seconds", 600.0)
        t_end = self.time_buffer[-1] if self.time_buffer else 0.0
        t_start = t_end - window_seconds

        for i in range(num_time_divisions + 1):
            ratio = i / num_time_divisions
            x = graph_x + ratio * graph_w

            painter.setPen(grid_pen)
            painter.drawLine(int(x), int(graph_y), int(x), int(graph_y + graph_h))

            rel_time = -window_seconds * (1.0 - ratio)
            time_str = f"{rel_time:.0f}s" if rel_time < 0 else "0s"

            painter.setPen(text_pen)
            painter.drawText(int(x - 25), int(graph_y + graph_h + 5), 50, 15, Qt.AlignmentFlag.AlignCenter, time_str)

        # Plot Data Lines (clipped to the graph area)
        if len(self.motor_temp_buffer) > 1:
            painter.save()
            painter.setClipRect(graph_x, graph_y, graph_w, graph_h)

            path_motor = QPainterPath()
            path_esc = QPainterPath()
            started = False
            prev = None
            val_range = max(1.0, self.max_val - self.min_val)

            def to_y(v):
                return graph_y + graph_h - (((v - self.min_val) / val_range) * graph_h)

            for t, motor, esc in zip(self.time_buffer, self.motor_temp_buffer, self.esc_temp_buffer):
                if t < t_start:
                    prev = (t, motor, esc)
                    continue
                x = graph_x + ((t - t_start) / window_seconds) * graph_w
                if not started:
                    if prev is not None:
                        px = graph_x + ((prev[0] - t_start) / window_seconds) * graph_w
                        path_motor.moveTo(px, to_y(prev[1]))
                        path_esc.moveTo(px, to_y(prev[2]))
                        path_motor.lineTo(x, to_y(motor))
                        path_esc.lineTo(x, to_y(esc))
                    else:
                        path_motor.moveTo(x, to_y(motor))
                        path_esc.moveTo(x, to_y(esc))
                    started = True
                else:
                    path_motor.lineTo(x, to_y(motor))
                    path_esc.lineTo(x, to_y(esc))

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 85, 85), 2))
            painter.drawPath(path_motor)
            painter.setPen(QPen(QColor(255, 170, 0), 2))
            painter.drawPath(path_esc)
            painter.restore()


# ==========================================
# 4. Main Dashboard Window
# ==========================================
class TelemetryDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live RC Telemetry Ground Station")
        self.resize(1280, 800)
        self.setStyleSheet("background-color: #121214; color: #FFFFFF;")

        self.session_start = time.time()
        self.last_packet_time = None
        self.sample_rate_hz = 0.0
        self.has_new_data = False

        self.latest_state = {
            "packet_num": 0,
            "battery_voltage": 0.0,
            "motor_temp": 0.0,
            "esc_temp": 0.0,
            "waterIn_temp": 0.0,
            "waterOut_temp": 0.0,
            "flood": 0.0,
            "time_stamp": "--:--:--",
        }

        # Root Layout: Horizontal (Equal-width Graphs on Left, Stacked Panels on Right)
        root_layout = QHBoxLayout()
        central_widget = QWidget()
        central_widget.setLayout(root_layout)
        self.setCentralWidget(central_widget)

        # Left Column: Vertical Layout for both stacked graphs
        graphs_layout = QVBoxLayout()

        self.graph = TelemetryGraph(
            title="THROTTLE & STEERING",
            min_val=-100,
            max_val=100,
            max_samples=500
        )
        graphs_layout.addWidget(self.graph, stretch=1)

        self.temp_graph = TemperatureGraph(
            title="MOTOR & ESC TEMPERATURES",
            min_val=0,
            max_val=125,
            max_samples=22500
        )
        graphs_layout.addWidget(self.temp_graph, stretch=1)

        root_layout.addLayout(graphs_layout, stretch=3)

        # Right Column: Boat Data on Top + Small Data Metrics Widget at Bottom-Right
        right_layout = QVBoxLayout()

        self.info_panel = QFrame()
        self.info_panel.setStyleSheet("background-color: #19191E; border: 1px solid #3C3C46; border-radius: 4px;")
        info_layout = QGridLayout(self.info_panel)

        self.labels = {}
        fields = [
            ("Battery Voltage", "battery_voltage", "0.0 V"),
            ("Motor Temp", "motor_temp", "0.0 °C"),
            ("ESC Temp", "esc_temp", "0.0 °C"),
            ("Water In Temp", "waterIn_temp", "0.0 °C"),
            ("Water Out Temp", "waterOut_temp", "0.0 °C"),
            ("Flood", "flood", "Water Detected: No"),
        ]

        for i, (title, key, default_val) in enumerate(fields):
            title_lbl = QLabel(title)
            title_lbl.setStyleSheet("color: #8A8A95; font-size: 16px; font-weight: bold; border: none;")

            val_lbl = QLabel(default_val)
            val_lbl.setStyleSheet("color: #00E696; font-size: 18px; font-weight: bold; border: none;")

            info_layout.addWidget(title_lbl, i, 0)
            info_layout.addWidget(val_lbl, i, 1)
            self.labels[key] = val_lbl

        right_layout.addWidget(self.info_panel, stretch=3)

        # Small Data Metrics Widget (Bottom-Right)
        self.metrics_panel = QFrame()
        self.metrics_panel.setStyleSheet("background-color: #19191E; border: 1px solid #3C3C46; border-radius: 4px;")
        metrics_layout = QGridLayout(self.metrics_panel)

        metrics_header = QLabel("DATA METRICS")
        metrics_header.setStyleSheet("color: #B0B0BC; font-size: 12px; font-weight: bold; border: none;")
        metrics_layout.addWidget(metrics_header, 0, 0, 1, 2)

        self.metric_labels = {}
        metric_fields = [
            ("Sample Rate", "rate", "0.0 Hz"),
            ("Elapsed", "elapsed", "0.0s"),
            ("Packet #", "packet", "0"),
            ("Timestamp", "timestamp", "--:--:--"),
        ]

        for idx, (m_title, m_key, m_default) in enumerate(metric_fields, start=1):
            m_title_lbl = QLabel(m_title)
            m_title_lbl.setStyleSheet("color: #8A8A95; font-size: 12px; font-weight: bold; border: none;")

            m_val_lbl = QLabel(m_default)
            m_val_lbl.setStyleSheet("color: #00C8FF; font-size: 13px; font-weight: bold; border: none;")

            metrics_layout.addWidget(m_title_lbl, idx, 0)
            metrics_layout.addWidget(m_val_lbl, idx, 1)
            self.metric_labels[m_key] = m_val_lbl

        right_layout.addWidget(self.metrics_panel, stretch=1)

        root_layout.addLayout(right_layout, stretch=1)

        # Fixed-rate UI refresh timer (~30 FPS) to decouple UI updates from serial jitter
        self.ui_timer = QTimer(self)
        self.ui_timer.setInterval(33)
        self.ui_timer.timeout.connect(self.refresh_ui)
        self.ui_timer.start()

        # Start Background Serial Listener
        self.serial_thread = SerialThread(port=_port, baudrate=9600)
        self.serial_thread.data_received.connect(self.update_telemetry)
        self.serial_thread.start()

    def update_telemetry(self, packet_num, throttle, steering, motor_temp, esc_temp, battery_voltage, waterIn_temp, waterOut_temp, flood, time_stamp):
        #only update values if they are withing reasonable ranges to avoid spikes from bad data
        motor_temp = motor_temp if 0 <= motor_temp <= 125 else self.latest_state["motor_temp"]
        esc_temp = esc_temp if 0 <= esc_temp <= 125 else self.latest_state["esc_temp"]
        # Append incoming samples without forcing an immediate repaint per packet
        self.graph.set_values(throttle, steering, trigger_repaint=False)
        self.temp_graph.set_values(motor_temp, esc_temp, trigger_repaint=False)

        now = time.time()
        if self.last_packet_time is not None:
            dt = now - self.last_packet_time
            if dt > 0:
                instant_hz = 1.0 / dt
                self.sample_rate_hz = 0.8 * self.sample_rate_hz + 0.2 * instant_hz
        self.last_packet_time = now

        self.latest_state.update({
            "packet_num": packet_num,
            "battery_voltage": battery_voltage,
            "motor_temp": motor_temp,
            "esc_temp": esc_temp,
            "waterIn_temp": waterIn_temp,
            "waterOut_temp": waterOut_temp,
            "flood": flood,
            "time_stamp": time_stamp,
        })
        self.has_new_data = True

    def refresh_ui(self):
        # Always keep session elapsed timer smooth
        elapsed_sec = time.time() - self.session_start
        self.metric_labels["elapsed"].setText(f"{elapsed_sec:.1f}s")
        self.metric_labels["rate"].setText(f"{self.sample_rate_hz:.1f} Hz")

        if not self.has_new_data:
            return

        state = self.latest_state
        self.labels["battery_voltage"].setText(f"{state['battery_voltage']:.2f} V")
        self.labels["motor_temp"].setText(f"{state['motor_temp']:.1f} °C")
        self.labels["esc_temp"].setText(f"{state['esc_temp']:.1f} °C")
        self.labels["waterIn_temp"].setText(f"{state['waterIn_temp']:.1f} °C")
        self.labels["waterOut_temp"].setText(f"{state['waterOut_temp']:.1f} °C")

        if state["flood"] > 0:
            self.labels["flood"].setText("Water Detected: Yes")
            self.labels["flood"].setStyleSheet("color: #FF4C4C; font-size: 18px; font-weight: bold; border: none;")
        else:
            self.labels["flood"].setText("Water Detected: No")
            self.labels["flood"].setStyleSheet("color: #00E696; font-size: 18px; font-weight: bold; border: none;")

        self.metric_labels["packet"].setText(str(state["packet_num"]))
        self.metric_labels["timestamp"].setText(str(state["time_stamp"]))

        # Repaint graphs on a consistent timer tick
        self.graph.update()
        self.temp_graph.update()
        self.has_new_data = False

    def closeEvent(self, event):
        self.ui_timer.stop()
        self.serial_thread.stop()
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = TelemetryDashboard()
    window.show()
    sys.exit(app.exec())