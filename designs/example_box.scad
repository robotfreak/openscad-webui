/* [Box Dimensions] */
// Width [slider: 10:100,0.1]
width = 50;
// Depth [slider: 10:100,0.1]
depth = 50;
// Height [slider: 5:50,0.1]
height = 30;

/* [Wall & Lid] */
// Wall thickness [slider: 0.5:5,0.1]
wall_thickness = 2;
// Has lid [checkbox]
has_lid = true;
// Lid fit tolerance [slider: 0:1,0.05]
lid_tolerance = 0.2;

/* [Details] */
// Corner radius [slider: 0:10,0.5]
corner_radius = 3;
// Material [dropdown: "PLA", "PETG", "ABS"]
material = "PLA";

module rounded_box(w, d, h, r) {
    minkowski() {
        cube([w - 2*r, d - 2*r, h - 2*r], center = true);
        sphere(r = r);
    }
}

module box() {
    difference() {
        rounded_box(width, depth, height, corner_radius);
        translate([0, 0, wall_thickness])
            rounded_box(width - 2*wall_thickness, depth - 2*wall_thickness, height, corner_radius);
    }
}

module lid() {
    tolerance = lid_tolerance;
    lid_h = wall_thickness * 2;
    difference() {
        rounded_box(width + tolerance, depth + tolerance, lid_h, corner_radius);
        translate([0, 0, -wall_thickness])
            rounded_box(width - 2*wall_thickness - tolerance, depth - 2*wall_thickness - tolerance, lid_h, corner_radius);
    }
}

box();

if (has_lid) {
    translate([0, depth + 10, 0])
        lid();
}
