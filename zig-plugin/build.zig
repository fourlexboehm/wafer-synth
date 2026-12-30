// zwafersynth build: verilate RTL + Zig unit tests + wrapper check.
// Realtime model CLOCK_HZ=2MHz (see README Phase 0); conformance 10MHz.
// RTL is composed_control + spi/registers/tuning/measure/adsr (same .sv as
// tape); the analog twin is Zig (synth_voice/synth_common functional model).
const std = @import("std");

const rtl_srcs = [_][]const u8{
    "../src/composed_control.sv",
    "../src/spi_control.sv",
    "../src/voice_registers.sv",
    "../src/voice_tuning.sv",
    "../src/osc_measure.sv",
    "../src/voice_adsr.sv",
};

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});

    // --- verilate realtime model (2MHz): codegen + compile check via verilator --build
    const verilate_rt = b.addSystemCommand(&.{
        "verilator",    "--cc",             "--build",
        "--top-module", "composed_control", "-Mdir",
    });
    const rt_out = verilate_rt.addOutputDirectoryArg("zw_rt");
    verilate_rt.addArg("-GCLOCK_HZ=2000000");
    verilate_rt.addArg("-O3");
    verilate_rt.addArgs(&.{ "-Wno-DECLFILENAME", "-Wno-UNUSEDPARAM", "-Wno-UNUSEDSIGNAL", "-Wno-SYNCASYNCNET" });
    for (rtl_srcs) |s| verilate_rt.addFileArg(b.path(s));
    const verilate_step = b.step("verilate-rt", "Verilate realtime (2MHz) digital model");
    verilate_step.dependOn(&verilate_rt.step);
    _ = rt_out;

    // --- Zig unit tests (dependency-free: spi + tuning + envelope + voice)
    // Single spi instance: tuning/render import it as module "zwspi".
    const zwspi_mod = b.createModule(.{
        .root_source_file = b.path("src/spi.zig"),
        .target = target,
        .optimize = optimize,
    });
    const test_mod = b.createModule(.{
        .root_source_file = b.path("src/tests.zig"),
        .target = target,
        .optimize = optimize,
    });
    test_mod.addImport("zwspi", zwspi_mod);
    const unit_tests = b.addTest(.{ .root_module = test_mod });
    const run_tests = b.addRunArtifact(unit_tests);
    const test_step = b.step("test", "Run Zig unit tests");
    test_step.dependOn(&run_tests.step);

    // Shared MCU render: build the matching RTL/firmware library automatically.
    const clock_hz = b.option(u32, "clock-hz", "RTL reference clock (2000000 or 10000000)") orelse 10000000;
    const build_lib = b.addSystemCommand(&.{ "sh", "rtl/build_lib.sh" });
    build_lib.setCwd(b.path("."));
    build_lib.setEnvironmentVariable("CLOCK_HZ", b.fmt("{d}", .{clock_hz}));
    const lib_path = "build/lib/libzwrtl.a";
    const render_mod = b.createModule(.{
        .root_source_file = b.path("src/render.zig"),
        .target = target,
        .optimize = optimize,
    });
    render_mod.addIncludePath(b.path("rtl"));
    render_mod.addIncludePath(b.path("../mcu"));
    render_mod.addObjectFile(b.path(lib_path));
    render_mod.link_libc = true;
    render_mod.link_libcpp = true;
    const zw_c = b.addTranslateC(.{
        .root_source_file = b.path("rtl/zw_rtl.h"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
    });
    zw_c.addIncludePath(b.path("rtl"));
    zw_c.addIncludePath(b.path("../mcu"));
    render_mod.addImport("zw_rtl", zw_c.createModule());
    render_mod.addImport("zwspi", zwspi_mod);
    const render_exe = b.addExecutable(.{ .name = "zw-render", .root_module = render_mod });
    render_exe.step.dependOn(&build_lib.step);
    const run_render = b.addRunArtifact(render_exe);
    run_render.setCwd(b.path("."));
    const solo = b.option(bool, "solo", "Render one C4 triangle instead of six voices") orelse false;
    const render_opts = b.addOptions();
    render_opts.addOption(bool, "solo", solo);
    render_opts.addOption(u32, "clock_hz", clock_hz);
    render_mod.addImport("render_config", render_opts.createModule());
    const render_step = b.step("render", "Render shared MCU firmware through RTL and twin (-Dsolo for one voice)");
    render_step.dependOn(&run_render.step);
    const mcu_step = b.step("render-mcu", "Run MCU firmware integration and render WAV");
    mcu_step.dependOn(&run_render.step);
    b.default_step.dependOn(&run_tests.step);
}
