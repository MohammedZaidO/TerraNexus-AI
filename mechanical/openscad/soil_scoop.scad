// =============================================================================
// TerraScout X1 — Parametric Lightweight Soil Scoop (OpenSCAD)
// =============================================================================
// Designed for loose demonstration soil (sandy loam / potting mix).
// STATUS: Parametric CAD draft — NOT physically validated until printed & bench-tested.
// Print orientation: Flat on back wall (0 deg overhang on scoop cavity), 0.2mm layer,
// 3 perimeters, 25% gyroid infill, PETG or PLA+.

// --- Adjustable Parameters (mm) ---
scoop_width      = 42.0;   // Inner width of scoop
scoop_length     = 52.0;   // Front-to-back length
scoop_depth      = 24.0;   // Cavity height
wall_t           = 2.6;    // Wall thickness
lip_bevel        = 10.0;   // Angled digging front lip length
horn_boss_d      = 16.0;   // Servo horn mounting boss diameter
horn_hole_d      = 2.2;    // M2 mounting screw hole (adjust for SG90/MG90S/MG996R horn)
horn_spacing     = 9.0;    // Distance between horn screw holes
arm_pivot_offset = 12.0;   // Pivot offset behind back wall

$fn = 48;

module scoop_body() {
    difference() {
        // Outer shell
        hull() {
            cube([scoop_width + 2*wall_t, scoop_length, scoop_depth + wall_t]);
            translate([0, scoop_length, 0])
                cube([scoop_width + 2*wall_t, lip_bevel, wall_t]);
        }
        // Inner cavity
        translate([wall_t, wall_t, wall_t])
            hull() {
                cube([scoop_width, scoop_length - wall_t + 1, scoop_depth + 2]);
                translate([0, scoop_length - wall_t, 0])
                    cube([scoop_width, lip_bevel + 1, 2]);
            }
    }
}

module servo_horn_mount() {
    translate([(scoop_width + 2*wall_t)/2, -arm_pivot_offset/2, (scoop_depth + wall_t)/2])
    rotate([90, 0, 0])
    difference() {
        union() {
            cylinder(h = arm_pivot_offset, d = horn_boss_d, center = true);
            translate([0, 0, arm_pivot_offset/4])
                cube([horn_boss_d, horn_boss_d, arm_pivot_offset/2], center = true);
        }
        // Center shaft clearance
        cylinder(h = arm_pivot_offset + 2, d = 5.5, center = true);
        // Two M2 horn screw holes
        translate([-horn_spacing/2, 0, 0])
            cylinder(h = arm_pivot_offset + 2, d = horn_hole_d, center = true);
        translate([horn_spacing/2, 0, 0])
            cylinder(h = arm_pivot_offset + 2, d = horn_hole_d, center = true);
    }
}

union() {
    scoop_body();
    servo_horn_mount();
}
