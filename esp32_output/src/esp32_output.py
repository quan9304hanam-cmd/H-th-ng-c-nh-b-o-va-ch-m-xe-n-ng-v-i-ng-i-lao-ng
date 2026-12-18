"""USB serial interface from the PC to ESP32. Install: pip install pyserial"""
import time
import serial

class ESP32WarningOutput:
    VALID = {"GREEN", "YELLOW", "RED", "FAULT"}
    def __init__(self, port="COM3", baudrate=115200, timeout=1):
        self.ser = serial.Serial(port, baudrate, timeout=timeout)
        time.sleep(2)  # ESP32 may reboot when serial port opens
        self.last_state = None

    def send_state(self, state, force=False):
        state = state.strip().upper()
        if state not in self.VALID:
            raise ValueError(f"Invalid state: {state}")
        if force or state != self.last_state:
            self.ser.write((state + "\\n").encode("ascii"))
            self.ser.flush()
            self.last_state = state
            print("[ESP32 TX]", state)

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()

if __name__ == "__main__":
    out = ESP32WarningOutput(port="COM3")  # Change COM3 to your ESP32 COM port
    try:
        for state in ("GREEN", "YELLOW", "RED", "GREEN"):
            out.send_state(state, force=True)
            time.sleep(3)
    finally:
        out.close()
