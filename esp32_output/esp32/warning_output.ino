#include <Arduino.h>

// Prototype pin map: LEDs via resistors; buzzer through transistor/MOSFET driver.
const uint8_t PIN_GREEN=25, PIN_YELLOW=26, PIN_RED=27, PIN_BUZZER=18;
const unsigned long TIMEOUT_MS=2000, BLINK_MS=400, BUZZER_MS=250;

enum State { GREEN_STATE, YELLOW_STATE, RED_STATE, FAULT_STATE };
State stateNow=FAULT_STATE;
unsigned long lastCommand=0, lastBlink=0, lastBuzzer=0;
bool blinkOn=false, buzzerOn=false;

void allOff() {
  digitalWrite(PIN_GREEN, LOW);
  digitalWrite(PIN_YELLOW, LOW);
  digitalWrite(PIN_RED, LOW);
  digitalWrite(PIN_BUZZER, LOW);
}
void setState(State s) {
  stateNow=s; lastBlink=millis(); lastBuzzer=millis();
  blinkOn=false; buzzerOn=false;
  allOff();
  if (s==GREEN_STATE) digitalWrite(PIN_GREEN,HIGH);
  if (s==RED_STATE || s==FAULT_STATE) {
    digitalWrite(PIN_RED,HIGH); digitalWrite(PIN_BUZZER,HIGH);
  }
}
void command(String cmd) {
  cmd.trim(); cmd.toUpperCase();
  if (cmd=="GREEN") { setState(GREEN_STATE); lastCommand=millis(); Serial.println("ACK:GREEN"); }
  else if (cmd=="YELLOW") { setState(YELLOW_STATE); lastCommand=millis(); Serial.println("ACK:YELLOW"); }
  else if (cmd=="RED") { setState(RED_STATE); lastCommand=millis(); Serial.println("ACK:RED"); }
  else if (cmd=="FAULT") { setState(FAULT_STATE); lastCommand=millis(); Serial.println("ACK:FAULT"); }
  else if (cmd.length()) Serial.println("ERR:UNKNOWN_COMMAND");
}
void readCommands() {
  static String buf="";
  while (Serial.available()) {
    char c=(char)Serial.read();
    if (c=='\\n') { command(buf); buf=""; }
    else if (c!='\\r' && buf.length()<32) buf+=c;
    else if (buf.length()>=32) { buf=""; Serial.println("ERR:TOO_LONG"); }
  }
}
void updateOutputs() {
  unsigned long now=millis();
  if (stateNow==GREEN_STATE) { allOff(); digitalWrite(PIN_GREEN,HIGH); return; }
  if (stateNow==YELLOW_STATE) {
    digitalWrite(PIN_GREEN,LOW); digitalWrite(PIN_RED,LOW); digitalWrite(PIN_BUZZER,LOW);
    if (now-lastBlink>=BLINK_MS) { lastBlink=now; blinkOn=!blinkOn; digitalWrite(PIN_YELLOW,blinkOn); }
    return;
  }
  digitalWrite(PIN_GREEN,LOW); digitalWrite(PIN_YELLOW,LOW);
  if (now-lastBlink>=BLINK_MS) { lastBlink=now; blinkOn=!blinkOn; digitalWrite(PIN_RED,blinkOn); }
  if (now-lastBuzzer>=BUZZER_MS) { lastBuzzer=now; buzzerOn=!buzzerOn; digitalWrite(PIN_BUZZER,buzzerOn); }
}
void setup() {
  pinMode(PIN_GREEN,OUTPUT); pinMode(PIN_YELLOW,OUTPUT);
  pinMode(PIN_RED,OUTPUT); pinMode(PIN_BUZZER,OUTPUT);
  allOff(); Serial.begin(115200); delay(200);
  lastCommand=millis(); setState(FAULT_STATE);
  Serial.println("OUTPUT_BLOCK_READY");
}
void loop() {
  readCommands();
  if (millis()-lastCommand>TIMEOUT_MS && stateNow!=FAULT_STATE) setState(FAULT_STATE);
  updateOutputs();
}
