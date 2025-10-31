#include <Arduino.h>
#include "FastAccelStepper.h"

#define LED 33
#define MOTOR_A_STEP 13
#define MOTOR_A_DIR 25

#define MOTOR_B_STEP 14
#define MOTOR_B_DIR 27

#define MOTOR_C_STEP 18
#define MOTOR_C_DIR 19

#define ENC_BACK 35
#define ENC_LEFT 32
#define ENC_RIGHT 34

#define HOME_ACCELERATION 2000
#define HOME_SPEED 100000
#define NORMAL_ACCLERATION 2000
#define NORMAL_SPEED 40000

FastAccelStepperEngine controller = FastAccelStepperEngine();
FastAccelStepper *stepper_a = NULL;
FastAccelStepper *stepper_b = NULL;
FastAccelStepper *stepper_c = NULL;

int move_by_a = 20000;
int move_by_b = 14000;
int move_by_c = 25000;

void flashIndicator(){
  digitalWrite(LED, HIGH);
  delay(1000);
  digitalWrite(LED, LOW);
}

void homeA(){
  stepper_a->setSpeedInHz(HOME_SPEED);
  stepper_a->setAcceleration(HOME_ACCELERATION);

  bool home = true;
  bool left_sensor_hit = false;

  Serial.println("Homing stepper_a ..");
  while (home){
    
    int val_left = map(analogReadMilliVolts(ENC_LEFT), 900, 2600, 0, 1000);
    int val_back = map(analogReadMilliVolts(ENC_BACK), 900, 2600, 0, 1000);
    int val_right = map(analogReadMilliVolts(ENC_RIGHT), 900, 2600, 0, 1000);

    // Serial.print(val_left); Serial.print('|'); Serial.print(val_back); Serial.print('|'); Serial.println(val_right);
    if (val_left >= 800 && left_sensor_hit != true){
      stepper_a->stopMove();
      left_sensor_hit = true;
      home = false;
    } else if (!left_sensor_hit) {
      stepper_a->move(10);
    } else if (val_left <= 300 && left_sensor_hit != true){
      stepper_a->setSpeedInHz(1000);
    }
    // } else if (val_right >= 800 && left_sensor_hit != true){
    //   stepper_a->move(-5000);
    // }
  }
  Serial.println("stepper_a homing complete");
  stepper_a->setCurrentPosition(0);
  stepper_a->setAcceleration(NORMAL_ACCLERATION);
  stepper_a->setSpeedInHz(NORMAL_SPEED);

  flashIndicator();
  stepper_a->move(move_by_a);
}

void setup() {
  Serial.begin(115200);
  
  pinMode(ENC_BACK, INPUT);
  pinMode(ENC_LEFT, INPUT);
  pinMode(ENC_RIGHT, INPUT);
  pinMode(LED, OUTPUT);

  controller.init();
  stepper_a = controller.stepperConnectToPin(MOTOR_A_STEP);
  stepper_b = controller.stepperConnectToPin(MOTOR_B_STEP);
  stepper_c = controller.stepperConnectToPin(MOTOR_C_STEP);
  
  stepper_a->setDirectionPin(MOTOR_A_DIR);
  stepper_a->setAutoEnable(true);
  homeA();
  // stepper_a->setSpeedInHz(60000);       // 500 steps/s
  // stepper_a->setAcceleration(10000);    // 100 steps/s²
  // stepper_a->move(move_by_a);

  stepper_b->setDirectionPin(MOTOR_B_DIR);
  stepper_b->setAutoEnable(true);
  stepper_b->setSpeedInHz(10000);
  stepper_b->setAcceleration(5000);
  stepper_b->move(move_by_b);

  stepper_c->setDirectionPin(MOTOR_C_DIR);
  stepper_c->setAutoEnable(true);
  stepper_c->setSpeedInHz(8000);
  stepper_c->setAcceleration(2500);
  stepper_c->move(move_by_c);

}

struct Readings {
  int left;
  int back;
  int right;
};

Readings getReadings(){
  Readings r;
  r.left = map(analogReadMilliVolts(ENC_LEFT), 900, 2600, 0, 1000);
  r.back = map(analogReadMilliVolts(ENC_BACK), 900, 2600, 0, 1000);
  r.right = map(analogReadMilliVolts(ENC_RIGHT), 900, 2600, 0, 1000);
  return r;
}

void loop() {
  
  if (!stepper_a->isRunning()){
    move_by_a *= -1;
    stepper_a->move(move_by_a);
    Readings vals = getReadings();
    Serial.print("left="); Serial.print(vals.left); Serial.print('|');
    Serial.print("back="); Serial.print(vals.back); Serial.print('|');
    Serial.print("right="); Serial.println(vals.right);
  }

  if (!stepper_b->isRunning()){
    move_by_b *= -1;
    stepper_b->move(move_by_b);
  }

  if (!stepper_c->isRunning()){
    move_by_c *= -1;
    stepper_c->move(move_by_c);
  }
  
  // digitalWrite(LED, HIGH);
  // delay(DELAY);
  // digitalWrite(LED, LOW);
  // delay(DELAY);
}
