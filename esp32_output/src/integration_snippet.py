# Create once before the video-processing loop:
# from esp32_output import ESP32WarningOutput
# output = ESP32WarningOutput(port="COM3")
#
# After each frame is assessed by block 4:
# assessment = risk_engine.evaluate(objects, frame.shape)
# output.send_state(assessment["level"])  # GREEN / YELLOW / RED
#
# In cleanup:
# output.send_state("FAULT", force=True)
# output.close()
