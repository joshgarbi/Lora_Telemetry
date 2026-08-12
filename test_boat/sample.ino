#include <SoftwareSerial.h>

// Define our software serial pins (RX on Pin 2, TX on Pin 3)
SoftwareSerial loraSerial(2, 3); 

void setup() {
  Serial.begin(9600);
  
  loraSerial.begin(9600); 
}

void loop() {
  // 1. Read your sensors (Placeholder values for this example)
  loraSerial.println(telemetryPacket);
  // Wait 200 milliseconds before sending the next update (5Hz refresh rate)
  delay(200); 