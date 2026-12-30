# See __init__.py (WaferSynth.AnalogSupplyLanes).
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb

set block [ord::get_db_block]
set m5 [[ord::get_db_tech] findLayer Metal5]
set clearance [ord::microns_to_dbu $::env(ANALOG_SUPPLY_CLEARANCE)]

proc ring_span {net} {
    # West/east extent of the net's vertical Metal4 core-ring sides.
    set xs {}
    foreach swire [$net getSWires] {
        foreach box [$swire getWires] {
            if {[$box isVia] || [$box getWireShapeType] != "RING"} { continue }
            if {[[$box getTechLayer] getName] != "Metal4" || [$box getDY] <= [$box getDX]} { continue }
            lappend xs [$box xMin] [$box xMax]
        }
    }
    if {![llength $xs]} { error "net [$net getName] has no vertical Metal4 core ring" }
    return [list [tcl::mathfunc::min {*}$xs] [tcl::mathfunc::max {*}$xs]]
}

# Supply bands: {net y0 y1 x0 x1 inst} for every Metal5 pin shape on a supply net.
set bands {}
foreach inst [$block getInsts] {
    if {[lsearch -exact $::env(ANALOG_SUPPLY_MACROS) [[$inst getMaster] getName]] < 0} { continue }
    foreach iterm [$inst getITerms] {
        if {[[$iterm getMTerm] getSigType] ni {POWER GROUND}} { continue }
        set net [$iterm getNet]
        if {$net == "NULL"} { error "[$inst getName]/[[$iterm getMTerm] getName] is not connected; check PDN_MACRO_CONNECTIONS" }
        # Each supply pin is one Metal5 band, so the placed pin bbox is the band.
        set layers {}
        foreach mpin [[$iterm getMTerm] getMPins] {
            foreach geom [$mpin getGeometry] { lappend layers [[$geom getTechLayer] getName] }
        }
        if {$layers != {Metal5}} { error "[$inst getName]/[[$iterm getMTerm] getName]: expected one Metal5 band, got $layers" }
        set rect [$iterm getBBox]
        lappend bands [list $net [$rect yMin] [$rect yMax] [$rect xMin] [$rect xMax] $inst]
    }
}
if {![llength $bands]} { error "no Metal5 supply bands found on $::env(ANALOG_SUPPLY_MACROS)" }

proc row_mate {inst net y0 y1} {
    # A block the lane may cross: it carries the same net's band at the same height.
    foreach band $::bands {
        lassign $band n b0 b1 - - i
        if {$i == $inst && $n == $net && $b0 == $y0 && $b1 == $y1} { return 1 }
    }
    return 0
}

set lanes {}
foreach band $bands {
    lassign $band net y0 y1 x0 x1 inst
    lassign [ring_span $net] west east
    foreach other [$block getInsts] {
        if {![[$other getMaster] isBlock] || $other == $inst} { continue }
        set box [$other getBBox]
        if {[$box yMax] + $clearance <= $y0 || [$box yMin] - $clearance >= $y1} { continue }
        if {[row_mate $other $net $y0 $y1]} { continue }
        if {[$box xMax] <= $x0} { set west [expr {max($west, [$box xMax] + $clearance)}] }
        if {[$box xMin] >= $x1} { set east [expr {min($east, [$box xMin] - $clearance)}] }
    }
    set key [list [$net getName] $y0 $y1 $west $east]
    if {[lsearch -exact $lanes $key] >= 0} { continue }
    lappend lanes $key
    odb::dbSBox_create [lindex [$net getSWires] 0] $m5 $west $y0 $east $y1 STRIPE
    puts "\[INFO\] [$net getName] lane y [ord::dbu_to_microns $y0]-[ord::dbu_to_microns $y1] x [ord::dbu_to_microns $west]-[ord::dbu_to_microns $east]"
}

# Vias wherever the lanes cross same-net Metal4 (ring sides and grid straps).
set_voltage_domain -name CORE -power [lindex $::env(VDD_NETS) 0] -ground [lindex $::env(GND_NETS) 0]
set existing_vias {}
foreach net "$::env(VDD_NETS) $::env(GND_NETS)" {
    foreach swire [[$block findNet $net] getSWires] {
        foreach box [$swire getWires] {
            if {[$box isVia]} { dict set existing_vias $box 1 }
        }
    }
}
define_pdn_grid -name analog_supply_lanes -existing
add_pdn_connect -grid analog_supply_lanes -layers "Metal4 Metal5"
pdngen

# The existing grid also includes pad-ring metals. A second pdngen pass creates
# Via4 arrays across the pad fillers there; only new vias touching a supply
# lane are needed for this step.
foreach net "$::env(VDD_NETS) $::env(GND_NETS)" {
    foreach swire [[$block findNet $net] getSWires] {
        foreach box [$swire getWires] {
            if {![$box isVia] || [dict exists $existing_vias $box]} { continue }
            set on_lane 0
            foreach lane $lanes {
                lassign $lane lane_net y0 y1 x0 x1
                if {$lane_net != $net} { continue }
                if {[$box xMax] > $x0 && [$box xMin] < $x1 &&
                    [$box yMax] > $y0 && [$box yMin] < $y1} {
                    set on_lane 1
                    break
                }
            }
            if {!$on_lane} { odb::dbSBox_destroy $box }
        }
    }
}

# Padring marks these nets and their ports special, preventing signal routing.
# Route from a top-level port on the exposed tip of the pad's existing Metal2
# finger; the pad ITerm itself has no legal detailed-router access point.
set m2 [[ord::get_db_tech] findLayer Metal2]
set finger_x0 [ord::microns_to_dbu 349]
set finger_x1 [ord::microns_to_dbu 350]
set finger_y0 [ord::microns_to_dbu 15.4]
set finger_y1 [ord::microns_to_dbu 17.8]
for {set i 0} {$i < 4} {incr i} {
    set name "analog_PAD\[$i\]"
    set net [$block findNet $name]
    set pad [$block findInst [format {analog\[%d\].pad} $i]]
    if {$net == "NULL" || $pad == "NULL" ||
        [[$pad getMaster] getName] != "gf180mcu_fd_io__asig_5p0" ||
        [$pad getOrient] != "MXR90"} {
        error "$name: expected a west-facing analog pad on its signal net"
    }
    set pad_pin NULL
    foreach iterm [$net getITerms] {
        if {[$iterm getInst] == $pad && [[$iterm getMTerm] getName] == "ASIG5V"} {
            set pad_pin $iterm
        } else {
            $iterm clearSpecial
        }
    }
    if {$pad_pin == "NULL"} { error "$name: pad ASIG5V terminal is not connected" }
    $pad_pin disconnect
    $net clearSpecial

    set old [$block findBTerm $name]
    if {$old == "NULL" || [$old getNet] != $net ||
        ![$old isSpecial] || [llength [$old getBPins]] != 1} {
        error "$name: expected one top-level pad port"
    }
    set old_box [lindex [[lindex [$old getBPins] 0] getBoxes] 0]
    lassign [$pad getOrigin] x y
    if {$old_box == "NULL" || [[$old_box getTechLayer] getName] != "Metal5" ||
        [$old_box xMin] != $x + [ord::microns_to_dbu 2] ||
        [$old_box yMin] != $y + [ord::microns_to_dbu 7.5] ||
        [$old_box xMax] != $x + [ord::microns_to_dbu 62] ||
        [$old_box yMax] != $y + [ord::microns_to_dbu 67.5]} {
        error "$name: unexpected original Metal5 pad port"
    }
    set hold_name "analog_pad_hold_$i"
    if {[$block findNet $hold_name] != "NULL"} {
        error "$hold_name: temporary net already exists"
    }
    set hold [odb::dbNet_create $block $hold_name]
    $hold setSpecial
    $old connect $hold
    set route_name "analog_route_pad$i"
    if {[$block findBTerm $route_name] != "NULL"} {
        error "$route_name: temporary routing port already exists"
    }
    set term [odb::dbBTerm_create $net $route_name]
    $term setIoType [$old getIoType]
    $term setSigType [$old getSigType]
    set pin [odb::dbBPin_create $term]
    odb::dbBox_create $pin $m2 [expr {$x + $finger_x0}] [expr {$y + $finger_y0}] [expr {$x + $finger_x1}] [expr {$y + $finger_y1}]
    $pin setPlacementStatus FIRM
}

write_views
foreach net "$::env(VDD_NETS) $::env(GND_NETS)" {
    set report_file $::env(STEP_DIR)/$net-grid-errors.rpt
    # check_power_grid writes nothing for a clean grid; keep an empty report.
    close [open $report_file w]
    if {[catch {check_power_grid -net $net -error_file $report_file} err]} {
        puts stderr "\[WARNING\] Grid check for $net failed: $err"
    }
}
