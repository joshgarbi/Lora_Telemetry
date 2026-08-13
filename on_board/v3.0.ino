#include <SoftwareSerial.h>

SoftwareSerial loraSerial(2, 3); // Arduino RX, TX (using pins 2,3 at 9600 baud)

const int thrtl_pin           = 4;
const int str_pin             = 5;
const int motor_temp_pin      = A0;
const int esc_temp_pin        = A1;
const int battery_voltage_pin = A2;
const int waterIn_temp_pin    = A3;
const int waterOut_temp_pin   = A4;
const int flood_pin          = 6;

// Volatile variables modified inside the background Interrupt Service Routine
volatile unsigned long thrtl_start_time = 0;
volatile unsigned long str_start_time   = 0;
volatile uint16_t thrtl_duration        = 1500; // Default center pulse (1500us)
volatile uint16_t str_duration          = 1500;

const unsigned long transmission_interval = 20; // 50 Hz execution rate
unsigned long last_transmission_time     = 0;
unsigned long packet_number              = 0;

// Interrupt Service Routine for Port D (Pins 0 to 7)
ISR(PCINT2_vect) {
  uint32_t now = micros();
  uint8_t pind = PIND; // Read state of digital pins 0-7 simultaneously

  // Check Pin 4 (PD4) - Throttle
  if (pind & (1 << PD4)) {
    thrtl_start_time = now; // Rising edge
  } else if (thrtl_start_time > 0) {
    thrtl_duration = now - thrtl_start_time; // Falling edge
    thrtl_start_time = 0;
  }

  // Check Pin 5 (PD5) - Steering
  if (pind & (1 << PD5)) {
    str_start_time = now; // Rising edge
  } else if (str_start_time > 0) {
    str_duration = now - str_start_time; // Falling edge
    str_start_time = 0;
  }
}

void setup() {
  loraSerial.begin(9600);

  pinMode(thrtl_pin, INPUT);
  pinMode(str_pin, INPUT);
  pinMode(flood_pin, INPUT);

  // Enable Pin Change Interrupts on Port D for Pins 4 and 5
  PCICR  |= (1 << PCIE2);                       // Enable Port D pin change interrupt
  PCMSK2 |= (1 << PCINT20) | (1 << PCINT21);   // Enable PCINT20 (Pin 4) & PCINT21 (Pin 5)
}

void loop() {
  unsigned long current_time = millis();

  if (current_time - last_transmission_time >= transmission_interval) {
    last_transmission_time = current_time;

    // Atomically read volatile interrupt variables
    noInterrupts();
    uint16_t t_dur = thrtl_duration;
    uint16_t s_dur = str_duration;
    interrupts();

    int motor_temp      = analogRead(motor_temp_pin);
    int esc_temp        = analogRead(esc_temp_pin);
    int battery_voltage = analogRead(battery_voltage_pin);
    int waterIn_temp    = analogRead(waterIn_temp_pin);
    int waterOut_temp   = analogRead(waterOut_temp_pin);
    int flood           = digitalRead(flood_pin);

    // Stream directly to output without memory allocation delays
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