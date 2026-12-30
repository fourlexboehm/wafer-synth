"""wafer-synth LibreLane steps.

AnalogSupplyLanes: the analog hard macros keep MIM capacitors on Metal4/Metal5,
so pdngen cannot run a grid across them, and it keeps the core grid clear of
every macro halo. Each macro instead exposes full-width Metal5 supply bands in
its south margin (analog/layout/macro.py). This step extends those bands along
their row to the vertical Metal4 sides of the core ring, stopping short of any
other block, and runs pdngen over the existing shapes so that a via is dropped
wherever a lane crosses a same-net Metal4 ring side or strap. Reserve the lanes
with PDN_OBSTRUCTIONS on Metal5 so the core grid's own straps stay out of them.
It also provides temporary Metal2 routing ports for the analog signal pads.

AnalogPadReattach restores the pad terminals and original bus ports after
detailed routing; AnalogPadWriteViews exports those ports from a fresh database.
AnalogPadRCX extracts parasitics without those ports, which OpenRCX rejects.

RowUtilization: standard-cell density of the placement rows, failing the run
above a ceiling instead of leaving global routing to iterate on overflow.
"""
import os
from glob import glob
from typing import List, Optional

from librelane.config import Variable
from librelane.common import aggregate_metrics
from librelane.state import DesignFormat
from librelane.steps.openroad import RCX, OpenROADStep, WriteViews, get_psm_error_count
from librelane.steps.step import Step, StepError


@Step.factory.register()
class AnalogSupplyLanes(OpenROADStep):
    id = "WaferSynth.AnalogSupplyLanes"
    name = "Analog macro supply lanes"

    config_vars = OpenROADStep.config_vars + [
        Variable(
            "ANALOG_SUPPLY_MACROS",
            List[str],
            "Macro cell names whose Metal5 supply pins are extended to the core ring.",
            default=[],
        ),
        Variable(
            "ANALOG_SUPPLY_CLEARANCE",
            float,
            "Gap left between a lane end and any block it is not allowed to cross.",
            default=3.0,
            units="µm",
        ),
    ]

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "analog_supply_lanes.tcl")

    def run(self, state_in, **kwargs):
        # Re-check the grid with the macros connected; this count replaces the
        # GeneratePDN one, which necessarily sees the macros unconnected.
        views, metrics = super().run(state_in, **kwargs)
        for report in glob(os.path.join(self.step_dir, "*-grid-errors.rpt")):
            net = os.path.basename(report).split("-", maxsplit=1)[0]
            with open(report, encoding="utf8") as f:
                metrics[f"design__power_grid_violation__count__net:{net}"] = get_psm_error_count(f)
        return views, aggregate_metrics(
            metrics, {"design__power_grid_violation__count": (0, lambda x: sum(x))}
        )


@Step.factory.register()
class AnalogPadReattach(OpenROADStep):
    id = "WaferSynth.AnalogPadReattach"
    name = "Reconnect analog pad terminals after routing"

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "analog_pad_reattach.tcl")


@Step.factory.register()
class AnalogPadWriteViews(WriteViews):
    id = "WaferSynth.AnalogPadWriteViews"
    name = "Write analog pad views after reconnection"


@Step.factory.register()
class AnalogPadRCX(RCX):
    """OpenROAD.RCX with the analog package ports left out of extraction.

    Each analog_PAD port is a Metal5 box inside its pad's ASIG5V Metal5 pin,
    and the net is routed, so OpenRCX stops with "tilepin inside iterm"
    (ODB-0420). The port only names the bond pad; the pad terminal carries
    the connection. The ports are detached in memory and only SPEF is written.
    """

    id = "WaferSynth.AnalogPadRCX"
    name = "Parasitics extraction (analog pad ports detached)"

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "analog_pad_rcx.tcl")


@Step.factory.register()
class RowUtilization(OpenROADStep):
    """Standard-cell area over placement-row area.

    design__instance__utilization__stdcell divides by core minus macro area, so
    halos and keep-outs count as free space, and it counts the four pad-ring
    corner cells (CLASS ENDCAP, ~0.5 mm² here) as standard cells. Rows exclude
    macros and their halos; placement blockages are subtracted as well, so this
    is the density the router sees in the middle band.
    """

    id = "WaferSynth.RowUtilization"
    name = "Row utilization"

    inputs = [DesignFormat.ODB]
    outputs = []

    config_vars = OpenROADStep.config_vars + [
        Variable(
            "WAFERSYNTH_MAX_ROW_UTILIZATION",
            Optional[float],
            "Fail when standard-cell area exceeds this fraction of the placement rows; unset to only report.",
            default=None,
        ),
    ]

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "row_utilization.tcl")

    def run(self, state_in, **kwargs):
        views, metrics = super().run(state_in, **kwargs)
        utilization = metrics["wafersynth__row__utilization"]
        limit = self.config["WAFERSYNTH_MAX_ROW_UTILIZATION"]
        if limit is not None and utilization > limit:
            raise StepError(
                f"standard cells fill {utilization:.1%} of the placement rows "
                f"(limit {limit:.0%}); global routing would not converge"
            )
        return views, metrics
