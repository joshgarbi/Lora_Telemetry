#include <SoftwareSerial.h>

SoftwareSerial loraSerial(8, 9);  // Arduino RX, TX

const int thrtl_pin             = 2;
const int str_pin               = 3;
const int motor_temp_pin        = A0;
const int esc_temp_pin          = A1;
const int battery_voltage_pin   = A2;
const int waterIn_temp_pin      = A3;
const int waterOut_temp_pin     = A4;
const int flood_pin             = 6;
unsigned long current_time      = 0;
unsigned long elapsed_time      = 0;

unsigned long packet_number     = 0;

void setup() {
  loraSerial.begin(9600);

  pinMode(thrtl_pin, INPUT);
  pinMode(str_pin, INPUT);
  pinMode(flood_pin, INPUT);

  pinMode(motor_temp_pin, INPUT);
  pinMode(esc_temp_pin, INPUT);
  pinMode(battery_voltage_pin, INPUT);
  pinMode(waterIn_temp_pin, INPUT);
  pinMode(waterOut_temp_pin, INPUT);
}

void loop() {

    current_time = millis();

    // Read sensors
    unsigned long thrtl_duration =
        pulseIn(thrtl_pin, HIGH);

    unsigned long str_duration =
        pulseIn(str_pin, HIGH);

    int motor_temp =
        20;

    int esc_temp =
        30;

    int battery_voltage =
        40;

    int waterIn_temp =
        50;

    int waterOut_temp =
        60; 

    int flood =
        digitalRead(flood_pin);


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
        String(current_time);

    // Send to LoRa module
    loraSerial.println(packet);

    packet_number++;

    elapsed_time = millis() - current_time;

    if (elapsed_time < 100) {
        delay(100 - elapsed_time);  // Maintain a 1-second loop interval
    }

    
    
  
    
}