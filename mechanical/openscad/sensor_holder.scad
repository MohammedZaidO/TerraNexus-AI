// TerraScout X1 — Parametric Environmental & Ultrasonic Sensor Holder
// Holds HC-SR04 ultrasonic sensor (front) + DHT22 / BME280 module (top shelf)
// STATUS: Unvalidated CAD draft — verify transducer diameters on lab HC-SR04 unit.
// Recommended hardware: 2x M3x10mm screws + nuts for chassis mounting.

hcsr04_w        = 45.5;
hcsr04_h        = 21.0;
transducer_d    = 16.6;   // 16mm transducer + 0.6mm print clearance
transducer_cc   = 26.0;   // Center-to-center spacing
wall            = 3.0;
base_depth      = 24.0;
m3_hole_d       = 3.4;

$fn = 40;

module base_flange() {
    difference() {
        cube([hcsr04_w + 2*wall, base_depth, wall]);
        for (x = [8, hcsr04_w + 2*wall - 8]) {
            translate([x, base_depth/2, -0.5])
                cylinder(d=m3_hole_d, h=wall + 1);
        }
    }
}

module ultrasonic_faceplate() {
    difference() {
        cube([hcsr04_w + 2*wall, wall, hcsr04_h + wall + 4]);
        // Two 16.6mm ultrasonic transducer cutouts
        for (dx = [-transducer_cc/2, transducer_cc/2]) {
            translate([(hcsr04_w + 2*wall)/2 + dx, -0.5, wall + hcsr04_h/2 + 1])
                rotate([-90, 0, 0])
                    cylinder(d=transducer_d, h=wall + 1);
        }
        // Bottom 4-pin header clearance slot
        translate([(hcsr04_w + 2*wall)/2 - 7, -0.5, wall])
            cube([14, wall + 1, 5]);
    }
}

module env_sensor_shelf() {
    // Top ventilated shelf for DHT22 / BME280 (kept away from motor driver heat)
    translate([0, 0, hcsr04_h + wall + 4])
        difference() {
            cube([hcsr04_w + 2*wall, 18, wall]);
            translate([10, 9, -0.5]) cylinder(d=3.2, h=wall + 1);
            translate([hcsr04_w + 2*wall - 10, 9, -0.5]) cylinder(d=3.2, h=wall + 1);
        }
}

union() {
    base_flange();
    translate([0, base_depth - wall, 0]) ultrasonic_faceplate();
    translate([0, base_depth - 18, 0]) env_sensor_shelf();
}
