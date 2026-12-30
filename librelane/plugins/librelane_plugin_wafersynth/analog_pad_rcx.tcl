# LibreLane's openroad/rcx.tcl, with the analog package ports detached first
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_lefs "RCX_LEF"
read_def $::env(CURRENT_DEF)
set_global_vars

set block [ord::get_db_block]
for {set i 0} {$i < 4} {incr i} {
    set name "analog_PAD\[$i\]"
    set port [$block findBTerm $name]
    if {$port == "NULL" || [$port getNet] != [$block findNet $name]} {
        error "$name: expected the package port on its pad net"
    }
    $port disconnect
}

set_propagated_clock [all_clocks]

set rcx_flags ""
if { !$::env(RCX_MERGE_VIA_WIRE_RES) } {
    set rcx_flags "-no_merge_via_res"
}

puts "Using RCX ruleset '$::env(RCX_RULESET)'…"
define_process_corner -ext_model_index 0 CURRENT_CORNER
log_cmd extract_parasitics $rcx_flags\
    -ext_model_file $::env(RCX_RULESET)\
    -lef_res
write_views
