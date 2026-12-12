// FIXTURE sketch: plant moisture alarm with a buzzer (Arduino Uno).
// Wiring: moisture sensor AOUT -> A0, active buzzer I/O -> D8, both on 5V/GND.
// No external libraries needed.

const uint8_t MOISTURE_PIN = A0;
const uint8_t BUZZER_PIN = 8;

// FIXTURE: placeholder, not a datasheet value. Calibrate by printing readings in dry
// soil and in wet soil, then pick a value in between (and flip the comparison below
// if your sensor reads lower when dry).
const int DRY_THRESHOLD = 600;

void setup() {
  Serial.begin(9600);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
}

void loop() {
  int reading = analogRead(MOISTURE_PIN);
  Serial.print(F("moisture raw="));
  Serial.println(reading);

  if (reading > DRY_THRESHOLD) {
    digitalWrite(BUZZER_PIN, HIGH);
    delay(200);
    digitalWrite(BUZZER_PIN, LOW);
  }
  delay(2000);
}
