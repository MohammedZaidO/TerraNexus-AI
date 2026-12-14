/*
 * TerraScout X1 — 06_Ultrasonic_Test.ino
 * Tests HC-SR04 obstacle detection (<35 cm triggers forward stop).
 * CRITICAL: Wire ECHO -> 1k ohm -> GPIO35 -> 2k ohm -> GND to protect 3.3V ESP32 input!
 *
 * Serial Monitor: 115200 baud
 */
const int PIN_TRIG = 5;
const int PIN_ECHO = 35;
const float OBSTACLE_STOP_CM = 35.0f;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);
  Serial.println("=== 06 HC-SR04 Ultrasonic Obstacle Test ===");
}

void loop() {
  digitalWrite(PIN_TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  unsigned long us = pulseIn(PIN_ECHO, HIGH, 25000UL);
  if (us == 0) {
    Serial.println("distance_cm=null (no echo / out of range)");
  } else {
    float cm = (float)us * 0.0343f * 0.5f;
    Serial.printf("distance_cm=%.1f cm %s\n", cm, (cm < OBSTACLE_STOP_CM ? "[OBSTACLE STOP!]" : "[CLEAR]"));
  }
  delay(300);
}
