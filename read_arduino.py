import serial
import time

PORT = "/dev/tty.usbmodem23519517562"
BAUD = 9600

ser = serial.Serial(PORT, BAUD, timeout=1)
time.sleep(2)

print(f"Listening on {PORT} ...")
while True:
    line = ser.readline().decode(errors="ignore").strip()
    if line:
        print(repr(line))