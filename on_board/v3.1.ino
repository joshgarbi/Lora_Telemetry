#include <SoftwareSerial.h>

// Move SoftwareSerial off Pins 2 & 3 so they can be used for attachInterrupt
SoftwareSerial loraSerial(8, 9); // RX = 8, TX = 9

const int thrtl_pin           = 2; // INT0
const int str_pin             = 3; // INT1
const int motor_temp_pin      = A0;
const int esc_temp_pin        = A1;
const int battery_voltage_pin = A2;
const int waterIn_temp_pin    = A3;
const int waterOut_temp_pin   = A4;
const int flood_pin           = 6;

volatile uint32_t thrtl_rise_us  = 0;
volatile uint32_t str_rise_us    = 0;
volatile uint16_t thrtl_duration = 1500;
volatile uint16_t str_duration   = 1500;

const unsigned long transmission_interval = 20; // 50 Hz
unsigned long last_transmission_time     = 0;
unsigned long packet_number              = 0;

void thrtl_isr() {
  uint32_t now = micros();
  if (digitalRead(thrtl_pin) == HIGH) {
    thrtl_rise_us = now;
  } else if (thrtl_rise_us > 0) {
    thrtl_duration = now - thrtl_rise_us;
    thrtl_rise_us = 0;
  }
}

void str_isr() {
  uint32_t now = micros();
  if (digitalRead(str_pin) == HIGH) {
    str_rise_us = now;
  } else if (str_rise_us > 0) {
    str_duration = now - str_rise_us;
    str_rise_us = 0;
  }
}

void setup() {
  loraSerial.begin(9600);

  pinMode(thrtl_pin, INPUT);
  pinMode(str_pin, INPUT);
  pinMode(flood_pin, INPUT);

  attachInterrupt(digitalPinToInterrupt(thrtl_pin), thrtl_isr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(str_pin), str_isr, CHANGE);
}

void loop() {
  unsigned long current_time = millis();

  if (current_time - last_transmission_time >= transmission_interval) {
    last_transmission_time = current_time;

    noInterrupts();
    uint16_t t_dur = thrtl_duration;
    uint16_t s_dur = str_duration;
    interrupts();

    int motor_temp      = 10;
    int esc_temp        = 20;
    int battery_voltage = 30;
    int waterIn_temp    = 40;
    int waterOut_temp   = 50;
    int flood           = digitalRead(flood_pin);

    loraSerial.print(packet_number);    loraSerial.print('|');
    loraSerial.print(t_dur);            loraSerial.print('|');
    loraSerial.print(s_dur);            loraSerial.print('|');
    loraSerial.print(motor_temp);       loraSerial.print('|');
    loraSerial.print(esc_temp);         loraSerial.print('|');
    loraSerial.print(battery_voltage); loraSerial.print('|');
    loraSerial.print(waterIn_temp);    loraSerial.print('|');
    loraSerial.print(waterOut_temp);   loraSerial.print('|');
    loraSerial.print(flood);           loraSerial.print('|');
    loraSerial.println(current_time);

    packet_number++;
  }
}