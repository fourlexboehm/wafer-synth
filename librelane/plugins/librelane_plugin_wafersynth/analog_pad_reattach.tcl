source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb

set block [ord::get_db_block]
for {set i 0} {$i < 4} {incr i} {
    set name "analog_PAD\[$i\]"
    set net [$block findNet $name]
    set pad [$block findInst [format {analog\[%d\].pad} $i]]
    if {$net == "NULL" || $pad == "NULL"} { error "$name: missing net or pad" }
    set pin NULL
    foreach iterm [$pad getITerms] {
        if {[[$iterm getMTerm] getName] == "ASIG5V"} { set pin $iterm }
    }
    if {$pin == "NULL" || [$pin getNet] != "NULL"} {
        error "$name: expected a disconnected ASIG5V pad terminal"
    }
    $pin connect $net
    $pin clearSpecial
    # Keep the original bus port and its Metal5 package geometry untouched.
    set original [$block findBTerm $name]
    set routed_port [$block findBTerm "analog_route_pad$i"]
    set hold [$block findNet "analog_pad_hold_$i"]
    if {$original == "NULL" || $hold == "NULL" ||
        [$original getNet] != $hold ||
        ![$original isSpecial] || $routed_port == "NULL" ||
        [$routed_port getNet] != $net} {
        error "$name: missing original package port or temporary routing port"
    }
    $original connect $net
    odb::dbBTerm_destroy $routed_port
    odb::dbNet_destroy $hold
}
write_views
