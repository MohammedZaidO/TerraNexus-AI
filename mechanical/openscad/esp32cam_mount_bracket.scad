// TerraScout X1 — Parametric ESP32-CAM (AI-Thinker OV2640) Mounting Bracket
// STATUS: Unvalidated CAD draft — verify lens clearance & tilt angle on lab chassis.
// Recommended hardware: 2x M3x10mm screws + nuts (chassis base), 2x M2x6mm (or zip-tie slots) for PCB.

pcb_width       = 27.5;   // AI-Thinker ESP32-CAM width (mm)
pcb_height      = 40.5;   // AI-Thinker ESP32-CAM height (mm)
wall            = 3.0;
tilt_deg        = 20;     // Downward tilt toward crop/soil canopy
base_depth      = 26.0;
m3_hole_d       = 3.4;

$fn = 36;

module base_plate() {
    difference() {
        cube([pcb_width + 2*wall + 8, base_depth, wall]);
        for (x = [6, pcb_width + 2*wall + 2]) {
            translate([x, base_depth/2, -0.5])
                cylinder(d=m3_hole_d, h=wall + 1);
        }
    }
}

module camera_cradle() {
    difference() {
        cube([pcb_width + 2*wall, wall + 4.5, pcb_height + wall]);
        // PCB slide-in slot
        translate([wall, wall, wall])
            cube([pcb_width, 2.2, pcb_height + 2]);
        // Front lens & flash LED clearance window
        translate([wall + 4, -1, wall + 8])
            cube([pcb_width - 8, wall + 7, pcb_height - 14]);
        // Zip-tie retention slots
        for (z = [12, 30]) {
            translate([-1, wall + 1, z])
                cube([pcb_width + 2*wall + 2, 2.5, 4.0]);
        }
    }
}

union() {
    base_plate();
    translate([4, base_depth - 6, wall - 0.5])
        rotate([-tilt_deg, 0, 0])
            camera_cradle();
}
