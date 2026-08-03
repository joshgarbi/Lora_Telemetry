import serial
import time

SERIAL_PORT = 'COM14'
BAUD_RATE = 9600

try:
    # timeout=0 makes reads instant and non-blocking
    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0) as ser:
        print(f"Connected to {SERIAL_PORT} at {BAUD_RATE} baud. Listening...\n")
        
        time.sleep(1)
        ser.reset_input_buffer()
        
        while True:
            # Check if bytes are sitting in the buffer
            if ser.in_waiting > 0:
                # Read ALL available bytes right now
                raw_data = ser.read(ser.in_waiting)
                
                # Decode and replace unprintable/hex bytes gracefully
                decoded_data = raw_data.decode('utf-8', errors='replace')
                
                # print with end='' so we don't insert extra blank lines
                print(decoded_data, end='', flush=True)
                # print(decoded_data)
                
            # Prevent 100% CPU core lockup
            time.sleep(0.01)

except serial.SerialException as e:
    print(f"Error opening serial port: {e}")
except KeyboardInterrupt:
    print("\nProgram stopped by user.")