#include <AltSoftSerial.h>
AltSoftSerial loraSerial;   // RX 8, TX 9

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
volatile unsigned long thrtlRise, strRise;
volatile unsigned int thrtlWidth, strWidth;

const unsigned long SEND_INTERVAL = 20;  // ms, tune this
unsigned long last_send = 0;              // global

unsigned long packet_number     = 0;

void thrtlISR() {
  if (digitalRead(2)) thrtlRise = micros();
  else thrtlWidth = micros() - thrtlRise;
}

void strISR() {
  if (digitalRead(3)) strRise = micros();
  else strWidth = micros() - strRise;
}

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

  attachInterrupt(digitalPinToInterrupt(thrtl_pin), thrtlISR, CHANGE);
  attachInterrupt(digitalPinToInterrupt(str_pin), strISR, CHANGE);
}

void loop() {

    current_time = millis();

    // Read sensors
    noInterrupts();
    unsigned int thrtl_duration = thrtlWidth;
    unsigned int str_duration = strWidth;
    interrupts();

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

    if (millis() - last_send >= SEND_INTERVAL) {
      last_send = millis();
      // read sensors, build packet
      loraSerial.println(packet);
      packet_number++;
    }
    
}