/*
 * TerraScout X1 — 03_Servo_Test.ino
 * Tests Sampling Arm (GPIO25) and Soil Scoop (GPIO26) servos within safe 15..165 deg limits.
 * IMPORTANT: Power servos from dedicated 5-6V 3A BEC + 1000uF cap (shared GND with ESP32).
 *
 * Library required: ESP32Servo (v3.0.5)
 * Serial Monitor: 115200 baud
 */
#include <ESP32Servo.h>

const int PIN_ARM_SERVO   = 25;
const int PIN_SCOOP_SERVO = 26;
const int MIN_ANGLE = 15;
const int MAX_ANGLE = 165;

Servo armServo;
Servo scoopServo;

void setup() {
  Serial.begin(115200);
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  armServo.setPeriodHertz(50);
  scoopServo.setPeriodHertz(50);
  armServo.attach(PIN_ARM_SERVO, 500, 2400);
  scoopServo.attach(PIN_SCOOP_SERVO, 500, 2400);

  armServo.write(MIN_ANGLE);
  scoopServo.write(MIN_ANGLE);
  Serial.println("=== 03 Servo Test (Safe limits 15..165 deg) ===");
}

void loop() {
  Serial.println("Stowed (15 / 15)");
  armServo.write(15); scoopServo.write(15); delay(1500);

  Serial.println("Midpoint (90 / 90)");
  armServo.write(90); scoopServo.write(90); delay(1500);

  Serial.println("Sampling Position (135 / 120)");
  armServo.write(135); scoopServo.write(120); delay(1500);

  Serial.println("Returning to Stowed (15 / 15)");
  armServo.write(15); scoopServo.write(15); delay(2000);
}
