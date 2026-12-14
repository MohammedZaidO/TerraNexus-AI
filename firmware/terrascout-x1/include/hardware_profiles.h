#pragma once

#include <stdint.h>

// =============================================================================
// TerraScout X1 — Configurable Hardware Profiles
// =============================================================================
// No physical pin assignment is assumed verified until bench-tested in the lab.
// Set any unused or uninstalled peripheral pin to PIN_UNASSIGNED (-1).
// Select active profile via build_flags (-D TERRASCOUT_PROFILE=...) or override
// using PROFILE_CUSTOM.

#define PROFILE_REF_A_TB6612_DHT22  1
#define PROFILE_REF_B_L298N_BME280  2
#define PROFILE_CUSTOM              99

#ifndef TERRASCOUT_PROFILE
#define TERRASCOUT_PROFILE PROFILE_REF_A_TB6612_DHT22
#endif

static constexpr int8_t PIN_UNASSIGNED = -1;

enum class MotorDriverType : uint8_t {
    TB6612FNG = 0,
    L298N     = 1,
};

enum class EnvSensorType : uint8_t {
    NONE   = 0,
    DHT22  = 1,
    BME280 = 2,
};

struct HardwareProfile {
    const char* name;

    // Motor driver
    MotorDriverType motor_driver;
    int8_t motor_l_in1;
    int8_t motor_l_in2;
    int8_t motor_l_pwm;
    int8_t motor_r_in1;
    int8_t motor_r_in2;
    int8_t motor_r_pwm;
    int8_t motor_stby; // TB6612FNG STBY pin (-1 for L298N)

    // Sampling arm servos (power from external 5V-6V BEC, NEVER from ESP32 3.3V/5V pin)
    int8_t servo_arm_pin;
    int8_t servo_scoop_pin;
    int8_t servo_aux_pin; // Optional nozzle / treatment servo

    // Soil moisture (capacitive ADC1 pin — avoid ADC2 when Wi-Fi is active!)
    int8_t soil_moisture_adc_pin;

    // Environmental sensor
    EnvSensorType env_sensor_type;
    int8_t dht_pin;
    int8_t i2c_sda_pin;
    int8_t i2c_scl_pin;
    uint8_t bme280_i2c_addr;

    // Optional soil temperature (DS18B20 OneWire or analog)
    int8_t soil_temp_pin;

    // Ultrasonic obstacle sensor (HC-SR04 with 5V->3.3V divider on ECHO!)
    int8_t ultrasonic_trig_pin;
    int8_t ultrasonic_echo_pin;

    // Optional GPS UART (UART2)
    int8_t gps_rx_pin;
    int8_t gps_tx_pin;
    uint32_t gps_baud;

    // Optional flow sensor (Hall-effect pulse input)
    int8_t flow_sensor_pin;

    // Optional EC / pH analog inputs (ADC1 only)
    int8_t ec_adc_pin;
    int8_t ph_adc_pin;

    // Pump MOSFET / relay driver
    int8_t pump_pin;
    bool pump_active_high;

    // Physical emergency stop (NC switch to GND with INPUT_PULLUP preferred)
    int8_t estop_pin;
    bool estop_active_low;

    // Optional battery voltage divider (ADC1)
    int8_t battery_adc_pin;
    float battery_divider_ratio; // e.g., (R1 + R2) / R2 for 12V -> <3.3V

    // Status LED
    int8_t status_led_pin;
};

inline HardwareProfile getActiveHardwareProfile() {
#if TERRASCOUT_PROFILE == PROFILE_REF_A_TB6612_DHT22
    // Reference Profile A: ESP32 DevKit (30/38-pin) + TB6612FNG + DHT22 + HC-SR04
    // All analog inputs strictly on ADC1 (GPIO32-39) so Wi-Fi does not conflict.
    return HardwareProfile{
        /*name*/ "REF_A_TB6612_DHT22",
        /*motor_driver*/ MotorDriverType::TB6612FNG,
        /*motor_l_in1*/ 26, /*motor_l_in2*/ 27, /*motor_l_pwm*/ 25,
        /*motor_r_in1*/ 14, /*motor_r_in2*/ 12, /*motor_r_pwm*/ 13,
        /*motor_stby*/  33,
        /*servo_arm_pin*/ 18, /*servo_scoop_pin*/ 19, /*servo_aux_pin*/ 23,
        /*soil_moisture_adc_pin*/ 34,
        /*env_sensor_type*/ EnvSensorType::DHT22,
        /*dht_pin*/ 4, /*i2c_sda_pin*/ 21, /*i2c_scl_pin*/ 22, /*bme280_i2c_addr*/ 0x76,
        /*soil_temp_pin*/ PIN_UNASSIGNED,
        /*ultrasonic_trig_pin*/ 5, /*ultrasonic_echo_pin*/ 35,
        /*gps_rx_pin*/ 16, /*gps_tx_pin*/ 17, /*gps_baud*/ 9600,
        /*flow_sensor_pin*/ PIN_UNASSIGNED,
        /*ec_adc_pin*/ PIN_UNASSIGNED,
        /*ph_adc_pin*/ PIN_UNASSIGNED,
        /*pump_pin*/ 15, /*pump_active_high*/ true,
        /*estop_pin*/ 32, /*estop_active_low*/ true,
        /*battery_adc_pin*/ 36, /*battery_divider_ratio*/ 5.0f,
        /*status_led_pin*/ 2,
    };
#elif TERRASCOUT_PROFILE == PROFILE_REF_B_L298N_BME280
    // Reference Profile B: ESP32 DevKit + L298N + BME280 (I2C) + HC-SR04
    return HardwareProfile{
        /*name*/ "REF_B_L298N_BME280",
        /*motor_driver*/ MotorDriverType::L298N,
        /*motor_l_in1*/ 26, /*motor_l_in2*/ 27, /*motor_l_pwm*/ 25,
        /*motor_r_in1*/ 14, /*motor_r_in2*/ 12, /*motor_r_pwm*/ 13,
        /*motor_stby*/  PIN_UNASSIGNED,
        /*servo_arm_pin*/ 18, /*servo_scoop_pin*/ 19, /*servo_aux_pin*/ 23,
        /*soil_moisture_adc_pin*/ 34,
        /*env_sensor_type*/ EnvSensorType::BME280,
        /*dht_pin*/ PIN_UNASSIGNED, /*i2c_sda_pin*/ 21, /*i2c_scl_pin*/ 22, /*bme280_i2c_addr*/ 0x76,
        /*soil_temp_pin*/ PIN_UNASSIGNED,
        /*ultrasonic_trig_pin*/ 5, /*ultrasonic_echo_pin*/ 35,
        /*gps_rx_pin*/ 16, /*gps_tx_pin*/ 17, /*gps_baud*/ 9600,
        /*flow_sensor_pin*/ PIN_UNASSIGNED,
        /*ec_adc_pin*/ PIN_UNASSIGNED,
        /*ph_adc_pin*/ PIN_UNASSIGNED,
        /*pump_pin*/ 15, /*pump_active_high*/ true,
        /*estop_pin*/ 32, /*estop_active_low*/ true,
        /*battery_adc_pin*/ 36, /*battery_divider_ratio*/ 5.0f,
        /*status_led_pin*/ 2,
    };
#else
    // Custom profile: fill in verified laboratory pins from docs/lab/PIN_ASSIGNMENT_AND_WIRING.md
    return HardwareProfile{
        /*name*/ "CUSTOM_LAB_PROFILE",
        /*motor_driver*/ MotorDriverType::TB6612FNG,
        /*motor_l_in1*/ PIN_UNASSIGNED, /*motor_l_in2*/ PIN_UNASSIGNED, /*motor_l_pwm*/ PIN_UNASSIGNED,
        /*motor_r_in1*/ PIN_UNASSIGNED, /*motor_r_in2*/ PIN_UNASSIGNED, /*motor_r_pwm*/ PIN_UNASSIGNED,
        /*motor_stby*/  PIN_UNASSIGNED,
        /*servo_arm_pin*/ PIN_UNASSIGNED, /*servo_scoop_pin*/ PIN_UNASSIGNED, /*servo_aux_pin*/ PIN_UNASSIGNED,
        /*soil_moisture_adc_pin*/ PIN_UNASSIGNED,
        /*env_sensor_type*/ EnvSensorType::NONE,
        /*dht_pin*/ PIN_UNASSIGNED, /*i2c_sda_pin*/ 21, /*i2c_scl_pin*/ 22, /*bme280_i2c_addr*/ 0x76,
        /*soil_temp_pin*/ PIN_UNASSIGNED,
        /*ultrasonic_trig_pin*/ PIN_UNASSIGNED, /*ultrasonic_echo_pin*/ PIN_UNASSIGNED,
        /*gps_rx_pin*/ PIN_UNASSIGNED, /*gps_tx_pin*/ PIN_UNASSIGNED, /*gps_baud*/ 9600,
        /*flow_sensor_pin*/ PIN_UNASSIGNED,
        /*ec_adc_pin*/ PIN_UNASSIGNED,
        /*ph_adc_pin*/ PIN_UNASSIGNED,
        /*pump_pin*/ PIN_UNASSIGNED, /*pump_active_high*/ true,
        /*estop_pin*/ PIN_UNASSIGNED, /*estop_active_low*/ true,
        /*battery_adc_pin*/ PIN_UNASSIGNED, /*battery_divider_ratio*/ 5.0f,
        /*status_led_pin*/ 2,
    };
#endif
}
