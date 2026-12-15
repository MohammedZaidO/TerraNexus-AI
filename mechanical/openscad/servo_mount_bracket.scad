// =============================================================================
// TerraScout X1 — Parametric Servo Mount Bracket (SG90 / MG90S / MG996R)
// =============================================================================
// Set servo_type = "micro" (SG90 / MG90S) or "standard" (MG996R / DS3218).
// STATUS: Parametric CAD draft — NOT physically validated until printed & bench-tested.
// Print orientation: On L-bracket side face for maximum layer shear strength.

servo_type = "micro"; // "micro" (SG90/MG90S) or "standard" (MG996R)

body_w     = (servo_type == "standard") ? 40.8 : 23.2;
body_h     = (servo_type == "standard") ? 20.5 : 12.6;
ear_span   = (servo_type == "standard") ? 49.5 : 27.6;
screw_d    = (servo_type == "standard") ? 3.2  : 2.2;

wall_t     = 3.5;
base_depth = 24.0;
chassis_m3 = 3.4;

$fn = 36;

module servo_face() {
    face_w = ear_span + 12;
    face_h = body_h + 14;
    difference() {
        cube([face_w, wall_t, face_h]);
        // Servo body cutout
        translate([(face_w - body_w)/2, -1, (face_h - body_h)/2])
            cube([body_w, wall_t + 2, body_h]);
        // Mounting ear holes
        translate([(face_w - ear_span)/2, -1, face_h/2])
            rotate([-90, 0, 0]) cylinder(h = wall_t + 2, d = screw_d);
        translate([(face_w + ear_span)/2, -1, face_h/2])
            rotate([-90, 0, 0]) cylinder(h = wall_t + 2, d = screw_d);
    }
}

module chassis_base() {
    face_w = ear_span + 12;
    difference() {
        cube([face_w, base_depth, wall_t]);
        translate([10, base_depth/2, -1])
            cylinder(h = wall_t + 2, d = chassis_m3);
        translate([face_w - 10, base_depth/2, -1])
            cylinder(h = wall_t + 2, d = chassis_m3);
    }
}

union() {
    servo_face();
    chassis_base();
}
