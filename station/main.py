import sys
import math
import serial
import time
from math import tanh
from collections import deque
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, 
    QVBoxLayout, QLabel, QGridLayout, QFrame
)

_port = 'COM3'  # Default serial port for telemetry data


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
                time.sleep(0.01)
            ser.close()
        except Exception as e:
            print(f"Serial Error: {e}")

    def stop(self):
        self.running = False
        self.wait()


# ==========================================
# 2. Dual-Trace Telemetry Graph Widget
# ==========================================
class TelemetryGraph(QWidget):
    def __init__(self, title="THROTTLE & STEERING", min_val=-100, max_val=100, max_samples=500, parent=None):
        super().__init__(parent)
        self.title = title
        self.min_val = min_val
        self.max_val = max_val
        self.max_samples = max_samples

        self.throttle_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.steering_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.setMinimumSize(450, 250)

    def set_values(self, throttle, steering):
        clamped_thr = max(self.min_val, min(self.max_val, throttle))
        clamped_str = max(self.min_val, min(self.max_val, steering))
        
        self.throttle_buffer.append(clamped_thr)
        self.steering_buffer.append(clamped_str)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        padding_left = 50
        padding_right = 20
        padding_top = 40
        padding_bottom = 30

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
        curr_thr = self.throttle_buffer[-1]
        curr_str = self.steering_buffer[-1]
        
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

            # right-side Y-axis labels for Steering
            if val == 50 or val == -50:
                painter.drawText(width - padding_right - 40, int(y + 4), 50, 15, Qt.AlignmentFlag.AlignRight, f"R" if val == 50 else f"L")


        # Plot Throttle & Steering Lines
        if len(self.throttle_buffer) > 1:
            path_thr = QPainterPath()
            path_str = QPainterPath()

            step_x = graph_w / (self.max_samples - 1)
            val_range = max(1.0, self.max_val - self.min_val)

            for i in range(len(self.throttle_buffer)):
                x = graph_x + i * step_x

                # Throttle coordinate calculation
                norm_thr = (self.throttle_buffer[i] - self.min_val) / val_range
                y_thr = graph_y + graph_h - (norm_thr * graph_h)

                # Steering coordinate calculation
                norm_str = (self.steering_buffer[i] - self.min_val) / val_range
                y_str = graph_y + graph_h - (norm_str * graph_h)

                if i == 0:
                    path_thr.moveTo(x, y_thr)
                    path_str.moveTo(x, y_str)
                else:
                    path_thr.lineTo(x, y_thr)
                    path_str.lineTo(x, y_str)

            # CRITICAL FIX: Clear brush so paths are drawn strictly as lines without filled fills
            painter.setBrush(Qt.BrushStyle.NoBrush)

            # Draw Throttle Line (Cyan)
            painter.setPen(QPen(QColor(0, 200, 255), 2))
            painter.drawPath(path_thr)

            # Draw Steering Line (Yellow-Gold)
            painter.setPen(QPen(QColor(255, 191, 0), 2))
            painter.drawPath(path_str)


# ==========================================
# 3. Main Dashboard Window
# ==========================================
class TelemetryDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live RC Telemetry Ground Station")
        self.resize(1920, 900)
        self.setStyleSheet("background-color: #121214; color: #FFFFFF;")

        main_layout = QHBoxLayout()
        central_widget = QWidget()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        self.graph = TelemetryGraph(
            title="THROTTLE & STEERING", 
            min_val=-100, 
            max_val=100,
            max_samples=500
        )
        main_layout.addWidget(self.graph, stretch=2)

        # Sidebar Readout Panel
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
            ("Flood", "flood", "0.0"),
        ]

        for i, (title, key, default_val) in enumerate(fields):
            title_lbl = QLabel(title)
            title_lbl.setStyleSheet("color: #8A8A95; font-size: 21px; font-weight: bold; border: none;")
            
            val_lbl = QLabel(default_val)
            val_lbl.setStyleSheet("color: #00E696; font-size: 23px; font-weight: bold; border: none;")

            info_layout.addWidget(title_lbl, i, 0)
            info_layout.addWidget(val_lbl, i, 1)
            self.labels[key] = val_lbl

        main_layout.addWidget(self.info_panel, stretch=1)

        # Start Background Serial Listener
        self.serial_thread = SerialThread(port=_port, baudrate=9600)
        self.serial_thread.data_received.connect(self.update_telemetry)
        self.serial_thread.start()

    def update_telemetry(self, packet_num, throttle, steering, motor_temp, esc_temp, battery_voltage, waterIn_temp, waterOut_temp, flood, time_stamp):
        # Update Main Graph with both Throttle and Steering
        self.graph.set_values(throttle, steering)

        # Update Sidebar Telemetry Metrics
        self.labels["battery_voltage"].setText(f"{battery_voltage:.2f} V")
        self.labels["motor_temp"].setText(f"{motor_temp:.1f} °C")
        self.labels["esc_temp"].setText(f"{esc_temp:.1f} °C")
        self.labels["waterIn_temp"].setText(f"{waterIn_temp:.1f} °C")
        self.labels["waterOut_temp"].setText(f"{waterOut_temp:.1f} °C")
        self.labels["flood"].setText(f"Water Detected: {'Yes' if flood > 0 else 'No'}")
        if flood > 0:
            self.labels["flood"].setStyleSheet("color: #FF4C4C; font-size: 23px; font-weight: bold; border: none;")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = TelemetryDashboard()
    window.show()
    sys.exit(app.exec())