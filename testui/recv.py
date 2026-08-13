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
                print(raw_data.decode('utf-8', errors='replace'), end='')  # Print raw data for debugging
                # Decode and replace unprintable/hex bytes gracefully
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
                                    # print(f"Packet: {packet_num}, Throttle: {throttle}, Steering: {steering}, Motor Temp: {motor_temp}, ESC Temp: {esc_temp}, Battery Voltage: {battery_voltage}, Water In Temp: {waterIn_temp}, Water Out Temp: {waterOut_temp}, Flood: {flood}, Timestamp: {time_stamp}")
                                except ValueError as e:
                                    print(f"Error parsing packet: {e}")
                            

            # Prevent 100% CPU core lockup
            time.sleep(0.01)

except SerialException as e:
    print(f"Error opening serial port: {e}")
except KeyboardInterrupt:
    print("\nProgram stopped by user.")