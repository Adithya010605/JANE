# Physical design and closure plan

See the [routed 60 MHz experiment](implementation.md) for the latest two-SRAM floorplan, extracted timing and open sign-off items. The original estimates below are retained for comparison.

## Geometry and flow

The [competition FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq) gives about 1 mm² and 32K cells as estimates. The [CMOS5L tile file inspected](https://github.com/TinyTapeout/tt-support-tools/blob/a329b99ef7e38e8c7953c06e2a02fb94bf67dbdd/tech/ihp-sg13cmos5l/tile_sizes.yaml) gives **1724.16 × 710.64 µm = 1.225257 mm²** for 8×4. Multiplying the 1×1 dimensions by 32 misses space between tiles. Trust the generated DEF and core rows for placement. Neither number is a guaranteed cell budget.

Start from [template main, inspected revision](https://github.com/TinyTapeout/ttihp-verilog-template/tree/3b87b05b738e62103995470f655c4d218d6407fb). Set `tiles: "8x4"`, language SystemVerilog, a unique tt_um_ top, actual clock_hz, complete pin names and the same source list in info.yaml and test/Makefile. Use the template's [GDS workflow](https://github.com/TinyTapeout/ttihp-verilog-template/blob/3b87b05b738e62103995470f655c4d218d6407fb/.github/workflows/gds.yaml), ihp-sg13cmos5l and ttihp27a action. Record resolved action, support tools, PDK, LibreLane and RTL commits with every candidate. The action can pull moving dependencies.

## Measured storage cost

One synchronous 16-bit read/write port. Registered output holds during writes. Storage is unreset. The [experiment](../experiments/word_store.sv) used Yosys 0.66 (86f2ddebc) with dfflibmap and ABC, nominal 1.20 V / 25 °C CMOS5L Liberty. The [script](../experiments/map_store.sh) runs from repository root.

| Words × 16 | Mapped cells | Cell area µm² | Fraction of full outline |
|---|---:|---:|---:|
| 32 | 1,385 | 41,442 | 3.38% |
| 64 | 3,037 | 79,261 | 6.47% |
| 128 | 6,180 | 158,249 | 12.92% |
| 256 | 10,770 | 325,076 | 26.53% |
| SRAM 256 | one hard macro | 28,127 | 2.30% |

The [macro LEF](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/5f23aff571cb29c668955e32656835bf797b6208/ihp-sg13g2/libs.ref/sg13g2_sram/lef/RM_IHPSG13_1P_256x16_c2_bm_bist.lef) specifies 236.8 × 118.78 µm. The [CMOS5L example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example/tree/15ac9bc8560384d1ca7b24e5df0b7b82357d98db) explains the shared SRAM views. Use the CMOS5L paths in the flow. The 11.56× ratio compares mapped cell area with bare macro area. It excludes CTS, wires, halos and SRAM wrapper logic. No CPU area or post-route timing is established. The research PDK revision may differ from the shuttle pin.

```sh
rev=5f23aff571cb29c668955e32656835bf797b6208
lib=sg13cmos5l_stdcell_typ_1p20V_25C.lib
curl -fL "https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$rev/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/$lib" -o "/tmp/$lib"
sha256sum "/tmp/$lib"
experiments/map_store.sh "/tmp/$lib"
```

Expected SHA-256 is `34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad`.

## Experiments in order

1. Harden a host-accessible SRAM write/readback design **in 8×4** before integrating the processor. Exercise each address, each bit, adjacent accesses and the expected read latency with the supplied model. In parallel design the same-latency inferred store for FPGA and fallback. If macro closure fails, pick 64 or 128 words based on actual linked program lengths, then rerun timing and tests.
2. Add PC rotation, branch/WAIT, real pin registers and a UART image. Measure setup from address to SRAM, SRAM to instruction register, condition to PC, and pin select to OE. Repeat after queues and host. Track cell area by hierarchy, macro footprint, row utilization, congestion, clock insertion/skew, buffer count, WNS/TNS, hold, slew/capacitance and DRC. Compare identical constraints.
3. Initial screening budget is about 50% of available row area after blockages, subject to route evidence. For scale, 0.50 × (1,225,257 − 28,127) ≈ 598,565 µm² before edge losses and halos. Try allocating 35% of that to pipeline/contexts, 20% to queues, 20% to I/O and events, 15% to host, 10% contingency. These are planning caps, not estimates. Template placement target density 60% is a separate placer setting. Prefer reducing crossbar width, trace depth and optional features before pushing density.
4. Start at the template's 20 ns for bring-up. Run the release candidate at 16.66 ns for 60 MHz, with 20 ns or 20.83 ns fallback and regenerated firmware. Reconcile config, metadata, board clock and timing tables. Do not run 60 MHz on a 50 MHz timing report.

## Macro and power checklist

- Use RM_IHPSG13_1P_256x16_c2_bm_bist. Copy the example's black box, model, plugin, stripe helper, PDN configuration and macro views as a consistent set. Match flattened instance names. Register inputs, tie A_DLY high, disable BIST, verify bit mask polarity. Use real model for simulation and black box only for synthesis. Do not reset SRAM contents.
- Try FS at the bottom with pins facing the logic. Compare the example's x=3.36 µm against x=3.36+64×11.24=722.72 µm near center, subject to actual floorplan and grid legality. Verify clearance and pin access. The wide outline can make a corner memory expensive in wire delay. Reserve routing space near address and data pins.
- User routing goes through Metal4. TopMetal1 belongs to the shuttle. Use the example's matched vertical stripe geometry and **Project.ExtendPowerStripes** after OpenROAD.GeneratePDN. Connect both VDD! and VDDARRAY! to VPWR and VSS! to VGND. Check overlay in GDS, stripe log, matching LVS and connected VPWR/VGND shapes in IR report. Recheck against current PDK. Never patch only LEF. The example describes this power scheme as experimental.
- Inspect exceptions carefully. Only accept known Magic markers inside the macro. Resolve errors elsewhere. Keep Tiny Tapeout KLayout precheck mandatory even if local duplicate checks are disabled. See [integration instructions](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example#using-this-in-your-own-design).

## Timing and release gates

Start with the template SDC. Review actual constrained endpoints and I/O assumptions. If replacing constraints, supply both PNR_SDC_FILE and SIGNOFF_SDC_FILE with the complete clock, uncertainty, input/output delay, load and transition assumptions. Document narrow exceptions for genuinely asynchronous paths to first synchronizer stages only. Keep stage-to-stage paths timed, review reset recovery/removal and avoid blanket false paths or multicycle exceptions based on thread count. Consecutive threads still use the same pipeline every cycle.

Budget externally as well. For SPI readback, time from launch to the internal sampling opportunity must exceed outbound pad/mux delay + board flight + peer clock-to-output + return flight and input delay + synchronizer latency + setup and uncertainty. Check earliest data changes separately. The FAQ's ~10 ns round trip and ~66 MHz output estimate are provisional, outside core STA. At 60 MHz the 1.25 MHz SPI half-period is 400 ns. Sweep peer and board delays in simulation and verify on hardware. External pull-ups and capacitance control I²C rise time. The demo board's measured +92 ppm was one board. Use an appropriate external reference for tight tolerance.

Release only with extracted setup and hold WNS ≥ 0 and TNS = 0 across required views, no unexplained unconstrained endpoints or electrical violations, routed design clean, LVS matched, powered macro, passing precheck, and gate-level smoke tests. Archive GDS, logs, models manifest, reports and firmware hashes. If hosted runs exceed six hours, follow [local hardening](https://tinytapeout.com/guides/local-hardening/) and the contest's ttihp27a custom GDS path. Recheck the latest action before submission.
