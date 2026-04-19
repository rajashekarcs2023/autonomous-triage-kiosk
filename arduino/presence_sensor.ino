/*
 * Autonomous Triage Kiosk — Presence Sensor
 *
 * Reads an HC-SR04 ultrasonic distance sensor and emits discrete presence
 * events over USB serial at 9600 baud. The intake_agent.py process on the
 * host reads these events and triggers the kiosk flow.
 *
 * Protocol:
 *   "PERSON_NEAR"  — a person is within DETECTION_CM of the sensor
 *   "PERSON_GONE"  — the area has been clear for DEPART_HOLD_MS
 *
 * Events are only emitted on state transitions to avoid spamming the host.
 *
 * Wiring (HC-SR04 -> Arduino Uno):
 *   VCC  -> 5V
 *   GND  -> GND
 *   TRIG -> D9
 *   ECHO -> D10
 */

const uint8_t TRIG_PIN      = 9;
const uint8_t ECHO_PIN      = 10;

const int  DETECTION_CM     = 80;     // trigger distance
const int  DEPART_CM        = 120;    // release distance (hysteresis)
const unsigned long DEPART_HOLD_MS = 1500;  // must stay away this long
const unsigned long SAMPLE_MS      = 80;    // sensor polling period

bool personPresent = false;
unsigned long lastClearMs = 0;

long readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  unsigned long duration = pulseIn(ECHO_PIN, HIGH, 30000UL);
  if (duration == 0) {
    return 999;  // no echo -> treat as "far"
  }
  return (long)(duration * 0.0343 / 2.0);
}

void setup() {
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  Serial.begin(9600);
  while (!Serial) {}
  Serial.println("READY");
}

void loop() {
  long d = readDistanceCm();

  if (!personPresent && d > 0 && d < DETECTION_CM) {
    personPresent = true;
    Serial.println("PERSON_NEAR");
  } else if (personPresent) {
    if (d > DEPART_CM) {
      if (lastClearMs == 0) {
        lastClearMs = millis();
      } else if (millis() - lastClearMs > DEPART_HOLD_MS) {
        personPresent = false;
        lastClearMs = 0;
        Serial.println("PERSON_GONE");
      }
    } else {
      lastClearMs = 0;  // still near, reset the clear timer
    }
  }

  delay(SAMPLE_MS);
}
