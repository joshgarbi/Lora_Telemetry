#include <SoftwareSerial.h>

// Define our software serial pins (RX on Pin 2, TX on Pin 3)
SoftwareSerial loraSerial(2, 3); 

int thrtl_pin = 4; // Pin connected to the throttle signal
int str_pin = 5; // Pin connected to the steering signal

void setup() {
  Serial.begin(9600);
  loraSerial.begin(9600);
  pinMode(thrtl_pin, INPUT);
  pinMode(str_pin, INPUT);
}

void loop() {
  // Measures how long the pin stays HIGH (in microseconds)
  unsigned long duration = pulseIn(thrtl_pin, HIGH);
  unsigned long duration2 = pulseIn(str_pin, HIGH);

  String thrtl_data = "";
  String str_data = "";


  if (duration > 0) {
    if (duration >= 1524) {
      Serial.println(-0.26455 * duration + 403.1746);
      loraSerial.println(-0.26455 * duration + 403.1746);
    }
    else {
      Serial.println(-0.23697 * duration + 361.1374);
      loraSerial.println(-0.23697 * duration + 361.1374);
    }
  } else {
    Serial.println("No PWM signal detected");
  }

  if (duration2 > 0) {
    if (duration2 >= 1524) {
      Serial.println(-0.26455 * duration2 + 403.1746);
      loraSerial.println(-0.26455 * duration2 + 403.1746);
    }
    else {
      Serial.println(-0.23697 * duration2 + 361.1374);
      loraSerial.println(-0.23697 * duration2 + 361.1374);
    }
  } else {
    Serial.println("No PWM signal detected");
  }

  delay(15);
}