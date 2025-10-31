#include <Arduino.h>
#include "FastAccelStepper.h"

#define LED 33
#define MOTOR_A_STEP 13
#define MOTOR_A_DIR 25


#define MOTOR_B_STEP 14
#define MOTOR_B_DIR 27

#define MOTOR_C_STEP 18
#define MOTOR_C_DIR 19

// #define ENC_BACK 35
// #define ENC_LEFT 32
// #define ENC_RIGHT 34

#define LIMIT_B 32
#define CONTROL_STEP 500

#define HOME_ACCELERATION 500
#define HOME_SPEED 1000

#define NORMAL_ACCLERATION 1000
#define NORMAL_SPEED 2000

FastAccelStepperEngine controller = FastAccelStepperEngine();
FastAccelStepper *stepper_a = NULL;
FastAccelStepper *stepper_b = NULL;
FastAccelStepper *stepper_c = NULL;

int move_by_a = 20000;
int move_by_b = 45000;
int move_by_c = 15000;
volatile bool stepperBLimitHit = false;
volatile unsigned long lastInterruptTime = 0;
bool bShouldMove = false;


void flashIndicator(){
  digitalWrite(LED, HIGH);
  delay(1000);
  digitalWrite(LED, LOW);
}

void IRAM_ATTR stop_stepper_b(){
  unsigned long now = millis();
  if (now - lastInterruptTime > 200){
    stepperBLimitHit = true;
    lastInterruptTime = now;
  }
}

void homeB(){
  stepper_b->setSpeedInHz(HOME_SPEED);
  stepper_b->setAcceleration(HOME_ACCELERATION);
  while (!stepperBLimitHit && !digitalRead(LIMIT_B)){
    stepper_b->move(-1);
  } 
  stepper_b->stopMove();
  bShouldMove = true;
  stepper_b->setAcceleration(NORMAL_ACCLERATION);
  stepper_b->setSpeedInHz(NORMAL_SPEED);
  stepper_b->moveTo(5000, true);
  stepper_b->setCurrentPosition(0);
  flashIndicator();
}

void setup() {
  Serial.begin(115200);

  pinMode(LIMIT_B, INPUT_PULLDOWN);
  attachInterrupt(digitalPinToInterrupt(LIMIT_B), stop_stepper_b, RISING);
  pinMode(LED, OUTPUT);

  controller.init();
  stepper_a = controller.stepperConnectToPin(MOTOR_A_STEP);
  stepper_b = controller.stepperConnectToPin(MOTOR_B_STEP);
  stepper_c = controller.stepperConnectToPin(MOTOR_C_STEP);

  stepper_a->setDirectionPin(MOTOR_A_DIR);
  stepper_a->setAutoEnable(true);
  stepper_a->setAcceleration(NORMAL_ACCLERATION);
  stepper_a->setSpeedInHz(NORMAL_SPEED);
  
  stepper_b->setDirectionPin(MOTOR_B_DIR);
  stepper_b->setAutoEnable(true);

  stepper_c->setDirectionPin(MOTOR_C_DIR);
  stepper_c->setAutoEnable(true);
  stepper_c->setAcceleration(NORMAL_ACCLERATION);
  stepper_c->setSpeedInHz(NORMAL_SPEED);
  
  homeB();

}

// struct Readings {
//   int left;
//   int back;
//   int right;
// };

// Readings getReadings(){
//   Readings r;
//   r.left = map(analogReadMilliVolts(ENC_LEFT), 900, 2600, 0, 1000);
//   r.back = map(analogReadMilliVolts(ENC_BACK), 900, 2600, 0, 1000);
//   r.right = map(analogReadMilliVolts(ENC_RIGHT), 900, 2600, 0, 1000);
//   return r;
// }

void moveB(int step){
  if (!digitalRead(LIMIT_B)){
    bShouldMove = true;
    stepper_b->move(step);
  }
}

void loop() {
  // Readings vals = getReadings();
  // Serial.print(vals.left); Serial.print('|'); Serial.print(vals.back); Serial.print('|'); Serial.println(vals.right);

  // Handle incoming serial commands (non-blocking)
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "A+") stepper_a->move(CONTROL_STEP);
    else if (cmd == "A-") stepper_a->move(-CONTROL_STEP);
    else if (cmd == "B+") moveB(CONTROL_STEP);
    else if (cmd == "B-") moveB(-CONTROL_STEP);
    else if (cmd == "C+") stepper_c->move(CONTROL_STEP);
    else if (cmd == "C-") stepper_c->move(-CONTROL_STEP);
    else if (cmd == "STOP") {
      stepper_a->stopMove();
      stepper_b->stopMove();
      stepper_c->stopMove();
    }
  }

  if (!stepper_b->isRunning()){
    bShouldMove = false;
  }

}
