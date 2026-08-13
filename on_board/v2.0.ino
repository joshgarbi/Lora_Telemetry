#include <SoftwareSerial.h>

SoftwareSerial loraSerial(2, 3);  // Arduino RX, TX

const int thrtl_pin             = 4;
const int str_pin               = 5;
const int motor_temp_pin        = A0;
const int esc_temp_pin          = A1;
const int battery_voltage_pin   = A2;
const int waterIn_temp_pin      = A3;
const int waterOut_temp_pin     = A4;
const int flood_pin             = 6;

uint32_t packet_number     = 0;
uint32_t nextTransmission  = 0;

void setup() {
  Serial.begin(9600);
  loraSerial.begin(9600);

  pinMode(thrtl_pin, INPUT);
  pinMode(str_pin, INPUT);
  pinMode(flood_pin, INPUT);

  pinMode(motor_temp_pin, INPUT);
  pinMode(esc_temp_pin, INPUT);
  pinMode(battery_voltage_pin, INPUT);
  pinMode(waterIn_temp_pin, INPUT);
  pinMode(waterOut_temp_pin, INPUT);

  nextTransmission = millis();
}

void loop() {

  // Run telemetry at 100 Hz
  if ((long)(millis() - nextTransmission) >= 0) {

    nextTransmission += 10;

    // Read sensors
    uint16_t thrtl_duration =
        pulseIn(thrtl_pin, HIGH);

    uint16_t str_duration =
        pulseIn(str_pin, HIGH);

    uint32_t motor_temp =
        analogRead(motor_temp_pin);

    uint16_t esc_temp =
        analogRead(esc_temp_pin);

    uint16_t battery_voltage =
        analogRead(battery_voltage_pin);

    uint16_t waterIn_temp =
        analogRead(waterIn_temp_pin);

    uint16_t waterOut_temp =
        analogRead(waterOut_temp_pin);

    uint8_t flood =
        digitalRead(flood_pin);

    uint32_t timestamp = millis();

    // Build telemetry packet
    String packet =
        String(packet_number) + "|" +
        String(thrtl_duration) + "|" +
        String(str_duration) + "|" +
        String(motor_temp) + "|" +
        String(esc_temp) + "|" +
        String(battery_voltage) + "|" +
        String(waterIn_temp) + "|" +
        String(waterOut_temp) + "|" +
        String(flood) + "|" +
        String(timestamp);

    // Send to LoRa module
    loraSerial.println(packet);

    // Also display locally for debugging
    Serial.println(packet);

    packet_number++;
  }
}