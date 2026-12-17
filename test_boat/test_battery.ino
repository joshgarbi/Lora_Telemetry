void setup() {
  Serial.begin(9600);
}

void loop() {
  int raw = analogRead(A5);
  float voltage = raw * (5.0 / 1023.0);
  Serial.println(voltage * 2.7696335, 3);
  delay(200);
}