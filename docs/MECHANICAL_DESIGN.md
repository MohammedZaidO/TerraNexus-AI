# TerraScout X1 — Soil Sampling Mechanism & Mechanical Design Guide

> **Validation Notice**: All CAD models (`mechanical/openscad/*.scad`) and assembly guidance in this document are **unvalidated engineering designs** prepared for rapid laboratory prototyping. Do not claim mechanical validation until parts are 3D-printed, mounted on the physical chassis, and tested with loose demonstration soil.

## 1. Mechanical Concept (2-DOF Articulated Scoop)

To maximize reliability with minimal moving parts, TerraScout X1 uses a **2-degree-of-freedom articulated scoop** mounted on the rear or side rail of a tracked or 4WD differential-drive chassis:

1. **Arm Lift Servo (`ServoChannel::ARM`)**: Lowers the scoop arm to ground level (`arm_lower_deg`, default `130°`), lifts the loaded scoop above the sample chamber (`arm_dump_deg`, default `40°`), and stows safely (`arm_stow_deg`, default `25°`).
2. **Scoop Tilt Servo (`ServoChannel::SCOOP`)**: Opens the scoop before lowering (`scoop_open_deg`, default `35°`), curls through loose soil (`scoop_dig_deg`, default `125°`), and tilts down to dump soil into the sample chamber (`scoop_dump_deg`, default `20°`).
3. **Sample Chamber**: Fixed chassis-mounted box with a vertical slot for a capacitive soil moisture probe and bottom drain vents.

This 2-servo design avoids linear actuators, lead screws, and gearboxes that jam in fine desert sand.

## 2. Reusable Open-Source Mechanical Design Guidance

Before printing custom parts in the university robotics lab, check whether existing open-source brackets or tracked rover chassis parts can be reused under permissive licenses:

| Category | Recommended Search / Ecosystem | License Verification Rule | Compatibility Notes |
|---|---|---|---|
| Tracked / 4WD Rover Chassis | Open-source Arduino/ESP32 tracked rover bases on Printables, Thingiverse, MakerWorld, or lab COTS kits (e.g., TT-motor 4WD acrylic/aluminum kits, Devastator/T100 tracked kits) | Verify each model's exact license page (prefer **MIT**, **Apache-2.0**, **CC BY 4.0**, or **CC BY-SA 4.0**; avoid **NC** if commercial/restricted terms conflict with competition rules) before reuse | Confirm chassis deck has at least 60 × 80 mm clear rear/side space and M3 mounting holes |
| SG90 / MG90S / MG996R Servo Horns & Brackets | Standard 2-DOF pan/tilt or micro-robotic arm brackets (commonly CC BY / MIT on Printables & GitHub) | Verify license on the specific download page and record attribution in lab notes | Our parametric `servo_mount_bracket.scad` switches between `"micro"` (SG90/MG90S) and `"standard"` (MG996R) in 1 line |
| Custom Soil Scoop & Sample Chamber | Custom parametric OpenSCAD parts in `mechanical/openscad/` (repository-owned) | Owned by Team The Elites under repository license | Guaranteed to fit capacitive moisture probe PCB (24.5 × 3.2 mm slot) |

> **Honesty Note**: Because Printables/Thingiverse/MakerWorld URLs and individual uploader licenses change over time and were not downloaded in this offline VM, do **not** assume any third-party STL is license-compatible until a team member opens its exact page in the lab and confirms the license tag.

## 3. Servo Torque & Hardware Requirements

- **Minimum demonstration option (very loose dry sand / potting soil, ~25–35 g payload)**: `MG90S` metal-gear micro servo (~1.8–2.2 kg·cm at 4.8–6V). Standard plastic-gear `SG90` (~1.5 kg·cm) can work for ultra-light dry demonstration soil but strips easily if the scoop hits a pebble or compacted soil.
- **Recommended lab option**: `MG996R` (or `DS3218` / `S3003`) metal-gear standard servo (~9–11 kg·cm at 6V) for the **Arm Lift** axis, paired with `MG90S` for the **Scoop Tilt** axis.
- **Power requirement**: Power all servos from a dedicated **5V–6V 3A+ buck converter (BEC)** with common GND to the ESP32. **Never** power servos from the ESP32 3.3V or VIN/5V USB pin.

## 4. Adjustable Movement Limits (`include/config.h`)

All servo angles are hard-clamped inside `Esp32ServoDriver` and `SamplingStateMachine`:

| Axis | Safe Min | Safe Max | Stow | Lower / Dig | Dump |
|---|---:|---:|---:|---:|---:|
| Arm (`ARM`) | `15°` | `145°` | `25°` | `130°` | `40°` |
| Scoop (`SCOOP`) | `10°` | `150°` | `35°` (open) | `125°` (dig) | `20°` |
| Aux Nozzle (`AUX`) | `15°` | `165°` | `90°` | — | — |

Before running `SAMPLE_SOIL`, run `examples/component_tests/02_servo_sweep_test/main.cpp` with the horn detached, verify neutral/stow alignment, attach the horn, and tune `ServoLimits` in `firmware/terrascout-x1/include/config.h` so neither servo ever binds against the chassis.

## 5. Parametric OpenSCAD Parts & 3D Printing Estimates

| File | Purpose | Print Orientation | Material / Settings | Estimated Filament | Estimated Print Time |
|---|---|---|---|---:|---:|
| `mechanical/openscad/soil_scoop.scad` | Articulated digging scoop | Flat on back wall (no supports) | PETG or PLA+, 0.2 mm layer, 3 walls, 25% gyroid | ~22 g | ~1 h 15 m |
| `mechanical/openscad/sample_chamber.scad` | Probe chamber with drain vents | Upright on base (no supports) | PETG or PLA+, 0.2 mm layer, 3 walls, 20% infill | ~34 g | ~1 h 50 m |
| `mechanical/openscad/servo_mount_bracket.scad` | Chassis servo bracket (micro/standard) | Side face on plate (layer lines resist lift torque) | PETG or PLA+, 0.2 mm layer, 4 walls, 35% infill | ~14 g (micro) / ~24 g (std) | ~45 m |

*Total estimated filament for one complete scoop assembly (2 brackets + scoop + chamber): **~85–105 g** (~4–5 hours on a standard Prusa/Bambu/Ender printer).*

## 6. Mechanical Assembly Instructions (Rapid Lab Workflow)

1. **Export STLs**: Open each `.scad` file in OpenSCAD, adjust `servo_type` (`"micro"` or `"standard"`) and `probe_slot_w` to match the lab's exact servos and moisture probe, press `F6` (Render), and export `.stl`.
2. **Test-fit servos before bolting**: Insert servos into `servo_mount_bracket`, fasten with M2 (micro) or M3 (standard) screws.
3. **Mount sample chamber**: Bolt `sample_chamber` onto the rear/side chassis deck using 4× M3 × 10 mm bolts and locknuts. Slide the capacitive soil moisture probe into the front PCB guide slot so its sensing area sits ~10 mm above the chamber floor; secure the top electronics with silicone/heat-shrink away from damp soil.
4. **Mount arm servo & linkage**: Mount the Arm servo bracket so the arm reaches ground level at `~130°` and clears the top rim of the sample chamber at `~40°`. Connect a rigid 90–120 mm arm link (3D-printed bar or aluminum strip) from the Arm servo horn to the Scoop servo bracket.
5. **Attach scoop**: Fasten `soil_scoop` to the Scoop servo horn with 2× M2 screws.
6. **Dry-run calibration**: Run Component Test `02_servo_sweep_test` without soil, confirm zero mechanical binding, then test the full 9-state `SAMPLE_SOIL` FSM (`IDLE -> LOWERING -> COLLECTING -> LIFTING -> DUMPING -> SETTLING -> MEASURING -> COMPLETED`) with loose demonstration soil.
