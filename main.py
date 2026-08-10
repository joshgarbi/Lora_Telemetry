import sys
import math
import serial
import time
from collections import deque
from PyQt6.QtCore import Qt, QPointF, QThread, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel

# ==========================================
# 1. Threaded Serial Reader (Prevents UI Lag)
# ==========================================
class SerialThread(QThread):
    # Custom signal to emit parsed telemetry data: (motor_temp, esc_temp, speed)
    data_received = pyqtSignal(float, float, float)

    def __init__(self, port='COM4', baudrate=9600):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.running = True

    def run(self):
        try:
            ser = serial.Serial(self.port, self.baudrate, timeout=0)
            ser.reset_input_buffer()
            buffer = ""
            while self.running:
                if ser.in_waiting:
                    raw_data = ser.read(ser.in_waiting)
                    buffer += raw_data.decode('utf-8', errors='replace')

                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        decoded_data = line.strip('\r').strip()
                        if not decoded_data:
                            continue

                        try:
                            val = float(decoded_data)
                            self.data_received.emit(0, 0, val)  # Emit parsed telemetry values
                        except ValueError:
                            pass
                time.sleep(0.01)  # Prevent high CPU usage when idle
        except Exception as e:
            print(f"Serial Error: {e}")

    def stop(self):
        self.running = False
        self.wait()

# ==========================================
# 2. Real-Time Telemetry Graph Widget
# ==========================================
class TelemetryGraph(QWidget):
    def __init__(self, title="SIGNAL STRENGTH", unit="%", min_val=-100, max_val=100, max_samples=100, parent=None):
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val
        self.max_samples = max_samples

        # Double-ended queue to automatically drop old data as new data arrives
        self.data_buffer = deque([0.0] * self.max_samples, maxlen=self.max_samples)

        self.setMinimumSize(400, 250)

    def set_value(self, val):
        # Clamp value within limits and append to history buffer
        clamped_val = max(self.min_val, min(self.max_val, val))
        self.data_buffer.append(clamped_val)
        self.update()  # Triggers paintEvent

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Plot Dimensions & Padding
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

        # --- Background Box ---
        painter.setBrush(QColor(25, 25, 30))
        painter.setPen(QPen(QColor(60, 60, 70), 1))
        painter.drawRect(0, 0, width, height)

        # Graph Canvas Area Fill
        painter.setBrush(QColor(15, 15, 20))
        painter.setPen(QPen(QColor(80, 80, 90), 2))
        painter.drawRect(graph_x, graph_y, graph_w, graph_h)

        # --- Title & Live Readout ---
        painter.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        painter.setPen(QColor(200, 200, 200))
        painter.drawText(padding_left, 25, f"{self.title}")

        current_val = self.data_buffer[-1]
        painter.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        painter.setPen(QColor(0, 230, 150))
        painter.drawText(width - padding_right - 150, 10, 150, 20, Qt.AlignmentFlag.AlignRight, f"{current_val:.1f} {self.unit}")
        # --- Grid Lines & Y-Axis Scale ---
        grid_pen = QPen(QColor(45, 45, 55), 1, Qt.PenStyle.DashLine)
        text_pen = QColor(130, 130, 140)
        painter.setFont(QFont("Arial", 8))

        num_horizontal_divisions = 4
        for i in range(num_horizontal_divisions + 1):
            ratio = i / num_horizontal_divisions
            y = graph_y + graph_h - (ratio * graph_h)
            val = self.min_val + ratio * (self.max_val - self.min_val)

            # Draw Gridline
            painter.setPen(grid_pen)
            painter.drawLine(int(graph_x), int(y), int(graph_x + graph_w), int(y))

            # Y-Axis Text
            painter.setPen(text_pen)
            painter.drawText(5, int(y + 4), padding_left - 10, 15, Qt.AlignmentFlag.AlignRight, f"{val:.0f}")

        # --- Plot Data Points ---
        if len(self.data_buffer) > 1:
            path = QPainterPath()
            step_x = graph_w / (self.max_samples - 1)

            val_range = self.max_val - self.min_val
            if val_range == 0:
                val_range = 1.0

            for i, val in enumerate(self.data_buffer):
                x = graph_x + i * step_x
                # Map value to Y pixel position (inverted coordinates in Qt UI)
                normalized_val = (val - self.min_val) / val_range
                y = graph_y + graph_h - (normalized_val * graph_h)

                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)

            # Draw Line
            painter.setPen(QPen(QColor(0, 200, 255), 2))
            painter.drawPath(path)

# ==========================================
# 3. Main Dashboard Window
# ==========================================
class TelemetryDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live RC Telemetry Ground Station")
        self.resize(850, 360)
        self.setStyleSheet("background-color: #121214;")

        # Create Layout
        main_layout = QHBoxLayout()
        central_widget = QWidget()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        # Initialize Real-Time Telemetry Graph Widget
        self.graph = TelemetryGraph(
            title="SIGNAL STRENGTH HISTORY", 
            unit="%", 
            min_val=-100, 
            max_val=100,
            max_samples=5000
        )

        main_layout.addWidget(self.graph)

        # Start Background Serial Listener
        self.serial_thread = SerialThread(port='COM4', baudrate=9600)
        self.serial_thread.data_received.connect(self.update_telemetry)
        self.serial_thread.start()

    def update_telemetry(self, motor_temp, esc_temp, speed):
        # Stream telemetry data directly into the graph widget
        self.graph.set_value(speed)

    def closeEvent(self, event):
        self.serial_thread.stop()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = TelemetryDashboard()
    window.show()
    sys.exit(app.exec())