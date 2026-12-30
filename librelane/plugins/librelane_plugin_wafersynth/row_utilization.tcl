# See __init__.py (WaferSynth.RowUtilization).
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb

set block [ord::get_db_block]
set rows [$block getRows]
set site [[[lindex $rows 0] getSite] getName]

proc overlap {a b} {
    set dx [expr {min([$a xMax], [$b xMax]) - max([$a xMin], [$b xMin])}]
    set dy [expr {min([$a yMax], [$b yMax]) - max([$a yMin], [$b yMin])}]
    expr {$dx > 0 && $dy > 0 ? double($dx) * $dy : 0.0}
}

set blockages {}
foreach b [$block getBlockages] { lappend blockages [$b getBBox] }
set row_area 0.0
foreach row $rows {
    set box [$row getBBox]
    set row_area [expr {$row_area + double([$box dx]) * [$box dy]}]
    foreach b $blockages { set row_area [expr {$row_area - [overlap $box $b]}] }
}

# Row-site cells only: pad-ring corners are also CLASS ENDCAP but use their own site.
set cell_area 0.0
foreach inst [$block getInsts] {
    set master [$inst getMaster]
    set s [$master getSite]
    if {$s == "NULL" || [$s getName] != $site} { continue }
    set cell_area [expr {$cell_area + double([$master getWidth]) * [$master getHeight]}]
}

set um2 [expr {double([$block getDbUnitsPerMicron]) ** 2}]
puts "%OL_METRIC_F wafersynth__row__area [expr {$row_area / $um2}]"
puts "%OL_METRIC_F wafersynth__row__stdcell_area [expr {$cell_area / $um2}]"
puts "%OL_METRIC_F wafersynth__row__utilization [expr {$cell_area / $row_area}]"
puts [format "Row utilization: %.4f mm² of standard cells in %.4f mm² of rows = %.1f%%" \
    [expr {$cell_area / $um2 / 1e6}] [expr {$row_area / $um2 / 1e6}] [expr {100 * $cell_area / $row_area}]]
