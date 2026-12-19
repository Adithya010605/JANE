# Program loading and packet transfers

[jane_system](../src/jane_system.sv) is the internal synchronous interface. The [board adapter](host.md) serializes commands, enforces pin ownership and holds configuration steady until all contexts and the packet engine stop. Reset invalidates all three stores and clears queues without resetting SRAM cells.

| Bank | Words × bits | Purpose |
| --- | --- | --- |
| 0 | 256 × 16 | Broadcast writes and primary instruction readback |
| 1 | 32 × 16 | Combinational fast-mode instruction fetch for context zero |
| 2 | 1024 × 16 | Packet staging, low byte first |
| 3 | 256 × 16 | V2-A read-only mirror of bank 0, same initialized prefix |

## Host sequence

1. With the machine stopped, assert `mem_req` with bank, word address, write flag and data. A rising edge with `mem_ready` accepts the request. A write at zero starts a new image. Subsequent writes must append in order. Reads require an initialized word. Sample `rdata` with `rvalid` after the accepting edge. Invalid requests stay unready.
2. Pulse `flush` while stopped to discard all queued bytes if needed. Select a context with `host_id`. Push a TX byte when `can_push` or consume the visible RX head when `can_pop`. Each queue holds four bytes. Occupancy before the edge determines acceptance, including simultaneous push and pop at empty or full.
3. Set the context mask and entry points. Pulse `start` only with `start_ready`, leaving memory requests and host strobes low. In fast mode enable context zero, disable context one and optionally enable contexts two and three as [background programs](v2b.md). Hold all execution and burst settings fixed. The loader must check firmware control flow and pin assignments.
4. For ordinary FIFO service set `size` to zero. For a burst select an enabled `owner` and 1–2048 bytes. Transmission requires an empty owner TX queue and enough initialized packet words. Capture requires an empty owner RX queue and invalidates the previous packet. While busy the engine reserves only that queue. Other host queues remain accessible.
5. Check `faults`, `short_transfer`, `count` and `packet_done`. Count measures bytes crossing the FIFO boundary. TX completion can precede the final wire transition. Capture drains remaining queued bytes after a normal halt. An early stop or fault can leave a short transfer. Only complete words and the zero-padded final byte of a successful odd capture are readable. An incomplete low byte is lost on early termination.
6. Wait for both `running` and `packet_busy` to clear before memory access. Abort stops execution and clears transfer status while retaining queued data and committed memory. Flush before retrying from a clean queue state.

## V1 evidence and limits

Run `make memory` and `make ihp`. The latter needs curl and sha256sum on first use. For an isolated precommit check including the macro models run
```sh
IHP_MODELS="$PWD/build/ihp" make -j3 verify-staged
```

The [system test](../test/system_tb.sv) connects two fast-mode firmware engines at a fixed phase and compares received bytes for six lengths through 2048. It exercises digital Manchester coding with an ideal shared clock. Clock recovery, PHY behavior, independent clocks and Ethernet compliance remain untested here. Normal mode exercises four simultaneous byte echoes.

Using the typical library from [physical design](physical.md), Yosys 0.66 mapped the system to 133,408 µm² of standard cells. Both SRAM macros are black boxes excluded from the area. This estimate excludes the board adapter, pad mapping, clock tree and routing. Reproduce after `make ihp` with the Liberty path in `lib` and run from the repository root.

```sh
yosys -p "read_verilog -lib -DSYNTHESIS -DFUNCTIONAL -DSIM build/ihp/*x16*.v;
  read_verilog -sv -DJANE_IHP src/*.sv;
  synth -flatten -top jane_system -noabc;
  read_liberty -lib -ignore_miss_func $lib;
  dfflibmap -liberty $lib; abc -liberty $lib;
  clean; check -assert; stat -liberty $lib"
```
