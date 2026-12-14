// =============================================================================
// TerraScout X1 — Parametric Soil Sample Chamber (OpenSCAD)
// =============================================================================
// Receives loose soil dumped from the articulated scoop and holds a capacitive
// soil moisture probe (standard ~23mm x 2mm PCB) at a repeatable insertion depth.
// STATUS: Parametric CAD draft — NOT physically validated until printed & bench-tested.
// Print orientation: Upright (bottom face on build plate), no supports needed.

// --- Adjustable Parameters (mm) ---
chamber_w       = 52.0;   // Inner width (wider than 42mm scoop)
chamber_l       = 56.0;   // Inner length
chamber_h       = 44.0;   // Inner height
wall_t          = 2.8;
probe_slot_w    = 24.5;   // Capacitive moisture sensor PCB width + clearance
probe_slot_t    = 3.2;    // PCB thickness + clearance
mount_tab_w     = 14.0;
mount_hole_d    = 3.4;    // M3 chassis mounting bolts
drain_hole_d    = 3.5;

$fn = 36;

module chamber_box() {
    difference() {
        cube([chamber_w + 2*wall_t, chamber_l + 2*wall_t, chamber_h + wall_t]);
        // Inner cavity
        translate([wall_t, wall_t, wall_t])
            cube([chamber_w, chamber_l, chamber_h + 2]);
        // Capacitive probe guide slot on front wall
        translate([(chamber_w + 2*wall_t - probe_slot_w)/2, -1, wall_t + 8])
            cube([probe_slot_w, wall_t + 2, chamber_h]);
        // Bottom drain / cleanout vents
        for (ix = [1:3]) {
            for (iy = [1:3]) {
                translate([
                    wall_t + ix * (chamber_w / 4),
                    wall_t + iy * (chamber_l / 4),
                    -1
                ])
                cylinder(h = wall_t + 2, d = drain_hole_d);
            }
        }
    }
}

module mounting_tabs() {
    for (side = [0, 1]) {
        x_pos = side == 0 ? -mount_tab_w : (chamber_w + 2*wall_t);
        for (y_pos = [8, chamber_l + 2*wall_t - 20]) {
            translate([x_pos, y_pos, 0])
            difference() {
                cube([mount_tab_w, 12, wall_t + 1.5]);
                translate([mount_tab_w/2, 6, -1])
                    cylinder(h = wall_t + 4, d = mount_hole_d);
            }
        }
    }
}

union() {
    chamber_box();
    mounting_tabs();
}
