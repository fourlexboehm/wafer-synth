//! Unit-test root: every module's inline tests.
//! spi is imported as module "zwspi" (single instance; tuning/render use it too).
comptime {
    _ = @import("zwspi");
    _ = @import("tuning.zig");
    _ = @import("envelope.zig");
    _ = @import("voice.zig");
}
