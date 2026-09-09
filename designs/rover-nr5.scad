include <roundedCube.scad>

$fn=50;
module neopixel_ring24() {
    difference() {
       cylinder(h=6, d=74, center=true);
       cylinder(h=6.2, d=50, center=true);
       
       translate([0,0,-1]) difference() {
       cylinder(h=6, d=70, center=true);
       cylinder(h=6.2, d=54, center=true);
       } 
    }
}

module neopixel_ring16() {
    difference() {
       cylinder(h=6, d=53, center=true);
       cylinder(h=6.2, d=32, center=true);
       
       translate([0,0,-1]) difference() {
       cylinder(h=6, d=51, center=true);
       cylinder(h=6.2, d=34, center=true);
       } 
    }
}

module buegel() {
    difference() {
       cylinder(h=6, d=50, center=true);
       cylinder(h=6.2, d=30, center=true);
       translate([-28,0,0]) rotate([0,0,45]) cube([46,46,7], center=true); 
       translate([28,0,0]) rotate([0,0,45]) cube([46,46,7], center=true);
       translate([0,-20,0]) cube([60,40,7], center=true);

        }
}    

module gc9a01_display_cutout() {
    union() {
        translate([  0,  0,-0.1]) cylinder(d=33,h=3.5, center=true);
        translate([-15,-15,-0.1]) cylinder(d=3, h=3.5, center=true);
        translate([ 15,-15,-0.1]) cylinder(d=3, h=3.5, center=true);
        translate([ 15, 15,-0.1]) cylinder(d=3, h=3.5, center=true);
        translate([-15, 15,-0.1]) cylinder(d=3, h=3.5, center=true);
    }
}

module neopixel_cutout() {
    union() {
        translate([  0,  0,-0.1]) cube([4,12,3.5], center=true);
    }
}

module nose_form() {
    difference() {
        hull() {
            translate([  0, 10,0]) cylinder(d=10, h=3);
            translate([ 15,-10,0]) cylinder(d=10, h=10);
            translate([-15,-10,0]) cylinder(d=10, h=10);
        }
    }
}

module nose_cutout() {
    union() {
        translate([  8,  0,-0.1]) cube([16,6,3.5], center=true);
        translate([ -8,  0,-0.1]) cube([16,6,3.5], center=true);
    }
}

module nose() {
    difference() {
        nose_form();
        scale(0.8) nose_form();
    }
}

module frontface() {
    difference() {
        translate([-60,-40,-1.5]) roundedCube([120,80,3], r=25);
        translate([-30.75,0,0]) gc9a01_display_cutout();
        translate([ 30.75,0,0]) gc9a01_display_cutout();
        translate([ 10,0,0]) neopixel_cutout();
        translate([-10,0,0]) neopixel_cutout();
        translate([0,-25,0]) nose_cutout();
    }
}

module brille() {
    translate([-30.75,0,0]) neopixel_ring16();
    translate([ 30.75,0,0]) neopixel_ring16();
    buegel();
}

module sensor_mount1() {
    difference() {
        translate([-6,0,0]) cube([28,24,3], center=true);
        translate([-2,0,-0.1]) cylinder(d=16.6, h=3.5, center=true);
        
        translate([-(11.05-2.54), -(10-2.54),-0.1]) cylinder(d=2.6, h=3.5, center=true);
        translate([-(11.05-2.54)+12.6,  (10-2.54),-0.1]) cylinder(d=2.6, h=3.5, center=true);
    }
}

module sensor_mount2() {

    difference() {
        union() {
            translate([0,0,0]) cube([20,24,3], center=true);
            //translate([-6.5,0,2.5]) cube([3,20,3], center=true);
            //#translate([10,9.5,1]) rotate([90,-90,0])  linear_extrude([10,0,0]) polygon(points=[[0,0], [2,0], [0,2], [0,0]]);
//            translate([-20,0,-1]) rotate([0,45,0]) cube([4,20,4], center=true);
            translate([0, 10,0]) cylinder(d=8, h=3, center=true);
            translate([0,-10,0]) cylinder(d=8, h=3, center=true);
        }
        translate([0, 10,0]) cylinder(d=3, h=3.5, center=true);
        translate([0,-10,0]) cylinder(d=3, h=3.5, center=true);
        //translate([-6,0,3]) rotate([90,0,0]) cylinder(d=4.5,h=22, center=true);
    }
}

module sensor_mount() {
    sensor_mount1();
    translate([-19,0,-8.5]) rotate([0,90,0]) sensor_mount2();
}

module camera_mount1() {
    difference() {
        translate([0,0,0]) cube([50,33,3], center=true);
        translate([10,0,-0.2]) cube([11,11,3.5], center=true);
        translate([10, 10.5,-0.2]) cylinder(d=3, h=3.5, center=true);
        translate([10,-10.5,-0.2]) cylinder(d=3, h=3.5, center=true);
        translate([-2.5, 10.5,-0.2]) cylinder(d=3, h=3.5, center=true);
        translate([-2.5,-10.5,-0.2]) cylinder(d=3, h=3.5, center=true);

    }
}

module camera_mount2() {

    difference() {
        translate([0,0,0]) cube([33,33,3], center=true);
        translate([0, 10,0]) cylinder(d=3, h=3.5, center=true);
        translate([0,-10,0]) cylinder(d=3, h=3.5, center=true);
    }
}

module camera_mount() {
    camera_mount1();
    translate([-25,0,-15]) rotate([0,90,0]) camera_mount2();
}

brille();
translate([0,-22,0]) nose();
translate([0,0,-10]) frontface();

sensor_mount();
!camera_mount();