/*
 * TerraScout X1 — 02_Motor_Control_Test.ino
 * ELEVATE WHEELS OFF BENCH BEFORE RUNNING!
 * Tests Left & Right DC geared motors via TB6612FNG (or L298N with PIN_STBY = -1).
 *
 * Board: ESP32 Dev Module | Serial Monitor: 115200 baud
 */
const int PIN_L_IN1 = 27;
const int PIN_L_IN2 = 14;
const int PIN_L_PWM = 12;

const int PIN_R_IN1 = 19;
const int PIN_R_IN2 = 18;
const int PIN_R_PWM = 23;

const int PIN_STBY  = 13; // Set to -1 for L298N

const int PWM_CH_L = 0;
const int PWM_CH_R = 1;

void setMotor(int in1, int in2, int ch, float speed) {
  speed = constrain(speed, -0.6f, 0.6f); // Bench-safe 60% cap
  int duty = (int)(fabs(speed) * 255.0f);
  if (speed > 0.02f) {
    digitalWrite(in1, HIGH); digitalWrite(in2, LOW);
  } else if (speed < -0.02f) {
    digitalWrite(in1, LOW);  digitalWrite(in2, HIGH);
  } else {
    digitalWrite(in1, LOW);  digitalWrite(in2, LOW);
    duty = 0;
  }
  ledcWrite(ch, duty);
}

void stopMotors() {
  setMotor(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, 0.0f);
  setMotor(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, 0.0f);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_L_IN1, OUTPUT); pinMode(PIN_L_IN2, OUTPUT);
  pinMode(PIN_R_IN1, OUTPUT); pinMode(PIN_R_IN2, OUTPUT);
  if (PIN_STBY >= 0) { pinMode(PIN_STBY, OUTPUT); digitalWrite(PIN_STBY, HIGH); }

  ledcSetup(PWM_CH_L, 20000, 8); ledcAttachPin(PIN_L_PWM, PWM_CH_L);
  ledcSetup(PWM_CH_R, 20000, 8); ledcAttachPin(PIN_R_PWM, PWM_CH_R);
  stopMotors();

  Serial.println("=== 02 Motor Control Test (Wheels Elevated!) ===");
  Serial.println("Commands over Serial: f=Forward, b=Reverse, l=Left, r=Right, s=Stop");
}

void loop() {
  if (Serial.available()) {
    char c = tolower(Serial.read());
    if (c == 'f') { Serial.println("FORWARD"); setMotor(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, 0.45f); setMotor(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, 0.45f); }
    else if (c == 'b') { Serial.println("REVERSE"); setMotor(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, -0.45f); setMotor(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, -0.45f); }
    else if (c == 'l') { Serial.println("LEFT");    setMotor(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, -0.40f); setMotor(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, 0.40f); }
    else if (c == 'r') { Serial.println("RIGHT");   setMotor(PIN_L_IN1, PIN_L_IN2, PWM_CH_L, 0.40f);  setMotor(PIN_R_IN1, PIN_R_IN2, PWM_CH_R, -0.40f); }
    else if (c == 's') { Serial.println("STOP");    stopMotors(); }
  }
}
