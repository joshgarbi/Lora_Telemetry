void setup() {
  Serial.begin(9600);
  pinMode(6, INPUT);

}

void loop() {
  int waterdetected = digitalRead(6);
  Serial.println(waterdetected);

}
