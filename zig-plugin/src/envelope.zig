//! Zig port of src/voice_adsr.sv: linear-current ADSR envelopes.
//! Rates are Q12 codes per 10us tick (see spi.slope); sustain is 12-bit.
//! One shared datapath visits envelope i on the ith clock after each tick;
//! gate edges change stage on the clock they arrive. composed_control runs
//! VOICES=12: amp envelopes 0-5 and an independent filter envelope per voice
//! (6-11) on the same 6-bit gate ({gate,gate}). Parameters come from the
//! page-2 shared sets: set s at 0x200+8*s holds amp attack/decay/sustain/
//! release at offsets 0-3 and filter at 4-7; bit v of 0x210 puts voice v's
//! amp and filter envelopes on set B.
//!
//! The wrapper's zw_envelope() exports amp levels; filter levels stay inside
//! composed_control, so the Zig renderer runs this identical engine for the
//! filter EG (same algorithm, same 10us tick) from page-2 rates + gate.
const std = @import("std");

pub const full_level: u24 = 0xfff000;
pub const voices: usize = 12;

pub const Stage = enum { idle, attack, decay, sustain, release };

pub const Rates = struct {
    attack: u24 = 0,
    decay: u24 = 0,
    sustain: u12 = 0,
    release: u24 = 0,
};

pub const Engine = struct {
    level: [voices]u24,
    stage: [voices]Stage,
    prev_gate: [voices]bool,

    pub fn init() Engine {
        var e: Engine = undefined;
        for (&e.level) |*l| l.* = 0;
        for (&e.stage) |*s| s.* = .idle;
        for (&e.prev_gate) |*g| g.* = false;
        return e;
    }

    /// Advance all 12 envelopes through one 10us tick.
    /// gates: amp gates 0-5 duplicated to filter slots 6-11 ({gate,gate}).
    /// rates: per-slot rates resolved from the voice's set (see ratesFor).
    pub fn tick(self: *Engine, gate6: u6, rates: [voices]Rates) void {
        var gate: [voices]bool = undefined;
        for (0..6) |v| {
            const g = (gate6 >> @intCast(v)) & 1 != 0;
            gate[v] = g;
            gate[v + 6] = g;
        }
        for (0..voices) |i| {
            const g = gate[i];
            const was_attacking = g and !self.prev_gate[i];
            const was_releasing = !g and self.prev_gate[i];
            if (was_attacking) self.stage[i] = .attack
            else if (was_releasing) self.stage[i] = .release;
            const edge = was_attacking or was_releasing;
            self.prev_gate[i] = g;
            if (edge) continue;
            const r = rates[i];
            const s: u24 = @as(u24, r.sustain) << 12;
            const l = self.level[i];
            switch (self.stage[i]) {
                .attack => {
                    if (r.attack == 0 or r.attack >= full_level -| l) {
                        self.level[i] = full_level;
                        self.stage[i] = .decay;
                    } else self.level[i] = l + r.attack;
                },
                .decay => {
                    if (l <= s or r.decay == 0 or r.decay >= l - s) {
                        self.level[i] = s;
                        self.stage[i] = .sustain;
                    } else self.level[i] = l - r.decay;
                },
                .sustain => self.level[i] = s,
                .release => {
                    if (r.release == 0 or r.release >= l) {
                        self.level[i] = 0;
                        self.stage[i] = .idle;
                    } else self.level[i] = l - r.release;
                },
                .idle => {
                    self.level[i] = 0;
                    self.stage[i] = .idle;
                },
            }
        }
    }

    /// 12-bit output levels, like levels[i*12+:12] = level[i][23:12].
    pub fn levels12(self: *const Engine) [voices]u12 {
        var out: [voices]u12 = undefined;
        for (0..voices) |i| out[i] = @truncate(self.level[i] >> 12);
        return out;
    }
};

/// Two shared sets: amp[2][4] + filter[2][4] words + set_b mask.
/// Mirrors envelope_set[0:15] + set_b in voice_registers.sv.
pub const Sets = struct {
    amp: [2]Rates = .{ .{}, .{} },
    filter: [2]Rates = .{ .{}, .{} },
    set_b: u6 = 0,

    /// Resolve per-slot rates for the engine tick from set assignment:
    /// amp slot v and filter slot v+6 read voice v's set.
    pub fn ratesFor(self: *const Sets) [voices]Rates {
        var out: [voices]Rates = undefined;
        for (0..6) |v| {
            const s: usize = (self.set_b >> @intCast(v)) & 1;
            out[v] = self.amp[s];
            out[v + 6] = self.filter[s];
        }
        return out;
    }
};

test "reset attack reaches full then decays to sustain" {
    var e = Engine.init();
    var sets = Sets{};
    sets.amp[0] = .{ .attack = 33547, .decay = 16774, .sustain = 3071, .release = 16774 };
    sets.filter[0] = .{};
    // gate on: attack from 0 at 33547/tick needs ~500 ticks to full.
    for (0..600) |_| e.tick(0x3f, sets.ratesFor());
    const lv = e.levels12();
    try std.testing.expect(lv[0] > 3000); // near full / decaying toward 3071
    // gate off: release to 0.
    for (0..2000) |_| e.tick(0x00, sets.ratesFor());
    const lv2 = e.levels12();
    try std.testing.expectEqual(@as(u12, 0), lv2[0]);
    try std.testing.expectEqual(@as(u12, 0), lv2[6]);
}

test "set B assignment isolates voices" {
    var sets = Sets{};
    sets.amp[0] = .{ .attack = 0, .decay = 0, .sustain = 1000, .release = 0 };
    sets.amp[1] = .{ .attack = 0, .decay = 0, .sustain = 2000, .release = 0 };
    sets.filter[1] = .{ .attack = 0, .decay = 0, .sustain = 2500, .release = 0 };
    sets.set_b = 0b000001; // voice 0 on B
    const r = sets.ratesFor();
    try std.testing.expectEqual(@as(u12, 2000), r[0].sustain);
    try std.testing.expectEqual(@as(u12, 1000), r[1].sustain);
    try std.testing.expectEqual(@as(u12, 2500), r[6].sustain); // filter slot follows voice set
}
