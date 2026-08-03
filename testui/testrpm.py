import sys
import math
import serial
import time
from PyQt6.QtCore import Qt, QPointF, QThread, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPolygonF
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel

# ==========================================
# 1. Threaded Serial Reader (Prevents UI Lag)
# ==========================================
class SerialThread(QThread):
    # Custom signal to emit parsed telemetry data: (motor_temp, esc_temp, speed)
    data_received = pyqtSignal(float, float, float)

    def __init__(self, port='COM14', baudrate=9600):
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

                        # print(f"Received: {decoded_data}")
                        self.data_received.emit(0, 0, float(decoded_data))  # Emit parsed telemetry values
                # Ignore malformed packets
        except Exception as e:
            print(f"Serial Error: {e}")

    def stop(self):
        self.running = False
        self.wait()

# ==========================================
# 2. Custom Analog Gauge Widget
# ==========================================
class AnalogGauge(QWidget):
    def __init__(self, title="SPEED", unit="MPH", min_val=0, max_val=100, parent=None):
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val
        self.current_val = min_val
        
        self.setMinimumSize(250, 250)

    def set_value(self, val):
        # Clamp value within gauge limits
        self.current_val = max(self.min_val, min(self.max_val, val))
        self.update()  # Triggers paintEvent

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        width = self.width()
        height = self.height()
        center = QPointF(width / 2.0, height / 2.0)
        radius = min(width, height) / 2.0 - 15

        # --- Draw Background Dial ---
        painter.setBrush(QColor(30, 30, 35))
        painter.setPen(QPen(QColor(80, 80, 90), 3))
        painter.drawEllipse(center, radius, radius)

        # Gauge sweep parameters (240-degree arc)
        start_angle = 150.0  # degrees (Bottom-Left)
        total_angle = 240.0  # degrees sweep clockwise

        # --- Draw Scale Ticks & Numbers ---
        painter.setPen(QPen(QColor(200, 200, 200), 2))
        num_ticks = 10
        for i in range(num_ticks + 1):
            val = self.min_val + (i / num_ticks) * (self.max_val - self.min_val)
            angle_deg = start_angle + (i / num_ticks) * total_angle
            angle_rad = math.radians(angle_deg)

            # Outer tick point
            x1 = center.x() + (radius - 5) * math.cos(angle_rad)
            y1 = center.y() + (radius - 5) * math.sin(angle_rad)
            # Inner tick point
            x2 = center.x() + (radius - 18) * math.cos(angle_rad)
            y2 = center.y() + (radius - 18) * math.sin(angle_rad)

            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # --- Draw Text (Title & Value) ---
        painter.setPen(QColor(220, 220, 220))
        painter.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        painter.drawText(int(center.x() - 50), int(center.y() + radius * 0.4), 100, 20, 
                         Qt.AlignmentFlag.AlignCenter, self.title)

        painter.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        painter.drawText(int(center.x() - 60), int(center.y() + radius * 0.65), 120, 30, 
                         Qt.AlignmentFlag.AlignCenter, f"{self.current_val:.0f} {self.unit}")

        # --- Draw Needle ---
        # Calculate current needle angle
        fraction = (self.current_val - self.min_val) / (self.max_val - self.min_val)
        needle_angle_deg = start_angle + (fraction * total_angle)
        needle_rad = math.radians(needle_angle_deg)

        # Needle tip and base corners
        tip_x = center.x() + (radius - 25) * math.cos(needle_rad)
        tip_y = center.y() + (radius - 25) * math.sin(needle_rad)

        base_angle_left = needle_rad + math.pi / 2
        base_angle_right = needle_rad - math.pi / 2
        
        p1 = QPointF(tip_x, tip_y)
        p2 = QPointF(center.x() + 6 * math.cos(base_angle_left), center.y() + 6 * math.sin(base_angle_left))
        p3 = QPointF(center.x() + 6 * math.cos(base_angle_right), center.y() + 6 * math.sin(base_angle_right))

        painter.setBrush(QColor(255, 60, 60))  # Vibrant Red Needle
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(QPolygonF([p1, p2, p3]))

        # Center Cap
        painter.setBrush(QColor(150, 150, 150))
        painter.drawEllipse(center, 8, 8)

# ==========================================
# 3. Main Dashboard Window
# ==========================================
class TelemetryDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live RC Telemetry Ground Station")
        self.resize(850, 320)
        self.setStyleSheet("background-color: #121214;")

        # Create Layout
        main_layout = QHBoxLayout()
        central_widget = QWidget()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        # Initialize Gauges
        self.Throttle = AnalogGauge(title="Throttle", unit="Percent", min_val=-100, max_val=100)

        main_layout.addWidget(self.Throttle)

        # Start Background Serial Listener
        # Update 'COM14' to match your DX-LR03 ground station USB port
        self.serial_thread = SerialThread(port='COM14', baudrate=9600)
        self.serial_thread.data_received.connect(self.update_telemetry)
        self.serial_thread.start()

    def update_telemetry(self, motor_temp, esc_temp, speed):
        # For this demo, we only update the Throttle gauge with speed
        self.Throttle.set_value(speed)

    def closeEvent(self, event):
        self.serial_thread.stop()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = TelemetryDashboard()
    window.show()
    sys.exit(app.exec())