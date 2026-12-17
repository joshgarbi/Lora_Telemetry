import serial
import argparse
import time

parser = argparse.ArgumentParser(description='Lora Telemetry Station')
parser.add_argument('--port', type=str, default='COM3', help='Serial port for telemetry data')
args = parser.parse_args()

SERIAL_PORT = args.port  # Default serial port for telemetry data

BAUD_RATE = 9600
WINDOW_MS = 10000

total_bytes = 0
total_packets = 0
lost_packets = 0
previous_packet_num = -1

try:
    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0) as ser:
        print(f"Connected to {SERIAL_PORT}. Listening...")
        time.sleep(1)
        ser.reset_input_buffer()
        
        buffer = ""
        start_time = time.time()
        end_time = start_time + (WINDOW_MS / 1000)

        while time.time() < end_time:
            if ser.in_waiting > 0:
                raw_data = ser.read(ser.in_waiting)
                total_bytes += len(raw_data)  # Track raw volume for bandwidth
                buffer += raw_data.decode('utf-8', errors='replace')

                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    decoded_data = line.strip()

                    if '|' in decoded_data:
                        parts = decoded_data.split('|')
                        if len(parts) >= 10:
                            try:
                                packet_num = int(parts[0])
                                if previous_packet_num != -1 and packet_num > previous_packet_num + 1:
                                    lost_packets += (packet_num - previous_packet_num - 1)
                                previous_packet_num = packet_num
                                total_packets += 1
                            except ValueError:
                                continue

            time.sleep(0.001)

        elapsed_time = time.time() - start_time
        expected_packets = total_packets + lost_packets
        
        # Bandwidth Calculations
        bytes_per_sec = total_bytes / elapsed_time
        bits_per_sec = bytes_per_sec * 8

        print("\n--- RESULTS ---")
        print(f"Elapsed Time:       {elapsed_time:.2f} s")
        print(f"Total Bytes:        {total_bytes} bytes")
        print(f"Actual Bandwidth:   {bytes_per_sec:.2f} B/s ({bits_per_sec:.2f} bps)")
        print(f"Max Serial Capacity:{BAUD_RATE / 10:.2f} B/s ({BAUD_RATE} bps)")
        print(f"Packets Received:   {total_packets}")
        print(f"Packets Lost:       {lost_packets}")
        if expected_packets > 0:
            print(f"Packet Loss Rate:   {(lost_packets / expected_packets) * 100:.2f}%")

except serial.SerialException as e:
    print(f"Serial error: {e}")