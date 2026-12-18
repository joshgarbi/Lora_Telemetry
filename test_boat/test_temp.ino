// Pin & component constants
const int THERMISTOR_PIN = A0;
const float SERIES_RESISTOR = 10000.0;      // Value of your fixed resistor (10 kΩ)
const float NOMINAL_RESISTANCE = 10000.0;   // Resistance at 25°C (10 kΩ)
const float NOMINAL_TEMP_C = 25.0;          // Reference temperature (25°C)
const float B_COEFFICIENT = 3984.0;         // B25/85 Beta value from Vishay datasheet
const int ADC_MAX = 1023;                   // 10-bit ADC (use 4095 for ESP32/12-bit)

void setup() {
  Serial.begin(9600);
}

void loop() {
  // 1. Read the analog value (average a few samples to reduce noise)
  float adcTotal = 0;
  for (int i = 0; i < 10; i++) {
    adcTotal += analogRead(THERMISTOR_PIN);
    delay(10);
  }
  float adcAvg = adcTotal / 10.0;

  // 2. Convert ADC reading to thermistor resistance
  // Formula for thermistor connected between A0 and GND:
  float resistance = SERIES_RESISTOR * (adcAvg / (ADC_MAX - adcAvg));

  // 3. Calculate temperature using the Beta parameter equation
  float steinhart;
  steinhart = resistance / NOMINAL_RESISTANCE;       // (R/Ro)
  steinhart = log(steinhart);                        // ln(R/Ro)
  steinhart /= B_COEFFICIENT;                        // 1/B * ln(R/Ro)
  steinhart += 1.0 / (NOMINAL_TEMP_C + 273.15);      // + (1/To) in Kelvin
  steinhart = 1.0 / steinhart;                       // Invert to get Kelvin
  float tempC = steinhart - 273.15;                  // Convert to Celsius
  float tempF = (tempC * 9.0 / 5.0) + 32.0;          // Convert to Fahrenheit

  // 4. Print the results
  Serial.print("Resistance: ");
  Serial.print(resistance, 0);
  Serial.print(" Ω  |  Temp: ");
  Serial.print(tempC, 2);
  Serial.print(" °C  |  ");
  Serial.print(tempF, 2);
  Serial.println(" °F");

  delay(1000);
}
