import serial
import time
import math
from math import tanh

try:
    SerialException = serial.SerialException
except AttributeError:
    try:
        from serial.serialutil import SerialException
    except Exception:
        SerialException = Exception

SERIAL_PORT = 'COM3'
BAUD_RATE = 9600

try:
    # timeout=0 makes reads instant and non-blocking
    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0) as ser:
        print(f"Connected to {SERIAL_PORT} at {BAUD_RATE} baud. Listening...\n")
        
        time.sleep(1)
        ser.reset_input_buffer()
        buffer = ""
        
        while True:
            # Check if bytes are sitting in the buffer
            if ser.in_waiting > 0:
                # Read ALL available bytes right now
                raw_data = ser.read(ser.in_waiting)
                
                # Decode and replace unprintable/hex bytes gracefully
                buffer += raw_data.decode('utf-8', errors='replace')

                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    decoded_data = line.strip()

                    if not decoded_data:
                        continue

                    parts = decoded_data.split('|')

                    # Must have exactly 10 fields
                    if len(parts) != 10:
                        print(f"BAD FIELD COUNT ({len(parts)}): {repr(decoded_data)}")
                        continue

                    try:
                        packet_num = int(parts[0])
                        raw_throttle = float(parts[1])
                        steering = float(parts[2])
                        motor_temp = float(parts[3])
                        esc_temp = float(parts[4])
                        battery_voltage = float(parts[5])
                        waterIn_temp = float(parts[6])
                        waterOut_temp = float(parts[7])
                        flood = float(parts[8])
                        time_stamp = int(parts[9])

                    except ValueError as e:
                        print(f"BAD DATA: {repr(decoded_data)}")
                        print(f"Reason: {e}")
                        continue

                    # Your throttle conversion
                    if raw_throttle > 0:
                        throttle = -0.26455 * raw_throttle + 403.176
                    else:
                        throttle = -0.23697 * raw_throttle + 361.1374

                    print(
                        f"Packet: {packet_num}, "
                        f"Throttle: {throttle:.2f}, "
                        f"Steering: {steering:.0f}, "
                        f"Motor Temp: {motor_temp:.0f}, "
                        f"ESC Temp: {esc_temp:.0f}, "
                        f"Battery Voltage: {battery_voltage:.0f}, "
                        f"Water In Temp: {waterIn_temp:.0f}, "
                        f"Water Out Temp: {waterOut_temp:.0f}, "
                        f"Flood: {flood:.0f}, "
                        f"Timestamp: {time_stamp}"
                    )
                    

            # Prevent 100% CPU core lockup
            time.sleep(0.01)

except SerialException as e:
    print(f"Error opening serial port: {e}")
except KeyboardInterrupt:
    print("\nProgram stopped by user.")