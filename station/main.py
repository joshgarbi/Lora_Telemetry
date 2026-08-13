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

        self.throttle_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.steering_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.time_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.setMinimumSize(400, 200)

    def set_values(self, throttle, steering, timestamp=None):
        clamped_thr = max(self.min_val, min(self.max_val, throttle))
        clamped_str = max(self.min_val, min(self.max_val, steering))
        
        t_val = time.time() - self.start_time if timestamp is None else timestamp
        
        self.throttle_buffer.append(clamped_thr)
        self.steering_buffer.append(clamped_str)
        self.time_buffer.append(t_val)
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

            if val == 50 or val == -50:
                painter.drawText(width - padding_right - 40, int(y + 4), 50, 15, Qt.AlignmentFlag.AlignRight, "R" if val == 50 else "L")

        # X-Axis Time Markers
        num_time_divisions = 6
        latest_time = self.time_buffer[-1]
        earliest_time = self.time_buffer[0]
        time_span = max(1.0, latest_time - earliest_time)

        for i in range(num_time_divisions + 1):
            ratio = i / num_time_divisions
            x = graph_x + ratio * graph_w
            
            painter.setPen(grid_pen)
            painter.drawLine(int(x), int(graph_y), int(x), int(graph_y + graph_h))

            # Render Time Labels
            rel_time = -1 * (1 - ratio) * time_span
            time_str = f"{rel_time:.0f}s" if rel_time < 0 else "0s"
            
            painter.setPen(text_pen)
            painter.drawText(int(x - 25), int(graph_y + graph_h + 5), 50, 15, Qt.AlignmentFlag.AlignCenter, time_str)

        # Plot Throttle & Steering Lines
        if len(self.throttle_buffer) > 1:
            path_thr = QPainterPath()
            path_str = QPainterPath()

            step_x = graph_w / (self.max_samples - 1)
            val_range = max(1.0, self.max_val - self.min_val)

            for i in range(len(self.throttle_buffer)):
                x = graph_x + i * step_x

                norm_thr = (self.throttle_buffer[i] - self.min_val) / val_range
                y_thr = graph_y + graph_h - (norm_thr * graph_h)

                norm_str = (self.steering_buffer[i] - self.min_val) / val_range
                y_str = graph_y + graph_h - (norm_str * graph_h)

                if i == 0:
                    path_thr.moveTo(x, y_thr)
                    path_str.moveTo(x, y_str)
                else:
                    path_thr.lineTo(x, y_thr)
                    path_str.lineTo(x, y_str)

            painter.setBrush(Qt.BrushStyle.NoBrush)

            # Draw Throttle Line (Cyan)
            painter.setPen(QPen(QColor(0, 200, 255), 2))
            painter.drawPath(path_thr)

            # Draw Steering Line (Yellow-Gold)
            painter.setPen(QPen(QColor(255, 191, 0), 2))
            painter.drawPath(path_str)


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

        self.motor_temp_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.esc_temp_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.waterIn_temp_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.waterOut_temp_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.time_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)
        self.setMinimumSize(400, 200)

    def set_values(self, motor_temp, esc_temp, waterIn_temp, waterOut_temp, timestamp=None):
        clamped_motor = max(self.min_val, min(self.max_val, motor_temp))
        clamped_esc = max(self.min_val, min(self.max_val, esc_temp))
        clamped_waterIn = max(self.min_val, min(self.max_val, waterIn_temp))
        clamped_waterOut = max(self.min_val, min(self.max_val, waterOut_temp))

        t_val = time.time() - self.start_time if timestamp is None else timestamp

        self.motor_temp_buffer.append(clamped_motor)
        self.esc_temp_buffer.append(clamped_esc)
        self.waterIn_temp_buffer.append(clamped_waterIn)
        self.waterOut_temp_buffer.append(clamped_waterOut)
        self.time_buffer.append(t_val)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        padding_left = 50
        padding_right = 20
        padding_top = 60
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
        curr_motor = self.motor_temp_buffer[-1]
        curr_esc = self.esc_temp_buffer[-1]
        curr_waterIn = self.waterIn_temp_buffer[-1]
        curr_waterOut = self.waterOut_temp_buffer[-1]

        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        # Motor Temp (Coral Red)
        painter.setPen(QColor(255, 85, 85))
        painter.drawText(width - padding_right - 280, 10, 120, 20, Qt.AlignmentFlag.AlignRight, f"MOTOR: {curr_motor:.1f}°C")
        # ESC Temp (Pink)
        painter.setPen(QColor(255, 170, 0))
        painter.drawText(width - padding_right - 120, 10, 120, 20, Qt.AlignmentFlag.AlignRight, f"ESC: {curr_esc:.1f}°C")
        # Water In Temp (Purple-Blue)
        painter.setPen(QColor(85, 85, 255))
        painter.drawText(width - padding_right - 280, 30, 120, 20, Qt.AlignmentFlag.AlignRight, f"WTR IN: {curr_waterIn:.1f}°C")
        # Water Out Temp (Green)
        painter.setPen(QColor(0, 255, 0))
        painter.drawText(width - padding_right - 120, 30, 120, 20, Qt.AlignmentFlag.AlignRight, f"WTR OUT: {curr_waterOut:.1f}°C")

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

        # X-Axis Time Markers
        num_time_divisions = 6
        latest_time = self.time_buffer[-1]
        earliest_time = self.time_buffer[0]
        time_span = max(1.0, latest_time - earliest_time)

        for i in range(num_time_divisions + 1):
            ratio = i / num_time_divisions
            x = graph_x + ratio * graph_w
            
            painter.setPen(grid_pen)
            painter.drawLine(int(x), int(graph_y), int(x), int(graph_y + graph_h))

            # Render Time Labels
            rel_time = -1 * (1 - ratio) * time_span
            time_str = f"{rel_time:.0f}s" if rel_time < 0 else "0s"
            
            painter.setPen(text_pen)
            painter.drawText(int(x - 25), int(graph_y + graph_h + 5), 50, 15, Qt.AlignmentFlag.AlignCenter, time_str)

        # Plot Data Lines
        if len(self.motor_temp_buffer) > 1:
            path_motor = QPainterPath()
            path_esc = QPainterPath()
            path_waterIn = QPainterPath()
            path_waterOut = QPainterPath()

            step_x = graph_w / (self.max_samples - 1)
            val_range = max(1.0, self.max_val - self.min_val)

            for i in range(len(self.motor_temp_buffer)):
                x = graph_x + i * step_x

                norm_motor = (self.motor_temp_buffer[i] - self.min_val) / val_range
                y_motor = graph_y + graph_h - (norm_motor * graph_h)

                norm_esc = (self.esc_temp_buffer[i] - self.min_val) / val_range
                y_esc = graph_y + graph_h - (norm_esc * graph_h)

                norm_waterIn = (self.waterIn_temp_buffer[i] - self.min_val) / val_range
                y_waterIn = graph_y + graph_h - (norm_waterIn * graph_h)

                norm_waterOut = (self.waterOut_temp_buffer[i] - self.min_val) / val_range
                y_waterOut = graph_y + graph_h - (norm_waterOut * graph_h)

                if i == 0:
                    path_motor.moveTo(x, y_motor)
                    path_esc.moveTo(x, y_esc)
                    path_waterIn.moveTo(x, y_waterIn)
                    path_waterOut.moveTo(x, y_waterOut)
                else:
                    path_motor.lineTo(x, y_motor)
                    path_esc.lineTo(x, y_esc)
                    path_waterIn.lineTo(x, y_waterIn)
                    path_waterOut.lineTo(x, y_waterOut)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            # Draw Motor Line (Coral Red)
            painter.setPen(QPen(QColor(255, 85, 85), 2))
            painter.drawPath(path_motor)

            # Draw ESC Line (Orange)
            painter.setPen(QPen(QColor(255, 170, 0), 2))
            painter.drawPath(path_esc)

            # Draw Water In Line (Blue)
            painter.setPen(QPen(QColor(85, 85, 255), 2))
            painter.drawPath(path_waterIn)

            # Draw Water Out Line (Green)
            painter.setPen(QPen(QColor(0, 255, 0), 2))
            painter.drawPath(path_waterOut)


# ==========================================
# 4. Main Dashboard Window
# ==========================================
class TelemetryDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live RC Telemetry Ground Station")
        self.resize(1920, 1000)
        self.setStyleSheet("background-color: #121214; color: #FFFFFF;")

        # Root Layout: Horizontal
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
            max_val=100,
            max_samples=500
        )
        graphs_layout.addWidget(self.temp_graph, stretch=1)

        root_layout.addLayout(graphs_layout, stretch=3)

        # Right Column: Sidebar Readout Panel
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

        root_layout.addWidget(self.info_panel, stretch=1)

        # Start Background Serial Listener
        self.serial_thread = SerialThread(port=_port, baudrate=9600)
        self.serial_thread.data_received.connect(self.update_telemetry)
        self.serial_thread.start()

    def update_telemetry(self, packet_num, throttle, steering, motor_temp, esc_temp, battery_voltage, waterIn_temp, waterOut_temp, flood, time_stamp):
        # Update Both Graphs
        self.graph.set_values(throttle, steering)
        self.temp_graph.set_values(motor_temp, esc_temp, waterIn_temp, waterOut_temp)

        # Update Sidebar Telemetry Metrics
        self.labels["battery_voltage"].setText(f"{battery_voltage:.2f} V")
        self.labels["motor_temp"].setText(f"{motor_temp:.1f} °C")
        self.labels["esc_temp"].setText(f"{esc_temp:.1f} °C")
        self.labels["waterIn_temp"].setText(f"{waterIn_temp:.1f} °C")
        self.labels["waterOut_temp"].setText(f"{waterOut_temp:.1f} °C")
        
        if flood > 0:
            self.labels["flood"].setText("Water Detected: Yes")
            self.labels["flood"].setStyleSheet("color: #FF4C4C; font-size: 18px; font-weight: bold; border: none;")
        else:
            self.labels["flood"].setText("Water Detected: No")
            self.labels["flood"].setStyleSheet("color: #00E696; font-size: 18px; font-weight: bold; border: none;")

    def closeEvent(self, event):
        self.serial_thread.stop()
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = TelemetryDashboard()
    window.show()
    sys.exit(app.exec())