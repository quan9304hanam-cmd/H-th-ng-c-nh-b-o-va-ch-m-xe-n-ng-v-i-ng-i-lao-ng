# Output block - ESP32

## Files
- `esp32/warning_output.ino`: ESP32 firmware.
- `src/esp32_output.py`: Python serial sender.
- `src/integration_snippet.py`: block-4 integration example.

## Pin map (edit to match your circuit)
- Green LED: GPIO25
- Yellow LED: GPIO26
- Red LED: GPIO27
- Active buzzer driver: GPIO18

## Protocol
USB serial, 115200 baud, newline terminated: `GREEN`, `YELLOW`, `RED`, `FAULT`.

## Test
1. Open the `.ino` in Arduino IDE, select your ESP32 board/COM port, upload.
2. Close Arduino Serial Monitor before running Python.
3. Install `pip install pyserial`.
4. Change `COM3` in `esp32_output.py` to the ESP32 COM port.
5. Run `python src/esp32_output.py`.

GREEN is steady; YELLOW flashes; RED flashes with pulsed buzzer. On startup and after 2 seconds without a valid command, ESP32 enters FAULT (red + buzzer).

Use a suitable transistor/MOSFET/relay driver and separate correctly rated power for lamps and buzzer. Never power high-current loads directly from ESP32 GPIO. Check module polarity. This is a prototype, not a certified industrial safety controller.
