# MH2P / Tegra T124 source preview

This is an experimental, AI-assisted QEMU fork, not an upstream QEMU
contribution or a complete head-unit emulator. See the
[code provenance policy](../../docs/devel/code-provenance.rst).
See the [main guide](../../README.md) for the scope of this MH2P preview.
Inherited shared helpers do not imply support for other head-unit platforms.

The obsolete MHI2 machine, peripherals, launchers, profiles and boot evidence
have been removed. Reused filesystem/image helpers now live in this directory;
the diagnostic graphics transport, renderer and regression sources live in
[glforward/](glforward/README.md). Tegra30 GPIO, I2C, NOR and timer models remain
because the MH2P board uses them. MHI2-only CWM adapters, codec forwarding,
shader profiles and artwork overrides are not retained. Active graphics
controls use the `MH2P_*` prefix; private launchers using the old prefix must
be updated.

## Current status and release boundaries

The tested local profile is Porsche **MH2p_ER_POG35_P2865**, MMX variant
**22**, with Quickboot board **699-61857-5017-202**. Other firmware trains,
variants and boards have not been validated.

| Area | Observed locally | Not established |
| --- | --- | --- |
| MMX startup | Original QNX startup/kernel, serial console, early drivers, NOR stage-two loading and mNAND app mounting | Complete unmodified normal boot |
| RCC startup | Original DRA72x manager, IPU startup and PCIe networking in diagnostic controls | Complete companion/vehicle hardware |
| Original HMI | Display initialization on three fresh controls; six reversible native Home/Media input cycles | Sustained health or complete backend applications |
| Networking | Original RCC network PID survives native input; two late interface/ping snapshots pass in a bounded control | Endurance, reconnect/recovery or all DSI services |
| Graphics | Diagnostic GLES bridge, native display-controller scanout and native RSTP input | Native GPU command rendering |
| Ignition | Experimental frame-level CAN wake lets original code set KL15; original IPC watchdog renewals observed | Complete vehicle profile, validated CAN CRC/counters or complete SubCPU peer |
| Audio | Original DIRANA AXI fault handled; native I2C/SPI controller completion corrected | Full audio, DSP execution/IPC and surviving audio services |
| Persistence | Catalog-backed RSTP persistence; separate native RCC/M4 coding cold-read controls distinguish uncommitted writes from a diagnostic NvM commit with valid EEPROM CRC | Complete native shutdown/reset lifecycle, broad consumer coverage |
| ModKit core/display | Updated experimental core and installed boot guard pass the firmware-fstab `noexec` install/cold-restart fixture; stock `showimage` renders the packaged splash with independently checked native pixels | Original UpdateManager/FileCopy orchestration, full SWUP acceptance, vehicle/RF behavior |

These are diagnostic observations, not a supported end-user HMI launcher.
The complete paired MMX/RCC harness still depends on private local tooling
and prepared assets. It is not included in this preview. In particular,
[start_hmi_runtime.sh](start_hmi_runtime.sh) runs **inside an already
prepared diagnostic guest**; it does not launch QEMU or the complete HMI.

The diagnostic shell can run at priority 30 without changing original
application or watchdog priorities. High-volume console captures perturb
scheduling and must be separated from endurance checks.

A low-intrusion paired audio control reached 180.249 seconds on the RCC
virtual hardware counter. No application-thread watchdog errors were
captured in that control, but two original DSP watchdog resets and native
ProcessManager shutdown occurred. DIRANA, amplifier, microphone and SYS_LINK
processes were absent at the final sample. This is not a healthy audio or HMI
endurance result; zero capture/helper exit statuses do not establish guest
health.

Response times vary. First visible transitions in the fresh controls took
roughly 7-14 host seconds; subsequent transitions ranged from about 0.16
to 2 seconds. These samples do not establish consistent performance.
Navigation, Telephone and Car Menu startup spinners remain. Home/Media
transitions are not proof that those applications or audio work.

No MH2P release archive has been produced. Linux local results do not prove
macOS portability. The portable-build workflow includes firmware-free board
and evidence tests, but its MH2P additions have not been validated on GitHub.
See the [publication checklist](../PUBLICATION.md) before publishing.

## Build

Use an out-of-tree build directory to avoid overwriting an existing build:

```sh
# Run from the checkout root.
SOURCE="$PWD"
BUILD=/path/to/new-mh2p-build
mkdir -p "$BUILD"
cd "$BUILD"
"$SOURCE/configure" --target-list=arm-softmmu --disable-docs \
  --disable-gtk --disable-sdl --disable-werror --disable-tools \
  --disable-guest-agent
ninja -j4 qemu-system-arm tests/qtest/mh2p-test tests/qtest/mh2p-rcc-test
cd "$SOURCE"
```

Install a C compiler, Git, Python 3.11 or newer, Ninja, pkg-config and the GLib, pixman
and zlib development packages first. Configure may fetch pinned QEMU build
dependencies. Early boot and board tests do not require a QNX SDK, ARM
cross compiler, graphics shim or proprietary firmware.

## Prepare your own firmware

Keep all firmware updates, extractions, device captures and generated media
**outside the checkout**. Supply your own legally obtained update. Do not
commit or distribute firmware, device identities, keys, prepared disks,
QNX libraries or firmware-derived overlays.

The tested archive contains `MH2p_ER_POG35_P2865_OTA/Data/`. After extracting
it with a compatible archive decoder:

```sh
DATA=/path/to/MH2p_ER_POG35_P2865_OTA/Data
MEDIA=/path/to/private-mh2p-media
LOADIMG="$DATA/MMX2P.mifs-stage1_CLU28_MMX2P_PAG_ER_G35_070PROD/22/nvflash/alpinesecureboot/common/loadimg.img"
DTB="$DATA/MMX2P.quickboot_CLU28_MMX2P_PAG_ER_G35_070PROD/22/nvflash/alpinesecureboot/699-61857-5017-202_3398/tegra_dtb_8_signed.dtb"

python3 tools/mh2p/prepare.py --loadimg "$LOADIMG" --dtb "$DTB" \
  --output "$MEDIA/stock"
python3 tools/mh2p/prepare.py --loadimg "$LOADIMG" --dtb "$DTB" \
  --output "$MEDIA/shell" --diagnostic-shell
```

Output directories must be new. Preparation validates pinned inputs, image
bounds and ImageFS checksums, and writes hashes and patch metadata to a
manifest. Input files are not modified.

The diagnostic mode replaces only the startup script with a shell launcher
and deliberately skips normal services. Native executables are not patched.
Do not use the stage-one `tegra_dtb_14_signed.dtb`, which is not an FDT.
The Quickboot DTB above contains the tested board tree. Hash pinning is not
signature verification; this machine does not reproduce secure boot.

| Input | SHA-256 |
| --- | --- |
| `loadimg.img` | `b22c54ad94c664786ea8f0502fb8795787a45b59f1fc25c488cc081f58fdf9e6` |
| Quickboot DTB | `dea94a02537dff8db75a1b5cfbf3ce4c8d4fe2579c95bd0812722c28b5e8f5c5` |

### Optional NOR and mNAND

The stage-one loader can read stage two through the emulated NOR controller:

```sh
python3 tools/mh2p/prepare_nor.py \
  --stage2 "$DATA/MMX2P.mifs-stage2_CLU28_MMX2P_PAG_ER_G35_070PROD/20/main_stage2.img" \
  --output "$MEDIA/nor"
```

Without an explicitly supplied authorized base capture, this produces an
**incomplete** flash image: unspecified areas remain erased. Do not invent
factory provisioning or use generated media on physical hardware.

[prepare_mnand.py](prepare_mnand.py) builds a separate app disk from
user-supplied assets. [prepare_rcc_nor.py](prepare_rcc_nor.py) prepares
RCC diagnostic media. Use each tool's `--help` for its required inputs and
guarded options; none supplies a complete head-unit image or launcher.

## Interactive diagnostic shell

```sh
"$BUILD/qemu-system-arm" -M mh2p \
  -kernel "$MEDIA/shell/startup.bin" -dtb "$MEDIA/shell/board.dtb" \
  -display none -monitor none -nic none -serial null -serial stdio
```

UART B is the second serial port, so the first `-serial null` is required.
At `mh2p#`, enter `echo MH2P_SHELL_OK:$((6 * 7))` and require the actual
`MH2P_SHELL_OK:42` response, not an echo of the command. The shell lacks
full job control; Ctrl-C with this stdio backend terminates QEMU.

Use the stock media to trace original startup instead. Unsupported devices
can fault; reaching early userspace is not full normal boot.

### Experimental RCC multithreading

The default RCC startup is unchanged. For an RCC run with the native DSP
backend configured, remove `-icount`, use `-accel tcg,thread=multi`, and set
these variables for the RCC QEMU process only:

```sh
export MH2P_IPU_ALLOW_MTTCG=1
export MH2P_DSP_UNLOCKED_STEP=1
export MH2P_DSP_PACE_CLOCK=2
```

Add `-global mh2p-rcc-dsp.diagnostic-cycles-per-tick=5000` to the RCC
command line. The pacing value is the minimum percentage of host time for
the RCC virtual clock; the clock adapts while the DSP runs and does not
disable guest watchdogs. `MH2P_DSP_PACE_LOG=1` reports pacing adjustments,
and `MH2P_DSP_STATS=1` reports DSP batch timings. This is a diagnostic
workaround for DSP scheduling pressure, not real-time audio. With the
deferred DSP reset fix, the private paired harness and guest-clock-paced
ignition fixture, a bounded run reached 300.541 RCC guest seconds without
the checked fatal watchdog signatures. It took about 103 host minutes and
shut down after the check; it does not establish indefinite stability.
CAN PDU timeouts remained and are separate from those watchdog failures.
The additional experimental `MH2P_DSP_PACE_SLOW_STEP=1` option excludes the
current DSP batch duration when identifying an idle gap. A firmware-free
slow-backend test verifies that 100 ms batches can reduce the virtual clock
rate; the default gap check leaves the rate unchanged. The current rate is
readable as the DSP QOM property `diagnostic-clock-rate-ppm`. A paired check
before the option was gated reached
live control but failed at M4 tick 10400 with an application-watchdog error:
task 22 had count 101 against threshold 100. The observer stopped the run,
which reached only approximately 16 RCC guest seconds, and all owned
processes exited. This single failure does not establish whether the pacing
correction caused it. It does show the earlier 300-second pass is not a
reliable guarantee of watchdog stability.
A later paired control using the default pacing completed at 300.243 RCC
guest seconds in 6,429.52 host seconds. The owner and all helpers exited
successfully, required sampled audio threads were present, and the checked
watchdog signatures were absent. All 619 DSP samples reported no failure,
reset-after-execution or firmware exit; sampled McASP2 TX status was zero.
The ignition-only fixture sent 2,926 frames, and 71 distinct CAN PDU
timeouts remained. This comparison does not isolate the cause of the earlier
failure or establish continuous watchdog health, audio playback or full HMI
readiness.

A later run with the experimental slow-step option completed at 300.278 RCC
guest seconds in 5,463.70 host seconds, with all helpers exiting successfully
and no checked fatal watchdog signature. All 536 DSP samples reported no
failure, reset-after-execution or firmware exit. The same 71 distinct CAN
PDU timeout indexes remained. This bounded pass does not resolve the
intermittent application-watchdog failure.

A subsequent traced run with the same option reached 300.172 RCC guest
seconds in 6,017.31 host seconds, with all helpers exiting successfully and
no checked fatal watchdog signature. The observer started at approximately
9.650 guest seconds, so its interval was approximately 290.523 guest seconds;
the target was measured from the boot counter, not from observer startup.
All 589 DSP samples reported no failure, reset-after-execution or firmware
exit, and 71 distinct CAN PDU timeout indexes remained. Channel 6 opened at
M4 tick 46, task 22 registered at tick 67, and its first four traced sends
returned successfully. This run did not reproduce either failure path.

The failed run's buffered M4 UART log records that channel 6 was not open,
followed by `wvdUartLoggingTask: error...2`. Read-only tracing identified task
22 as `T_DEBUG_TRACE_M4`; firmware analysis shows that this error can cause
its UART logging loop to exit after one watchdog notification. The failure
table reported one notification, consistent with that path. Why channel 6
was not open in that run remains unverified. The send routine checks the
channel state before sleeping for 50 ticks and then returns error 2 without
rechecking, so a later successful open would not prevent that send error.
Older task-22 failures reported zero notifications, so they cannot be assumed
to have the same cause. A saved RAM snapshot from one older failure shows
channel 6 open and task 22 on a wait queue, with saved stack frames consistent
with a pending channel-6 transmit. This suggests a separate possible blocked
I/O path, but the snapshot alone does not establish why completion was absent
or whether the current device model still has the same problem.
Further analysis of that snapshot places the task in the firmware stream
write's completion wait, with an infinite timeout. Its channel-6 driver
object has no active request pointer at snapshot time. This does not show
whether a completion was lost, an object changed after the wait began, or
some other interaction occurred; the old snapshot lacks the necessary
event history. No UART behavior was changed on this evidence alone.
In a subsequent two-CPU diagnostic startup, read-only hooks observed the
first four channel-6 requests enter the stream wait, receive their completion
callback on the other M4 core, and return successfully. That trace checks the
current path but does not reproduce or explain the older failure.

An uncommitted, private scheduling experiment pauses the M4 vCPU immediately
before task 22's watchdog registration until the real channel-6 state is open,
with a bounded host-time limit and explicit failure reporting. In one startup
test with an additional deliberately injected five-second channel-open delay,
the vCPU waited about five seconds, the real open completed, and the first four
logging sends returned successfully. This intervention stalls an entire vCPU,
changes scheduling, and is not hardware behavior; it is not enabled by
default or established as a reliable workaround. It neither writes guest
state nor disables a watchdog. That test was deliberately stopped after
86.035 RCC guest seconds, before the endurance target. At shutdown 4,280
of 4,281 sends had returned; the remaining pending send was observed only
at shutdown and is not evidence that it would have remained blocked.
Another unforced startup exposed a configuration bug: the wait was enabled
only when the independent artificial delay was also set. A proposed move to
the observed watchdog-registration entry also failed for that reason. The
option parsing is corrected and tested independently, but the revised gate
still requires real-run and endurance validation.
In an unforced startup the revised gate observed channel 6 already open
and completed, but that run later failed on an MMX console response timeout
before readiness, so it was not an endurance pass.
The corrected gate was subsequently validated in an isolated paired run
through 300.253 RCC guest seconds (300.000 guest seconds at the observation
target). All 19,876 task-22 sends returned, all 1,080 DSP samples were clean,
the observer completed the required audio-thread and slog captures, all
helpers and the owner exited zero, and no checked fatal RCC, MMX, or M4
watchdog signature was found. This is a bounded clean watchdog run, not proof
of indefinite reliability or audible playback. The same run still logged
71 distinct CAN PDU timeout indexes. Available CAN fixtures contain only the
documented ignition frame on one bus and ACK-only traffic on the other; no
raw vehicle capture or DBC/ARXML source was found in the scoped `mh2p-data`
search.
An independent two-CPU run without a task-22 channel-wait hook also completed
300.144 RCC guest seconds from boot. Its observer captured all required audio
threads and slog, all 19,789 task-22 sends returned, all 1,070 DSP samples
were clean, and all helpers exited successfully with no checked fatal
watchdog signatures. This demonstrates that the normal host schedule can
complete the bounded run without the gate; it does not invalidate the
separately reproduced closed-channel startup race under constrained scheduling.
An independent repeat without that scheduling intervention later failed its
HMI display-management readiness wait; 824 traced task-22 sends had returned
and no signatures matched the selected watchdog checks. This was not an
endurance pass. Its tracer source was edited while the old plugin binary was
already running, so later source fingerprints do not identify that binary's
exact source revision.

In one traced normal startup, channel 6 opened at M4 tick 40 and task 22
registered after it was open. Constraining the paired processes to two host
CPUs delayed the channel open to tick 60, but it still succeeded; the run
later failed HMI display initialization. In a separate two-CPU experiment,
starting the RCC virtual clock at 10% opened the channel at tick 23, but the
DSP subsequently failed on an external-memory read at address zero. With
unrestricted CPU affinity and the same 10% initial clock and experimental
slow-step option, a run completed 300.185 RCC guest seconds in 6,249.84 host
seconds without a checked fatal watchdog signature; all 609 DSP samples
reported no failure, reset-after-execution or firmware exit. These experiments
do not establish the cause of the intermittent channel-open failure or a
reliable pacing workaround.

Another two-host-CPU diagnostic reproduced the task-22 failure. Task 22
registered at M4 tick 63 with channel 6 still closed; channel 0 and channel 4
opened at ticks 72 and 92, and channel 6 opened at tick 96. The first
task-22 send returned error 2 at tick 115 despite the later successful open,
and the task exited at tick 117. The original application watchdog then
failed at tick 10400. The observer detected the failure and stopped the run.
This confirms the startup ordering path for this run, not the reason task 1
was delayed or the cause of the older zero-notification failures.
Two further two-CPU runs with additional instruction tracing reproduced the
same task-22 exit and watchdog failure. In one, channel 0's two driver opens
and buffer allocation had completed by tick 27, but its overall open call
returned at tick 49. The gap includes the firmware's receive-buffer setup;
the trace does not yet distinguish its execution cost from scheduling delay.
The instruction tracing itself can affect scheduling.
With the same two-CPU affinity and an initial RCC virtual-clock rate of 25%,
channel 6 opened at tick 38, before task 22 registered at tick 84; all 423
traced task-22 sends returned and no task-22 exit was captured. The owner
subsequently failed during HMI display initialization, with MMX watchdog
errors in its console; this was not an endurance pass or a safe overall
workaround. One run cannot establish that the slower initial clock reliably
avoids the race or the DSP failure observed in the earlier 10% experiment.
An unrestricted-affinity run with a 25% initial RCC clock and default
slow-step behavior reached 300.082 RCC guest seconds in 5,571.73 host
seconds; the observer interval after control readiness was 292.475 guest
seconds. All helpers exited successfully, 21,132 traced task-22 sends
returned, and all 546 DSP samples reported no failure, reset-after-execution
or firmware exit. The 71 distinct CAN PDU timeout indexes remained. This
bounded result does not establish reliability or full HMI or audio readiness.
The private paired observer also checks the MMX boot log for the observed
service-manager reset request and bundle-start watchdog error formats, in
addition to the RCC watchdog checks. These specific signatures do not cover
every possible MMX watchdog failure.
In a repeat two-CPU run, the observer detected the MMX service-manager reset
request and stopped the run; channel 6 had opened before task 22 registered,
and 364 traced sends returned. A separate two-CPU experiment started both
MMX and RCC virtual clocks at 25%. Channel 6 again opened before task 22
registered, 921 traced sends returned and no checked MMX watchdog record
appeared, but HMI display initialization timed out and bundle startup errors
were recorded. Both experiments failed overall and do not establish a safe
clock configuration. The MMX clock option exists only in the private
diagnostic launcher and remains disabled by default.
With four host CPUs and both initial clocks at 25%, a further run reached
300.151 RCC guest seconds from boot in 5,326.20 host seconds. The observation
interval after readiness was 289.228 guest seconds. Channel 6 opened at M4
tick 11 before task 22 registered at tick 62, and all 20,423 traced sends
returned. All helpers exited successfully, and all 513 DSP samples had no
failure, reset-after-execution or firmware-exit flag. No checked fatal
watchdog signatures were observed, but 71 CAN PDU timeout indexes remained.
This is one bounded run, not proof that the startup race or watchdog failures
are resolved, nor proof of audio playback or complete HMI readiness.
A further instrumented two-CPU startup showed channel 0 and channel 4 each
iterating over 386 receive buffers before their open calls returned. For
channel 0, sampled iterations progressed from index 0 at tick 37 through
index 256 at tick 74, and the open returned at tick 81. Channel 6 opened
at tick 105, before task 22 registered at tick 156; all 380 traced sends
returned before the observer stopped the run for an MMX service-manager
watchdog reset request. This shows work occurring during the previously
observed gap, but neither proves why the work is slow nor separates firmware
execution from host scheduling and tracing overhead.
In an unrestricted-affinity startup-only comparison using the same tracing,
channel 0 advanced from index 0 at tick 19 to index 256 at tick 25, and its
open returned at tick 29. Channel 6 opened at tick 46 and task 22 registered
at tick 65. All 449 traced sends returned before an intentional shutdown
after control readiness; the endurance observer therefore did not complete.
This comparison is consistent with host resource pressure contributing to
the delay, but the two observations do not establish its cause or reliability.
In a two-CPU comparison with a 25% initial RCC clock, channel 0 advanced
from index 0 at tick 12 to index 256 at tick 18 and returned at tick 30;
channel 6 opened at tick 56 and task 22 registered at tick 133. The observer
again stopped the run for an MMX service-manager watchdog reset request,
after 382 traced sends had returned. Slowing the RCC clock did not resolve
the independent MMX failure.
An opt-in private launcher experiment split the original OOC starter at its
OOC boundary: RSTP and runmode still started early, while the original OOC
phase ran after runtime preparation, shortly before the service manager.
Under two-CPU pressure the service manager started about 11 host seconds
after the deferred OOC phase, and no checked MMX reset request appeared
before the run stopped. However, with an initial 25% RCC clock, task 22
registered at tick 54 while channel 6 was still closed; the channel opened
at tick 56, the send returned error 2 at tick 105, and task 22 exited at
tick 111. The original M4 watchdog failed at tick 10400. This experiment
does not establish an MMX fix or an RCC clock workaround; it confirms that
25% initial RCC pacing can still lose the startup race.
Another two-CPU experiment combined deferred OOC startup with initial RCC
and MMX clocks of 10% and 25%, respectively. It reached control readiness
and 295.939 RCC guest seconds from boot without a checked fatal watchdog
signature. The observer stopped at its 12,000-host-second limit before its
300-second target and did not perform its final thread captures, so this is
not an endurance pass. All 1,058 DSP samples reported no failure,
reset-after-execution or firmware exit. At shutdown the tracer reported
19,902 sends started and 19,901 finished, with one pending; shutdown alone
cannot establish whether that send would have completed. The 71 CAN PDU
timeout indexes remained.
With a longer host-time allowance, a repeat of that two-CPU configuration
reached 300.161 RCC guest seconds from boot in 12,831.90 host seconds; the
observation interval after control readiness was 287.680 guest seconds.
The watchdog observer completed its final captures, found its required audio
threads, and detected no checked fatal watchdog signatures. All 1,107 DSP
samples had no failure, reset-after-execution or firmware-exit flag; all
20,230 traced task-22 sends returned. The 71 CAN PDU timeout indexes
remained. The overall harness nevertheless exited unsuccessfully when the
guest-clock CAN helper encountered a QMP disconnect during shutdown. This
is a bounded observer result, not a clean overall harness pass or proof of
reliability, HMI completeness or audio playback.
After correcting the private CAN helper's handling of an EOF during an
explicitly completed shutdown, another two-CPU run with the same clock and
OOC settings completed at 300.144 RCC guest seconds from boot in 12,187.81
host seconds. The observation interval after control readiness was 287.688
guest seconds. All helpers exited successfully; the required sampled audio
threads survived, all 19,789 traced task-22 sends returned, and all 1,070
DSP samples had no failure, reset-after-execution or firmware-exit flag.
The checked watchdog signatures were absent, but 71 CAN PDU timeout indexes
remained. This is a bounded diagnostic result rather than proof of a
reliable fix, audible playback or full HMI readiness.

For DSP recovery diagnostics, enable `-trace enable=mh2p_rcc_dsp_reset_write`
on the RCC. This shows which guest CPU wrote the DSP reset-control register,
its program counter, and the previous and requested reset bits. At 2,000
cycles per tick, original Audio firmware requested a DSP reboot from its
INIC reset handler with both adaptive pacing and a fixed 10% virtual clock.
Tracing MOST showed that network-service recovery sends Audio `(0,1)`, and
the next MediaLB sync check sends `(1,2)` before polling for frame lock.
In a dedicated 5,000-cycle trace, the original NetServices `MisService`
raised `0x8400` from its event `0x10` branch, and the general-error handler
called `wvdNetServiceReset`. The guest armed the 1,000 ms startup retry
timer and its callback queued event `0x10`. In a repeat run, the trace
recorded four calls to start PMS synchronization, but no calls to the
PMS synchronization receive handler or to the startup timer cancellation
site before the DSP reset. A subsequent paired trace captured four PMS
synchronization starts, four completed seven-byte control-buffer copies,
and four updates to `0x007f907f` in word 1 of the control transmit
routine's table entry `0x42`. The [public DIM2 driver][dim2] defines that
entry as the AHB descriptor for channel 2, with a 128-byte buffer capacity
and both packet-start and ready set; the seven bytes copied are not the
buffer capacity. Its AHB channel is configured to read from system memory;
the corresponding channel descriptor configures a 256-byte local data buffer
at offset `0x80`. These are programmed sizes, not evidence that data moved
into that buffer. It recorded no PMS synchronization receive. The current
model stores those table writes but does
not perform link or DMA transfers, so the trace establishes guest
submission, not delivery to an INIC. A later recovery also called
`wvdNetServiceReset` directly through the callback on the `0xC302` retry
path. Neither call was the separate `MnsFireWatchdogTrigger` error site.
The [DRA72x TRM][dra72x-trm] (sections 24.12.4.2.2 and 24.12.6, MLB_DCTL)
describes transmit DMA starting when the local buffer has sufficient space
and the system buffer is ready; it describes frame lock separately as a
condition for the MediaLB core to read and serialize that data. The observed
`DCTL=0x5` selects single-packet mode, DMA mode 1 and software interrupt
clearing. The TRM says single-packet mode sets done when a packet is done or
the system buffer is full. This supports investigating independent DMA
progress, but does not establish the exact behavior of this board without
frame lock, or any peer delivery or reply. Guest-write-only table traces
cannot observe a hardware-set done bit.
The separate local `experimental-mlb-tx-dma=on` experiment models only one
complete, little-endian, single-packet control TX transfer per empty local
buffer. It reads a PML-framed packet from RCC RAM, copies it into an internal
buffer and reports an experimental DMA completion and interrupt; it does not
send a MediaLB frame, drain the buffer, lock the link or produce a reply.
Unsupported layouts remain pending and are logged. The read-only QOM
`experimental-mlb-dbr` property exposes a hex dump of the experimental
buffer for diagnostics and can contain guest data. The implementation is
an approximation for local investigation, not a validated controller model.
Its DMA interrupt follows the pending status and mask even when the
MediaLB interface is disabled; disabling the interface does not itself
clear a pending status bit.
The separate `experimental-mlb-compat-peer=on` option enables the same TX
approximation and adds narrowly inferred synchronization, FIFO completion,
EHCI state and watchdog-mode responses through control RX DMA, and records
the requested emergency condition without implementing its network effects.
It also sends an inferred version notification, a provisional sequence of
protected-state status notifications, and acknowledges the observed mid-level
retry configuration. The status payloads are compatibility assumptions,
not observed hardware responses.
It also allocates up to 32 virtual handles for the observed seven-byte socket
request format; those handles do not by themselves route or carry audio.
The modeled state is not evidence of a real INIC or network state. This is a
compatibility prototype, not an OS81110 or a MediaLB link implementation: it
does not assert frame lock. Its inferred five-second watchdog starts after
the watchdog-mode reply and is refreshed by the observed trigger command.
The guest periodically sets bit 7 of the control-message header; the peer
accepts either form for supported INIC commands.
After expiry, non-synchronization TX packets complete with an error without
occupying the TX buffer, and previously occupied compatibility TX buffers
are cleared; a subsequent synchronization can proceed. This timeout and
recovery behavior are not validated against hardware.
Unsupported packets are logged, and the option does not establish working
audio or endurance.
In an instrumented paired run, the original firmware passed the inferred
response through `PmsRx` and its status queue to `PmsSyncIn`, then sent
another control packet that this peer does not yet support. This confirms
the guest receive path for the candidate, not full synchronization or
healthy operation. The same run observed four such replies and ultimately
another DSP reset; it did not meet the audio endurance goal. Subsequent
runs showed the firmware consume the inferred FIFO completion and send a
status acknowledgement. Correcting the INIC receive FIFO then reached the
firmware's EHCI handler and its protected and attached transitions; the next
watchdog-mode request remained unsupported and initialization still failed.
Another run consumed an inferred watchdog-mode response but then blocked on
an emergency-condition command and reset the DSP. Handling that command let
the next run reach an unsupported watchdog-trigger packet. Watchdog-trigger
handling and the timer were added subsequently but have not yet established
firmware endurance. The firmware accepted two inferred socket-creation
results and a version notification. With the protected-state notifications
routed to the appropriate firmware handlers, a subsequent paired run reached
all eight NetServices initialization-completion bits. It then requested a
further EHCI transition. An early attached-state response preceded some
service completions and the firmware still timed out; the peer now waits for
the guest's subsequent transition request before reporting that state. A
later periodic-header watchdog trigger blocked that run; support for that
header form is covered by qtest. A subsequent paired host-clock MTTCG run
reached 300.41 RCC guest seconds without an observed DSP reset or exit,
fatal M4 watchdog, or ProcessManager shutdown. The final capture found all
required DIRANA3_APP, PWR_AMP, MIC_ADC, and SYS_LINK threads present. This
is a firmware endurance result for the compatibility configuration, not
proof of full HMI readiness, audio transport, or physical link fidelity.
The responses have not been validated against real hardware.
In a paired host-clock MTTCG run with this experiment enabled, four
channel 2 DMA copies of seven bytes were observed. The original guest still
requested a DSP reset, and the reset observer stopped the run after the last
audio-clock sample at 12.18 RCC seconds. The copies therefore do not resolve
the missing peer or establish audio endurance.
A second paired run with image-verified MOST probes observed four PMS
synchronization starts, four transmit copies and four experimental DMA
completions. The channel 2 descriptor trace shows the guest clearing ready
and then done after each completion. There were no calls to `PmsSyncIn`,
and the DSP reset observer again stopped the run. The audio-clock observer
did not write a sample in that run, so no reset time is inferred from it.
An additional image-verified trace also recorded four synchronization starts
and four TX completions, but no entries at `PmsRx`,
`PmsProcessRxStatusQueue`, or `PmsSyncIn` before the DSP reset. Static
inspection places `PmsSyncIn` downstream of the status queue. These absent
probe hits do not establish which peer responses the hardware would send.
In that trace, channel 1 was configured as control receive: both enabled
128-byte system-buffer slots were marked ready four times, with a 128-byte
local buffer. No channel 1 done transition appeared in the guest-write
trace. This shows receive-buffer setup, not receipt; guest-write traces
alone cannot prove whether hardware changed a descriptor between writes.
For an OS81110 peer, the [public datasheet][os81110-datasheet], section 7,
describes `AllFIFOs:Status(SyncS, StartUp)` after MediaLB initialization
and `AllFIFOs:Status(SyncS, SyncRcvd)` in response to
`AllFIFOs:Command(SyncC)`. Its default interface depends on the INIC
configuration. These symbolic messages are not evidence of this board's
configuration, serialized bytes, bus scheduling, or a received message.
The sync poll that follows the Audio notification is downstream of that
notification; it is not itself the immediate reset trigger.
That second notification does not indicate frame lock: the subsequent poll
timed out. The experimental MediaLB clock peer supplies no bus framing.
The same recovery sequence also occurred in a 5,000-cycle MTTCG endurance
run, which stopped on a guest-requested DSP reset shortly after 12 RCC
virtual seconds. The quick boot result does not establish audio endurance.
A bounded icount control also logged MOST recovery, but Audio's reset
handler saw `(1,2)` without first seeing `(0,1)` and did not request a DSP
reboot during the 19-second observation. Avoid treating the absent reboot
in that control as evidence that MediaLB worked.
To distinguish register programming from frame synchronization, use
`-trace 'enable=mh2p_rcc_mlb_*'`. In the observed failed boot the driver
programmed `MLBC0` to `0x2d`, then repeatedly read `0x2d`: the six-pin
interface, 2048×Fs speed selection, and enable stuck, but the read-only
frame-lock bit stayed clear.
The same trace includes `mh2p_rcc_mlb_table_write`, which records effective
descriptor words after applying the guest's write mask. In a paired run
the guest made 260 table writes before the first lock poll and repeated
table setup during retries; all 4,008 lock polls still returned `0x2d`.
Local descriptor setup is not evidence that the peer transmitted a frame.
The [MediaLB specification][medialb-spec] defines frame synchronization
separately from clock presence and channel transfers. A six-pin peer needs
to supply the FRAMESYNC pattern and the matching System Channel timing;
neither can be inferred from the nominal McASP clock.

The experimental power-clock handoff also preserves the original IPL's
TIMER10 enable before direct-starting QNX. Without that handoff, the
original IPC loader faults when it tries to stop the timer during a DSP
reboot, and the subsequent reload and run commands lose their IPC device
paths. This does not prevent the original MediaLB-triggered reset.
Booting the IPL itself leaves TIMER10 disabled until firmware enables it;
clock-gated accesses still fail.

[medialb-spec]: https://ww1.microchip.com/downloads/en/DeviceDoc/TB0400AN4V2%20-%20MediaLB%20Specification%204v2.pdf
[dra72x-trm]: https://www.ti.com/lit/ug/spruic2/spruic2.pdf
[dim2]: https://github.com/torvalds/linux/blob/v5.10/drivers/staging/most/dim2/reg.h
[os81110-datasheet]: https://ww1.microchip.com/downloads/aemDocuments/documents/AIS/ProductDocuments/DataSheets/OS81110-Data-Sheet-60001289.pdf

## Reproducible checks

Firmware-free synthetic-image, protocol and evidence tests:

```sh
PYTHONPATH=python:tools/mh2p QTEST_QEMU_BINARY="$BUILD/qemu-system-arm" \
  python3 -m unittest discover \
  -s tools/mh2p -p 'test_*.py'
QTEST_QEMU_BINARY="$BUILD/qemu-system-arm" "$BUILD/tests/qtest/mh2p-test"
QTEST_QEMU_BINARY="$BUILD/qemu-system-arm" "$BUILD/tests/qtest/mh2p-rcc-test"
```

The full suite also needs Python's `qemu.qmp` and `cryptography` packages and Korn shell
(`ksh`, or the explicit `MH2P_TEST_KSH` executable path) for preparation
and installer tests. Run it in an environment containing those dependencies;
QEMU's isolated build venv does not necessarily contain them.
Optional graphics/compiler checks need the corresponding host tools, and
some tests skip without an explicitly configured RL78 or Bluetooth test
backend. Passing synthetic tests does not establish original firmware
compatibility. Missing required dependencies are errors, not passing tests.

With your own prepared media:

```sh
python3 tools/mh2p/check_boot.py --qemu "$BUILD/qemu-system-arm" \
  --stock "$MEDIA/stock" --shell "$MEDIA/shell" \
  --output "$MEDIA/boot-check"
```

This checks early startup and shell execution across reset, not full HMI.
The output directory must be new. Logs and manifests remain private.

### Original display initialization evidence

[hmi_readiness.py](hmi_readiness.py) validates retained native display evidence:

```sh
python3 tools/mh2p/hmi_readiness.py /path/to/private/display-capture.log
```

The original `Fw.Display` success message comes from **QNX slog**, not
only JVM stdout. The paired diagnostic owner uses
`display_wait_command(slog=True)` to capture `sloginfo` and retain JVM
stdout separately. Log-source errors, original display failures and explicit
timeouts override success. Bare strings and echoed search commands cannot
satisfy the verifier. Its file-only default remains for synthetic fixtures.
Display initialization success alone does not establish sustained health.

### Existing private live-session diagnostics

These clients require a running compatible diagnostic owner, which this
preview does not supply:

```sh
python3 tools/mh2p/boot_status.py --directory /path/to/private/run
python3 tools/mh2p/hmi_live_control.py \
  --control-directory /path/to/private/run health
python3 tools/mh2p/hmi_live_control.py \
  --control-directory /path/to/private/run persistence-health
```

Boot status is recorded progress, not host/process/service liveness.
Live commands are serialized; do not attach competing console clients.
Keep control sockets, VNC and diagnostic listeners local. Guest logs,
screenshots and dumps may contain personal data even when source does not.

### QNX pbuffer smoke client

[build_graphics_smoke.py](build_graphics_smoke.py) builds an isolated ARM
guest client and bridge libraries using an `arm-none-eabi` compiler.
[prepare_graphics_smoke.py](prepare_graphics_smoke.py) injects them into
a separate diagnostic IFS; [check_guest_graphics.py](check_guest_graphics.py)
checks actual guest output. Run each with `--help`.
These experiments demonstrate guest/host transport, not native GPU execution.

## Model boundaries and development tools

The models include bounded subsets of MMX/RCC clocks, reset, GPIO, UART,
I2C/SPI, storage, PCIe networking, HOST1X and display DMA. Unsupported device
operations are not promises of compatibility. In particular, GK20A execution,
full SOR/link behavior, complete vehicle hardware and all audio peripherals
are unfinished. The original GPU driver still reaches an unsupported
`TOP_DEVICE_INFO(0)` read at GPU offset `0x22700`; do not replace missing
hardware evidence with guessed enumeration tables or readiness stubs.

RCC I2C transfer termination asserts register-access-ready (ARDY), including
when the transfer ends with NACK. The NACK remains visible: completion does
not mean that an amplifier or microphone acknowledged the access, and no
audio slave is supplied by this controller behavior. The DRA7 DATA register
transfers one FIFO byte per access, including 16-bit and 32-bit accesses.
With temporary diagnostic I2C responders, the original driver completed a
20-byte amplifier read that previously faulted when each halfword read
consumed two FIFO bytes. Those responders are not audio-device models.
The original amplifier firmware's mute-status reporting checks bit 0 of
bytes 2 through 5 from the first device and bytes 2 and 4 from the second.
If all six bits are clear it reports mute on; if any is set it reports mute
off. A zero-filled diagnostic response therefore does not represent an
unmuted amplifier. These checks do not identify the devices or establish
their complete status protocol.
With the corrected controller and no diagnostic I2C responders, a paired
firmware run also reached 300.56 RCC guest seconds with the required audio
threads present and no observed DSP reset or exit.

RCC McSPI master transfers also complete on an unattached SSI bus: SPI has
no acknowledgement phase. Such accesses report a guest error and receive
QEMU's undriven SSI bus value, not an audio-chip identity or status response.
Controller transfer completion does not demonstrate DIRANA initialization
or audio processing.

The original RCC audio DSP executable targets TI TMS320C6000. The default
board has no enabled C6000 execution model; DSP clock/crossbar register
coverage is not DSP execution or functioning MessageQ IPC. Original DSP watchdog
recovery remains an unsupported-hardware boundary, not a reason to suppress
watchdogs or supply fabricated heartbeat acknowledgements.
The DSP1 reset registers expose the documented held-reset state, with no
release-history bits, in a fixed powered domain. Status acknowledgement and
asserting both resets are
supported; releasing either reset remains explicitly unsupported without a
connected DSP execution backend. This avoids an external data abort on the
original loader's initial `RM_DSP1_RSTST` (`0x4ae06414`) read without
inventing a completed DSP reset or boot. Power-state changes are likewise
unsupported.
DSP1 root-clock gating is tracked independently; enabling that clock does not
clear reset, complete the module wakeup or execute DSP instructions. The
original loader proceeds to request subsystem reset release, then polls the
release-history bit. With no connected DSP/MMU backend that release is
rejected and the loader does not complete; this is not functioning IPC.
Both DSP1 external MMU register banks use the shared DRA7 MMU model, with
independent TLBs and interrupt outputs.

The private native-backend experiment can be selected with
`-machine experimental-dsp1-backend=/absolute/path/to/libc64xemu_backend.so`.
Use `-machine experimental-power-clocks=on` for the separately modeled
power/clock configuration registers used by the original image.
It loads trusted host code, not firmware, and requires private embedding ABI
version 4; no backend library is bundled with the preview. With this
option the DSP1 reset and boot-vector registers drive real backend lifecycle,
and DSP memory transactions use RCC RAM through MMU0 when both MMU enables
are set. Local L2/L1 SRAM windows are shared with the host. DSP-local system
and MMU apertures bypass external translation and route to their documented
L3 addresses. The DSP1 EDMA channel controller at `0x40d10000` is distinct
from the system EDMA controller at `0x43300000`. Its currently exercised
register model includes event/enable/clear state, DRAE/QRAE, interrupt-enable
state, QDMA event enables, and PaRAM storage. It does not schedule channels,
perform PaRAM transfers, model the transfer controllers at `0x40d05000` and
`0x40d06000`, or fabricate completion interrupts; unsupported accesses still
fail explicitly.
Firmware-free tests check translated instruction fetch and stores, shared local SRAM,
held-core subsystem release, clock pause, MMU faults, MMU reset and safe
DSP-initiated local reset, plus local system/MMU/SRAM routing.
Set `MH2P_DSP_BACKEND` when running the RCC qtests to include these tests.

DSP1 crossbar selectors drive CorePac events 32-95; the two DSP MMUs also
drive fixed events 25/26. Source rising edges are queued and delivered before
the next native batch, avoiding backend re-entry during MMIO callbacks.
Firmware-free tests cover real mailbox conditions, source masking and rerouting,
CPU interrupt selection, clock gating and native-generated mailbox events.
Delivery does not consume messages or acknowledge application IPC.

McASP2 write-FIFO configuration, level accounting, and writes are modeled,
but no McASP-to-EDMA request is generated. The FIFO does not drain: serial
clocks, request timing, McASP data movement, and sustained audio IPC remain
unimplemented.
Complete C66x/CorePac coverage and DPLL-derived execution timing also remain
unfinished. Execution uses a bounded diagnostic quota of 1,000 cycles per
100 microseconds of virtual time, not a claimed hardware clock rate.
For local scheduling experiments, the writable QOM property
`diagnostic-cycles-per-tick` on `/machine/dsp1` accepts 1 through 100,000
cycles per unchanged 100-microsecond interval. It can also be selected at
launch with `-global mh2p-rcc-dsp.diagnostic-cycles-per-tick=N`.
The default remains 1,000; reset preserves the selected quota, and clock
gating still stops execution. This is a bounded diagnostic control, not a
DPLL-derived clock model or a hardware-frequency recommendation. Increasing
it changes the DSP/peripheral timing ratio and host execution cost.
In two local original-image controls, a quota of 2,000 removed the observed
communication-task starvation: the DSP returned its version, verification
result and repeated ping replies, and the original host version wrapper
reported success. The 1,000-cycle control left messages queued with the
communication task ready but not scheduled. These controls still timed out
waiting for full HMI input readiness at 420 host seconds. They do not
establish a calibrated clock, complete audio, or end-to-end startup health.
Backend or memory errors stop native execution explicitly; they do not
produce readiness or heartbeat acknowledgements. The opt-in device is
unmigratable. Do not use this experiment as an audio-endurance pass.
QOM properties `pc`, `cycles`, `failed` and `error` on `/machine/dsp1`
provide execution diagnostics, not firmware health. DRA7 EDMA state is
maintained by QEMU's separate controller model, not the backend's
C6455-derived EDMA test hooks.
The read-only `registers` property returns 97 unsigned words in the order
A0-A31, B0-B31, control registers 0-31, then PC. The
`cached-register-memory` property reports resident data-cache bytes around
register-held addresses; a missing entry means no resident line, not zero
memory. Neither diagnostic executes instructions, accesses host memory/MMIO,
fills caches or writes back dirty lines. Both report an error when no backend
instance exists.

A longer paired control at the explicit 2,000-cycle quota, retaining the
private backend's existing floating-point assumptions, was observed in the
original DSP firmware's `C$$EXIT` loop at 32.295 RCC virtual seconds
(628,940,000 DSP cycles). The backend still reported `failed=false` and continued counting
instructions in that terminal loop. Successful earlier ping replies, an
empty backend error and increasing cycle counts therefore cannot establish
DSP survival. Instruction history traces the exit to the native McASP1
receive high-clock reset timeout: the guest requests global control
`0x1f02`, but reads `0x1f00` until its polling counter expires. That receiver
selects an external serial clock, which the current MLB high-clock peer does
not supply; the DRA7 initialization sequence requires a running external
ACLKR for global-control synchronization. The default configuration still
has no external receive serial clock. Forcing the reset readback or extending
the guest timeout would conceal that missing hardware, not fix it. This is
not a five-minute endurance pass or a backend-detected execution fault.

For local clock-routing experiments, machine properties
`experimental-mcasp1-rx-clock-hz` through
`experimental-mcasp8-rx-clock-hz` connect an explicit external ACLKR input
(0, disconnected, by default; maximum 1 GHz). These are independent of
the MLB high-clock peer. They require experimental power clocks, module
enablement and asynchronous RX external-clock selection; synchronous RX
continues to use the transmitter clock and frame sync, bypassing both RX
generators regardless of the receive frame-source setting.
Reset changes synchronize after one
selected serial-clock period, including receiver state-machine release into
its initial frame-sync wait. An asynchronous internal RX frame-sync generator
is not implemented and its reset-release acknowledgement remains withheld.
Disconnecting the clock stalls pending changes
without clearing already latched state. This fixture does not establish the
real board's clock routing or frequency. It supplies no frame sync, samples,
receive FIFO data or DMA events, and is not an audio-health verdict.

A paired original-firmware control with the explicit 3.072 MHz McASP1
receive-clock fixture completed the five-minute DSP-survival observation.
The exact acceptance sample was 300.025970 RCC virtual seconds; the final
DSP sample reached 300.096222 seconds and 5,984,976,000 cycles. Across 973
samples there was no backend fault, terminal firmware exit, counter reset
or cycle regression. Native logs contained no fatal M4 watchdog, native DSP
watchdog reset or completed ProcessManager shutdown. All eight required
watchdog/control threads in `DIRANA3_APP`, `PWR_AMP`, `MIC_ADC` and
`SYS_LINK` remained present in the final capture, including `SLK_CYC`.
The bounded paired run and all helpers exited successfully after 9,868.62
host seconds; this was five guest minutes, not five host minutes.
McASP1 and McASP8
receive reset readback reached `0x1e`; the latter also requires synchronous
receive to bypass its local frame generator, not just its clock generator.
Original firmware, watchdog deadlines, diagnostic DSP quota and the six
existing floating-point assumptions were unchanged. This establishes
survival under the explicit experimental clock fixture, not physical board
clock routing or an operational receive audio stream. Receive samples/DMA
remain unimplemented, and amplifier I2C NACKs still occur.

The endurance run averaged 32.9 host seconds per RCC virtual second.
A subsequent bounded performance experiment did not establish an end-to-end
speedup from caching external DSP instruction decoding and packet validation,
so those candidate changes were discarded. Timing the backend step calls in
that experiment measured 20.16 host seconds inside the DSP backend over
196.74 elapsed seconds; in a later 20-million-cycle window, approximately
3.88 of 28.65 host seconds were inside the backend. The remaining time is
outside those calls, not accounted for by DSP interpretation. These are
startup-window measurements, not a complete endurance-run profile. The
deterministic RCC `icount shift=0` profile and guest pacing remain unchanged;
the long runtime must not be attributed solely to the DSP interpreter.

For local profiling, `MH2P_EXPERIMENTAL_TIMER_NOTIFY=1` limits icount
notifications of non-default virtual timer lists to those with expired
timers; the default timer-list notification is unchanged. This is disabled
by default, incompatible with record/replay, and is not an endurance- or
audio-health result. Short paired
controls with identical binaries measured 31.13 host seconds per RCC virtual
second without it and 24.74 with it in a roughly 100-host-second later
window. The opt-in run passed bidirectional network checks and showed no
native DSP failure, reset, or firmware exit in that short observation.
Timer ordering across AioContexts and longer guest operation still need
validation. Do not use this experiment as evidence that the five-minute
survival result has been reproduced.

For local TCG profiling, `MH2P_LOCAL_TB_PC_CACHE=1` enables an experimental
host-PC translation-block lookup cache. Tree changes clear the cache while
holding the tree lock. Set `MH2P_LOCAL_TB_PC_CACHE_VERIFY=1` as well to
compare cache hits with the original tree lookup; verification adds overhead.
Both options default to off. With the timer experiment also enabled, short
paired controls using the same binary measured 24.66 host seconds per RCC
virtual second without the lookup cache and 22.68 with it in a roughly
100-host-second later window. The cache-enabled run passed bidirectional
network and display-connection checks without a native DSP failure, reset,
or firmware exit. These results do not establish longer-term stability.
The ARM TCG self-modifying-code stress test also exercises repeated small
translation-cache flushes, with this lookup cache both disabled and enabled.
It exposed a stale predecessor used for chaining after a synchronous flush;
the local fix discards that predecessor when generation flushes the cache.
These synthetic tests do not replace paired firmware endurance validation.
A later bounded paired run with both experiments and lookup verification
enabled reached 14.29 RCC virtual seconds in approximately 400 host seconds.
It passed the bidirectional network check, with no sampled DSP failure,
reset, or firmware exit. The run was stopped at its host-time bound; the
RCC display connection and five-minute survival were not verified.

A subsequent paired endurance run with both experiments enabled and lookup
verification disabled reached 300.049 RCC virtual seconds. The observation
took 7,430 host seconds, compared with 9,869 seconds for the earlier
unoptimized endurance run; this is a comparison between separate builds
and runs, not a same-binary control. The active observation window averaged
24.66 host seconds per RCC virtual second. The network check passed, the
required audio control and watchdog threads remained present, and no DSP
failure, reset, or firmware exit was sampled. Both runs used the explicit
McASP1 receive-clock fixture and diagnostic DSP assumptions described above.
This result does not verify physical clock routing, receive audio, or full
HMI readiness; the RCC display connection was not verified in this run.

A separate short, instrumented paired run with both experiments enabled
investigated the remaining translation-block jump-cache misses. Across its
last ten complete five-million-lookup windows, about 86.20% were hits,
5.09% missed because a different virtual PC occupied the entry, and 6.45%
missed because the instruction-count portion of the translation flags
differed. These counters include all RCC vCPUs and add profiling overhead;
they are not an end-to-end speed measurement. In particular, changing the
instruction count or reusing a translation with mismatched flags would change
guest execution and is not an optimization established by this measurement.
Another instrumented run counted pairs of instruction-count flags at those
misses. In its final complete million-miss window, the four pairs 0/1, 1/0,
0/2 and 2/0 accounted for approximately 53.5% of count-mismatch misses.
Here a count of zero encodes the normal maximum translation size, not zero
guest instructions. This identifies a possible cache-associativity experiment,
but does not by itself establish a speedup or safe invalidation.

A local experiment separated the zero-count and nonzero-count translations
into two jump-cache entries. With the timer and host-PC cache experiments
enabled in both configurations, a same-binary control measured 24.95 host
seconds per RCC virtual second without the extra entry versus 23.95 with it
over an approximately 290-host-second window. A reverse-order repeat measured
23.95 without it versus 23.98 with it. These short observations did not show
a repeatable improvement, so the extra jump-cache experiment was removed.
The four runs passed bidirectional network checks and showed no sampled DSP
failure, reset, or firmware exit; they were not endurance or audio tests.

The original RCC loader now creates its IPC device nodes and loads/starts
the unchanged DSP image through its own allocated mappings. TIMER10 is connected
to the existing counter/IRQ/clock/reset model. The power-clock experiment also
provides reset-only McASP configuration state: format, slot, clock-divider,
serializer and disabled FIFO configuration, with independent instances and
documented reset values. McASP1/2 have 16 serializers and McASP3-8 have four.
Clock-source selection while disabled does not enable a module or serial clock.
This configuration scaffolding does not implement the complete OCP clock-gating
protocol or active audio data path. McASP2 TX FIFO enable/status/write/flush
are modeled, but the FIFO does not drain.

McASP global-control writes record a pending reset-release request. Without
connected serial clocks, the synchronized global-control readback stays reset;
the requested value is not a readiness acknowledgement. Read-only machine
properties `mcasp1-reset-request` through `mcasp8-reset-request` expose that
distinction. PRCM module enable/disable and clock-source selection are
modeled; external receive serial clocks require the explicit fixture above.
Clock adjustment remains unsupported.
With experimental power clocks enabled, direct-start boot restores the
original IPL's McASP1/2/3/6/8 handoff: MODULEMODE=2 and AHCLKX source MLBP_CLK
(`0x0d000002`). Starting an IPL instead retains hardware-reset clock state
so that the IPL performs those writes itself. Enabling the module does not
release serial resets, create a MediaLB lock, or generate DMA events.
Mailbox EOI accesses preserve the existing level IRQ and FIFO conditions; they
do not consume messages or acknowledge application IPC.

An earlier fault-free capture exceeding 200 million native cycles was stuck in
a GateMP list traversal. Cache-aware execution tracing identified a backend
instruction-timing defect: predicated-off protected loads failed to generate
their four mandatory NOP cycles. A firmware-free regression fails before the
timing fix and passes afterward. The original loader now proceeds through the
observed DRA7 EDMA shadow-register setup and reaches 200 million native cycles
without a backend fault. That capture reports `ER=8`, `EER=0`, but it predates
removal of an unverified FIFO-enable event injection; the ER value is not
evidence of a firmware-generated McASP request. McASP2's write-FIFO remains
empty and its serial reset request remains pending. This proves neither an
EDMA transfer nor audio/watchdog health or sustained HMI.
In a post-FIFO-correction, pre-clock-handoff 22.6-million-cycle
isolated-loader capture, McASP2's
PRCM clock control is `0x0d030000`: the AHCLKX source selector is MLBP_CLK,
but IDLEST is 3 and MODULEMODE is 0. Firmware has requested TX high-clock
reset release (`XHCLKRST`), while EDMA PaRAM sets 3, 64 and 65 describe a
128-byte transfer from DSP memory to the McASP2 data port. ER, EER, QER and
QEER are all zero, as are QCHMAP entries; no transfer is active. The isolated
loader stops the original service manager, so the module/clock ownership path
must be checked with original startup before implementing transfer-controller
behavior. This capture is not audio-health or watchdog evidence.
The isolated loader probe stops the original service manager and is not a
paired host-attachment or audio-endurance test. Successful loader startup and
cycle accumulation are not successful audio IPC or watchdog endurance.
In a bounded paired startup with the original production service manager
retained, the DSP ran 86.677 million cycles without a backend fault. McASP2
still selected MLBP_CLK with MODULEMODE=0 and IDLEST=3; its TX FIFO was empty,
XHCLKRST remained pending, DRA7 EDMA ER was zero, and all eight QCHMAP entries
were zero. EDMA event-enable and QDMA-enable state were not captured in this
run. This 180-second diagnostic stop is not evidence of an audio transfer,
watchdog renewal or sustained HMI health. The capture is recorded in
`original-rcc-audio-dsp-analysis-20261110-b/native-rcc-integration.json`.

A bounded paired capture reached 86.684 million native DSP cycles without a
backend fault. The RCC log reported PCIe endpoint initialization, and MMX
enumeration found the TI `104c:b801` endpoint at `B3:D0:F0` behind `B2:D0:F0`;
the inactive link on bus 1 is a different bridge path, not evidence that the
RCC endpoint is absent. In that run, `devnp-mib-rcc.so` repeatedly reported
`rcc_attach(): RC is not initialized, loop.` Static disassembly shows
`rcc_attach` polls the PCIe subsystem dword at `0x5100002c` until it equals
`0xdeadbeef`. A later bounded capture passively observed the native MMX
initializer changing this value from the QEMU reset value `0x00010000` to
`0xdeadbeef`; PCI command memory-space enable and BAR0/BAR1 assignment appeared
at the same time. The unmodified MMX crossboard initializer exited
successfully, retry messages ceased, and the original `rcc0` interface was
configured with successful bidirectional ICMP checks. This resolves the
identified RC-ready predicate without a QEMU model change. Startup proceeds
past the retry loop, but the service manager later reports no
`StartUpResponse` from `MIC_ADC`. The same boot log records startup-response
timeouts for several other applications, so the `MIC_ADC` timeout is a
diagnostic lead, not an established audio root cause; the retained PID record
does not include an application-level process inventory. The DSP reached
164.752 million cycles without a backend fault, while McASP2 remained
module-disabled, its TX FIFO empty, and EDMA event/enable/QDMA state clear. The
paired run was forcibly stopped by the diagnostic wrapper timeout and does not
establish audio transfer, watchdog renewal or sustained HMI health. The
capture is recorded in
`original-rcc-audio-dsp-analysis-20261110-b/native-rcc-integration.json`.

A separate paired audio capture confirms that this short startup timeout is
not, by itself, evidence that the audio services fail to start: its RCC log
later records `MIC_ADC`, `SYS_LINK`, `PWR_AMP`, `WAV_PLAY`, `AUDIO_ASI` and
`Audio` startup markers. That capture still failed native health checks:
the first logged watchdog mismatch was `DIRANA3_APP`'s `SND_MON` at 144.110
seconds (5082 begins, 5081 ends), followed by `SYS_LINK`'s `SLK_CYC` at
161.043 seconds (172 begins, zero ends) and `PWR_AMP`'s `SND_MON` at 166.281
seconds. `SYS_LINK` later warned of a DSP watchdog at 219.486 seconds and
reset it at 229.671 seconds. This is an event ordering, not a proven causal
chain. In the paired run, a genuine six-byte SPI transaction completed but
returned six undriven zero bytes because no audio peripheral is modeled;
`PWR_AMP` also logged repeated I²C NACKs for address `0x6d` on controller 5.
These observations identify unanswered device interactions, not the correct
hardware responses. Keep these separate captures distinct: the PCIe-handoff
capture stopped before its later audio-service startup window.

The same older candidate also has a control with intermediate console dumps
disabled. It records no application-thread watchdog or SIGWD failures, but
still records DSP watchdog resets and a later orderly application shutdown.
This does not isolate console dumping as the cause of the earlier thread
failures, but it means the earliest DIRANA3_APP mismatch is not established
as an unavoidable startup failure. Its M4 UART7 log does record
`[IPC WD] REBOOT ! ! !` at M4 tick 61010, followed by reset requests and
the native transition from `ON_SWDL` to `IOC` at tick 61063, starting SoC
standby. A later native-DSP capture repeats the IPC watchdog reset request
at tick 61011 and the standby transition at tick 61091. These are M4
timestamps, not A15 log timestamps. Both retained traces have five retries
with expected challenge value still 1 and zero accepted-renewal branch hits:
the first valid reply never arrives, rather than successful renewals later
ceasing. An earlier capture has 37 accepted renewals and no IPC timeout.
The underlying first-reply failure remains unresolved; working PCIe
networking or missing A15 thread-watchdog messages must not be interpreted
as native watchdog health.

[hmi_readiness.py](hmi_readiness.py) optionally checks this independent
failure evidence with `--m4-uart /path/to/rcc-m4-uart7.log` alongside the
display console capture. A timestamped native IPC watchdog reboot, M4 idle
watchdog timeout, fatal application-watchdog loop or M4 power-controller
watchdog reset request fails
the check even if display initialization succeeded. Normal watchdog setup
and status messages do not fail it. An empty or short M4 capture contains
no such failure evidence, but is not a watchdog-health pass.

The unlocked DSP execution path previously lost a reset release made while a
batch was running: completion destroyed the backend without reevaluating the
PRM request. It now reevaluates that request after the batch ends. A concurrent
ARM vCPU regression checks both release and continued assertion, including
PRM status and backend execution. This race is not established as the cause
of the historical watchdog errors.

With this fix, paired run `dsp-reset-endurance-20261124-ba` reached 300.45
RCC guest seconds; all observed audio threads remained present, the watchdog
checks passed, and 566 DSP samples recorded no reset after execution, firmware
exit, or backend failure. The run still logged 71 distinct CAN PDU timeouts,
including entries 68 and 73 at tick 30131. It does not establish working audio
or full HMI readiness.
Static receive-table analysis finds direct CAN-to-COM routes for 68 of those
71 monitored handles. The other three have no matching PduR input in the
examined receive table. These are configuration routes, not evidence that the
messages reached a particular bus or that their payloads, timing and signal
semantics are known; several routes have different receive callbacks.

For RCC audio captures, add `--rcc-audio-log /path/to/rcc-boot-0.log`.
A native `[SLK_CYC]` timestamped `[SL_DSP_Watchdog]Reset: DSP WD Detection`
line fails the check even if display initialization or subsequent DSP replies
succeeded. A native `SIGWD` thread-watchdog signal or a `TWD_MON` thread error
also fails the check. The latter allows one interleaved console input byte
before the record, as observed in a historical capture. A watchdog warning
alone is not a reset. Command echoes are not
accepted as native reset records, and absence of reset records does not
establish sustained DSP or audio health. The same option rejects a native
`[PMR_RBT]` completed process-shutdown record. Use captures ending before
intentional guest shutdown when checking an endurance interval.

Short original-QNX controls show that the unchanged A15 `IPC_APP` can
initialize its `IPC_CYC` thread at its native priority 1, waiting on the
network stack. This takes approximately 3.3 host seconds in isolation and
4.3 seconds with original MOST running. The older failing audio thread
snapshot instead has thread 5 unnamed and READY. Scheduling/startup progress
is therefore a lead, but neither a demonstrated scheduler defect nor grounds
to raise firmware priorities. A separate bounded native-IPU1 control did
not reach an accepted renewal; loader release and service liveness are not
a successful watchdog exchange.

The RCC architectural counter uses the DRA7 COUNTER_REALTIME master
counter, nominally 6.144 MHz, not its 20-MHz SYS_CLK1 input. The original
QNX qtime syspage expects 6,144,000 cycles/second and 6,144 timer ticks per
millisecond. Previously the board configured 20 MHz: isolated, unchanged
QNX `sleep 1` and `sleep 2` consumed only 0.311 and 0.618 modeled seconds,
measured against the independent 32-kHz counter. With the board setting
corrected, they consume 1.000 and 1.996 seconds; the complete control takes
about five host seconds. The separate TIMER2 SYS_CLK1 counter remains
20 MHz.

This is a board clock correction, not a change to firmware watchdog limits
or priorities. Generic ARM timers currently round their period to integer
nanoseconds: at the nominal 6.144-MHz setting they use 162-ns ticks,
approximately 0.47% fast. The firmware-free
[test_rcc_counter_clock.py](test_rcc_counter_clock.py) executes guest
counter reads and a virtual-timer expiry, checking their rate against the
independent 32-kHz clock with this precision limit. The RCC qtest also
checks the configured frequency across reset and preserves the 32-kHz
and 20-MHz peripheral counter rates. Original IPC_APP still initializes
IPC_CYC at priority 1 alongside MOST after the correction, in a roughly
6.5-host-second control.

A separate bounded RCC-only native control, with the corrected clock,
original M4 firmware, original IPC_APP and the previously verified external
SubCPU wakeup replay, observes two genuine accepted watchdog replies:
challenge 1 receives 2, challenge 3 receives 4, and M4 advances its next
challenge to 5 with elapsed count reset. Both ring-ready words are set by
the original applications. This takes approximately 26 host seconds.
No internal IPC reply or readiness value is injected.

The isolated control must start IPC_APP after M4's original shared-ring
clear, not before loading M4. Starting A15 IPC first lets that later clear
erase A15's ready word; the resulting no-reply observation is a control
startup-order defect, not evidence that native transport is broken.
The paired production path already loads M4 before launching IPC_APP.
The paired probe also rejects timestamped native IPC reboot and
power-controller watchdog reset requests, even with healthy register
snapshots; it retains its legacy rejection of fatal application-watchdog
text without timestamps.

These controls establish a short native watchdog exchange, not audio
operation or sustained HMI health. Older captures using the incorrect
clock are not corrected-clock endurance evidence.

An initial corrected-clock paired control is deliberately capped at two
host minutes, with fatal M4/audio-watchdog checks active before HMI
control readiness. It reaches original RCC PCIe link enable and MMX
broker launch, but not HMI control readiness or an input/rendering check
within that budget. This is an incomplete startup observation, not a
watchdog-health pass or evidence of a firmware watchdog timeout. The
private bounded launcher initially reduced the RCC PCIe initializer
poll from 25 guest seconds to one; subsequent host-paced polling is
described below. Firmware startup, watchdog settings and priorities
are unchanged.
Paired controls must also verify current graphics-adapter source hashes:
stale diagnostic adapters are rebuilt, never accepted by bypassing their
provenance checks.

Two shorter 45-host-second startup-cost controls use the existing opt-in
TCG round-robin execution/idle counters. In their first measured RCC
windows, about 9.77 CPU seconds per 10 host seconds are spent inside guest
execution, advancing 1.31 and 1.29 guest seconds respectively. Changing
only the broad TaskManager diagnostic plugin to its IPC-only mode reduces
trace output from about 1.8 MiB to 16 KiB but shows no startup speedup.
Guest execution here includes device and plugin callbacks; these counters
do not identify a guest hot loop or prove instruction latency is the cause.
MMX initially executes heavily, then spends about 9.90 of a 10-second
window idle while its guest clock advances about 9.88 seconds. Its combined
storage mount/stage-two loading command takes about 14.3--14.6 host seconds;
this is not an isolated storage-throughput measurement. Neither shortened
capture reaches HMI readiness. Their explicit deadline failures must not
be treated as successful health checks, and narrowing the trace is not a
demonstrated performance fix.

Initial per-core profiles are superseded: a firmware-free shared-M4-block
test demonstrates that plugin callbacks can report the translating CPU
instead of the executing CPU under single-threaded TCG. The plugin code
generator incorrectly treats non-parallel execution as single-vCPU
execution and embeds a constant CPU index. The local debugging correction
loads the executing CPU index at runtime. The reproducer detects 781,221
wrong-core callbacks before the correction and none afterward.
An earlier inline-instrumented diagnostic caused an early M4 terminal
exception, including when host sampling was removed; those captures are
invalid performance baselines. That inline failure has not been retested
with the CPU-index correction and must not be assigned a root cause from
these observations. No inline instrumentation or host signal sampler is
enabled by the retained private profile option.

The corrected 45-host-second callback profile identifies CPU 0 as A15,
CPUs 1/2 as IPU1 M4, and CPUs 3/4 as IPU2 M4. Block-entry-weighted
instruction estimates are 835.3 million, 409.5 million, 711.2 million,
zero and zero respectively. These are not host CPU-time shares or exact
retired-instruction counts; callbacks add overhead and a block can exit
before all its instructions execute.

The corrected capture also resolves individual block starts within M4
page `0x99000`. Original Thumb disassembly places dominant blocks
`0x99bb0`, `0x99bc2` and `0x99bb6` in the shared-memory gate routine at
`0x99b98`: it writes a per-core byte, reads the word at the gate object's
offset 4, and retries when the word is greater than `0x100`. Core 1
(IPU1's second core, QEMU CPU 2) additionally executes three byte
load/store pairs before retrying. The caller at `0x9da18` checks a
per-core nesting value before entering this routine. Sparse register and
memory snapshots consistently identify gate object `0x805a3a9c` and retry
word `0x101`, with register core IDs agreeing with callback CPU indices.
CPU 1 records 730,919 entries and 730,919 acquisition-path hits; CPU 2
records 1,171,245 entries and 1,171,244 acquisition-path hits. They record
25,857,276 and 20,813,062 retries respectively. This is substantial
contention with continuing progress, not a permanently deadlocked gate
or the extreme imbalance suggested by the invalid earlier attribution.
It does not establish a scheduler defect or justify bypassing the gate.

For development startup, RCC instruction-count pacing is a useful
explicit experiment. A same-build isolated original-M4/IPC_APP control
verifies two real watchdog renewals (1 to 2, then 3 to 4) in 10.60 host
seconds at shift 2, versus 25.75 seconds at shift 0, approximately 2.4
times faster for this control. Neither challenges nor replies are
injected. This changes virtual nanoseconds per aggregate instruction,
not the hardware counter frequencies or firmware watchdog intervals,
and is not a measured target-CPU frequency or full-HMI speedup.
The firmware-free counter/expiry test runs at both shifts 2 and 5.
The existing paired-probe option is
`--experimental-rcc-icount-shift 2`; MMX remains at its separate default.
The private paired launcher now forwards an explicit
`--development-rcc-icount-shift=2` and records it in startup metadata.
Normal defaults remain unchanged. A 45-host-second paired check at
shift 2 advances RCC further but still does not reach HMI control
readiness, rendering or input acceptance.

Longer, bounded 120-host-second paired controls at RCC shifts 2 and 4
both reach native PCIe link-up, the MMX PCI server and MMX broker startup,
but neither completes the original RCC `ifconfig rcc0` query before the
deadline. Shift 4 is not an accepted development profile. Native PCI
server logs identify a separate 20-guest-second wait for PCIe port 0,
followed by "link is not active"; the `/dev/pci` wait takes about 21 host
seconds in both captures. This is not a storage-transfer measurement
or justification to force a disconnected link up.

The private quick-start harness now omits repeated RCC `sloginfo` dumps
while retaining the initializer process inventory, native process-liveness
and link checks, and network acceptance. An earlier shift-2 control reduced
the post-link capture from about 16 KiB to 3 KiB but still stopped at the
incomplete RCC interface query.
This is diagnostic-output reduction, not a demonstrated HMI startup fix.
Normal verbose diagnostics remain available, and no watchdog limits,
firmware priorities or default clock settings are changed.
The first bounded network-poll fix checked once per RCC guest second
instead of sleeping 15 guest seconds after a missing `rcc0` sample.
The verbose eight-sample, 15-second polling profile is unchanged. With
the native DSP running, the former sleep could outlast the entire
420-host-second diagnostic: only about 12 DSP-timer seconds advanced in
that window. This was an observer delay, not proof of a stuck network
driver. A fresh control with the shorter poll configured `rcc0` at its
second sample, passed both native ping directions, initialized the
original HMI display locally and reached live control setup near the
deadline. It still failed the 420-second input-verification diagnostic;
RCC display attachment, full readiness and the 120-second startup target
remain unverified. An optional private `--native-startup-waits` capture
observes the original threads after the first missing-interface sample;
the first capture found ProcessManager waiting on process loading,
before NETWORK_MGR had started. It does not change service priorities,
invent network interfaces or shorten firmware timeouts.
The short-poll repeat also completed a native touchscreen round trip
`100221 -> 262 -> 100221`, but its health observer reached the deadline
before accepting the result. A further control using the existing `--lean`
profile, without the heavy console/lifecycle and SYS_LINK instruction
tracers, completed rendering and reversible native input in 390.12 host
seconds and shut down normally. Both native ping directions passed; no
DSP backend fault was recorded. This passes the extended diagnostic only:
the unchanged 120-second startup target, RCC display attachment, native
RCC persistence and sustained readiness remain unmet or unverified.
A subsequent cycle-equivalent backend batching experiment also completed
both native ping directions and reversible input, in 396.14 host seconds.
It preserves per-cycle execution and first-fault handling but does not
demonstrate a startup speedup over the 390.12-second control.
An opt-in RCC display monitor now samples every guest second in bounded
mode (25 seconds in verbose mode), including native thread/register maps
and listeners. Its first capture observes the original `Display_ASI`
listening on `10.0.0.16:21436`, after an initial agent-start error followed
by successful retry. This excludes a permanently absent display listener,
not a late or otherwise unsuccessful MMX attachment. This heavier diagnostic
itself exceeded the startup window; it is not an input/readiness pass.
The monitor reader is now stopped before QEMU's console cleanup, including
timeout shutdown, so it cannot race a closed console during teardown.
A lean follow-up without IPC memory snapshots again passes both native
ping directions and the native input round trip, in 402.12 host seconds.
Removing those snapshots therefore does not demonstrate a startup speedup
either; the remaining delay cannot be attributed to that observer alone.
Passive host timing of every native console command further identifies
two one-guest-second RCC startup samples taking 29.60 and 39.23 host
seconds, a network-retry sleep/sample taking 56.54 seconds, and the original
two-packet RCC ping taking 61.59 seconds. The latter is a diagnostic
inter-packet wait, not evidence that the first packet or driver hung.
Bounded network checks now request two ICMP packets with 100 ms spacing
(`ping -c 2 -i 0.1`) while retaining the original strict two-reply validation
in both directions. Verbose checks keep their original one-second packet
spacing. This changes only the diagnostic workload, not guest firmware
timeouts or the emulated clock rate.
Both bounded RCC initializer and interface polls now sample immediately
and retry after 100 ms of host time, rather than issuing a guest sleep.
Retries stop after 120 attempts or 180 host seconds, whichever comes first;
each native console command retains its own timeout. The original process
identities and interface checks remain mandatory, and verbose diagnostic
guest sleeps are unchanged.
The final host-paced control completes both native ping directions,
original local HMI rendering and a reversible native touchscreen transition
in 325.47 host seconds, versus 400.63 for the fully timed control before
these changes (about 19% less elapsed time). The two transitions change
780763 and 921316 content pixels and complete in 3.77 and 2.43 host seconds.
The owner and all helpers exit cleanly. RCC ping still takes 44.09 host
seconds under native load despite the shorter requested interval, so not
all of its latency was the diagnostic timer. The 120-second startup target,
RCC display attachment, native persistence and full readiness remain unmet
or unverified; this is a measured diagnostic-wait improvement, not a full
emulator acceptance pass.
The missing RCC display attachment was a harness artifact. The 16550 model
writes one byte per chardev write. QEMUMachine's AF_UNIX console socket was
read only during harness commands, so it filled after a few hundred bytes.
The RCC UART then correctly held THRE clear (LSR 0x00, IER 0xf, timestamped
PCIe/UART trace), which blocked RCC console writers in the startup chain and
delayed the eso agents and `clientRCC_disp` until the next RCC command. The
harness now relays each console continuously into an unbounded host buffer
(disable with `--no-console-relay`). The guest stream is unchanged, and no
firmware, timeout or clock was altered. With the relay and the DSP alive,
the original MMX connection to `Display_ASI` (`10.0.0.16:21436`) becomes
established about 65 host seconds after rendering. Rendering and native input
remain verified (368.6 s including that wait), and all five RCC broker
connections to MMX port 21100 are present at the normal display check. A
normal relay control completes in 320.45 host seconds; at its single
display check, 21436 is not yet established. The 120-second target,
persistence and sustained readiness remain unmet or unverified.
An opt-in targeted RCC thread-inventory control also reaches only the
`pidin` table header before its deadline, so these captures do not
establish a network-driver deadlock specifically. RCC process-query
progress during concurrent native startup remains unresolved.

For a local development experiment, the paired probe accepts
`--experimental-concurrent-startup` together with `--network` (or `--asi`).
After the original MMX initializer exits and its post-link registers
verify, this resumes RCC while MMX starts its PCI server and performs
crossboard setup. The default retains frozen diagnostic checkpoints.
Pre-peer/reset-release sequencing and all native PCI, BAR, crossboard
and bidirectional-network checks remain required; this option neither
forces readiness nor changes firmware priorities or guest clocks.
Its selection is recorded in the probe result. Concurrent execution
alone is not evidence of full HMI readiness.
A bounded shift-2 control verifies both guests running during the MMX
PCI-server wait and advances native M4 ticks to about 25 guest seconds,
versus about 17 with the frozen checkpoints. MMX broker startup remains
about 89.5 host seconds after the first prerequisite in both controls.
A concurrent shift-4 control reaches about 78 native M4 guest seconds,
but still does not complete the RCC network query within 120 host
seconds. Neither combination is an accepted HMI development profile.
With the corrected UART and the redundant post-link inventory replaced
by checks that the original manager and IPC PIDs remain alive, a later
shift-4 control fails a native M4 application watchdog at tick 46100.
It is a real guest failure, not merely an observer timeout. At shift 2,
the original RCC interface query completes and MMX receives both ping
replies from RCC without packet loss. Quick mode now reuses that validated
RCC interface capture rather than querying it twice; it still requires
both native ping directions. The return ping does not complete within
the 120-host-second control, so bidirectional-network and HMI acceptance
remain incomplete.
The optional `mh2p_pcie_rpc` trace records the real operation, translated
peer address, transfer size, returned value/status and host nanoseconds
spent completing each PCIe RPC. It is off by default and can be enabled
per guest with QMP `trace-event-set-state`; it does not change transactions,
cache memory or manufacture completions. The firmware-free
[test_pcie_config.py](test_pcie_config.py) verifies actual reverse-memory
data, trace fields and runtime enable/disable behavior.
The firmware-free timer check additionally verifies WFI wakeup and
delivery of virtual-timer interrupt 27 through the GIC at shifts 2 and 5,
not only timer status-bit expiry.
Read-only native instruction-word capture identifies the frequently
sampled A15 PC `0xfc405758` as the instruction immediately after WFI
at `0xfc405754`, not a demonstrated busy-spin loop. The same capture
also observes later kernel execution. At the sampled idle points,
the GIC reports no eligible interrupt; the console UART has no
pending received byte. These observations narrow the diagnosis but
do not establish why native networking and console completion remain
delayed, or validate a ready-to-use HMI.

The local RCC UART model now gives its transmit FIFO the DRA7 depth
of 64 bytes instead of inheriting the generic 16550 core's 16 bytes.
[test_rcc_uart.py](test_rcc_uart.py) uses a real undrained Unix-socket
backend to create backpressure, verifies the full flag remains clear
through 63 queued bytes and asserts at 64, then checks the exact drained
byte sequence. It repeats after a system reset. The original model fails
the capacity assertion; the corrected model passes. This is a verified
transmit-capacity correction, not a complete OMAP UART implementation
or evidence that full HMI startup is fixed. Other boards retain their
existing serial FIFO behavior.

The opt-in RCC machine property `experimental-uart-efr=on` separates
the bank-B Enhanced Feature Register
(`LCR == 0xbf`, offset `0x08`) from the normal IIR/FCR alias. Previously,
the original driver read interrupt status as its feature settings and
wrote FIFO control when it intended to update EFR. A firmware-free
regression reproduces the incorrect `0xc1` reset read and verifies
independent EFR/FIFO state with byte/word accesses after both UART soft
reset and system reset. Original-QNX register traces now show EFR reads
of `0x00` and `0x50`, rather than FIFO-status bits.

The same opt-in also selects a 64-byte receive FIFO and standard DRA7
receive thresholds of 8, 16, 56, and 60 bytes. The serial core retains
its default 16550 thresholds for other users. Firmware-free loopback
tests check every threshold, exact FIFO capacity, overrun preservation,
and soft/system resets with the option both enabled and disabled.
Separating EFR alone exposed a coupled receive-threshold bug: the original
M4's `FCR=0x77` selected a four-byte 16550 threshold rather than the intended
sixteen-byte DRA7 threshold. Although all 40 original SubCPU wakeup-frame
bytes reached RHR intact, the native startup gate was not released.
With corrected receive geometry, the original M4 decodes the wakeup frame,
writes its own startup token, and the original manager again reaches its
PCIe initializer in the short matched control. The observer never writes
the token. This fixes the earlier experimental startup regression, not
full HMI acceptance. A subsequent paired control reaches native PCIe and
verifies both MMX-to-RCC ping replies, but still does not complete the
RCC return-ping command or HMI input verification within 120 host seconds.

Enhanced flow control and TCR/TLR/SCR threshold overrides remain
unimplemented; enhanced flow-control selections are explicitly logged.
The option remains experimental and off by default while those remaining
enhanced-register behaviors and paired HMI startup are investigated.

Short original-QNX controls verify both numeric and ordinary loopback
pings in about 1.1 host seconds without the stock manager workload.
With the original dual M4 firmware and IPC_APP running, two genuine
watchdog renewals and a loopback ping still complete; that ping takes
about 3.35 host seconds. These controls do not validate the paired HMI.
During a stalled paired startup, the native virtual timer is rearmed
12,053 times with 6,144-count steps and continues asserting interrupts.
Optional PCIe RPC tracing records 1,610 MMX transactions taking about
44 ms cumulatively and 6,764 RCC transactions taking about 82 ms,
all with successful transport status. These recorded RPC costs do not
explain a many-second stall; no peer-memory caching or synthetic
network replies were added.

A private console control confirms the original QNX shell enables Emacs
line editing. Disabling it on the RCC console, without changing service
priorities or firmware, allows one paired control to complete both native
ping directions and proceed to uploading MMX HMI runtime scripts. A repeat
with both consoles configured this way still times out during the RCC
return ping. Combining line-mode consoles with experimental EFR/RX
geometry receives the first RCC return-ping reply but does not complete
the second reply within the bound. This is not yet a reproducible startup
fix. Disabling shell editing alone also exposes the terminal's canonical
line-length limit: a longer observer command executes with its completion
token truncated and terminal bells in place of the excess characters.
A separate private control disables canonical input and terminal echo,
then verifies a 320-character assignment and its original shell exit
status. This permits long RCC commands without that truncation, but does
not establish a paired startup speedup. The early MMX image has no usable
`stty`; its corresponding terminal experiment can only run after stage two.

The 120-second HMI-input acceptance bound remains unchanged. A separately
labelled 300-second diagnostic completes genuine bidirectional ping and
the original Java HMI display wait, then is rejected after about 252 host
seconds by the original M4 IPC watchdog at tick 61616. Display connection
to RCC and native input remain unverified. The longer diagnostic is not
a pass of the shorter acceptance test, and no watchdog deadline or
service priority was changed.

Later diagnostic thread captures show the original IPC_APP responder
still unnamed and READY at priority 1, whereas isolated working controls
initialize it as IPC_CYC. The native load monitor also reports 100% A15
load. Pacing the ignition fixture against RCC guest time does not prevent
the IPC-watchdog reset. Returning to RCC instruction shift 0 leaves the
same responder READY and does not complete HMI input within a separate
300-second diagnostic; that shorter native-time capture is not evidence
of watchdog stability. The blocked responder initialization remains an
open issue; no firmware priority workaround was applied.

An exact-code-checked execution trace narrows this further: with RCC shift
2, the original responder enters its priority-lowering call but does not
reach the caller afterward before the native IPC-watchdog reset. A native
register capture places thread 5 READY at the return from that syscall,
before naming the thread or opening its socket. Virtual addresses alone
are not adequate trace identities here: unrelated QNX executables reuse
them, so the private tracer checks the original executable bytes as well.

A separate, explicit shift -2 instruction-budget control reaches the
caller's next instruction, completes the native naming call, and returns
a socket handle from the original socket-open call. No native priority,
counter frequency, or watchdog deadline is changed; firmware-free tests
also verify the counter rate, timer expiry, and interrupt delivery at that
pacing. This supports timing-induced starvation, not a proven socket
deadlock. It is not a usable-startup fix: the paired control still exceeds
the 300-host-second diagnostic bound, with M4 UART progress only through
tick 5222. That short native interval cannot establish watchdog stability.
The experimental pacing is not promoted to a default.

Subsequent native CPU-time samples identify substantial kernel and original
service work, with no idle-thread growth over the measured interval.
An interrupt capture records 64,315 architectural timer acknowledgements
over roughly 61.8 native seconds, not a gross interrupt storm. The remaining
experiment therefore changes the distribution of the instruction budget
between heterogeneous CPUs, rather than firmware priorities or timer rates.

The local, default-off `TCG_RR_FIRST_CPU_WEIGHT` experiment accepts an
integer from 1 through 16 and requires icount. It weights the first CPU's
share of the aggregate round-robin instruction budget; the other CPUs retain
unit weight. An unset option preserves the existing distribution. This is
not a cycle-accurate model of the hardware's clock ratio. Firmware-free tests
verify increased A15 progress with continued M4 execution, unchanged
architectural counter/timer behavior, and rejection of invalid options.
The private paired control applies weight 4 only to RCC, leaving MMX unchanged.

The first weighted paired boot, with RCC shift 0 and the explicit UART and
console experiments, completes both native ping directions, the original
Java display wait, and the original RCC display connection. It also verifies
reversible native RSTP touch with actual rendered content changes: screen
100221 to 262 and back, first visible changes after approximately 2.31 and
1.45 host seconds respectively. The original IPC initializer completes its
priority change, naming and socket opening; the original M4 accepts
challenge/reply pairs 1/2 through 13/14. These are native replies, not
injected watchdog responses.

This is a rendering/input breakthrough, not sustained health acceptance.
The run finishes after approximately 255 host seconds, exceeding the normal
120-second startup bound, and has insufficient native-time coverage to
establish watchdog endurance. The experiment remains opt-in. A separate
bounded endurance diagnostic requires repeated visual/input checks and
further original IPC renewals after at least 90 native seconds since boot
and 60 native seconds after control readiness. It cannot turn a slow startup
into a pass of the shorter acceptance test, and does not validate audio/DSP
or full HMI readiness.

The repeat completes the same reversible visual/input check, with first
changes after approximately 2.30 and 1.18 host seconds. It continues past
the earlier IPC failure window with 63 accepted original renewal samples
and roughly 74.4 seconds on the RCC native counter. It then fails explicitly
on the original `SYS_LINK` DSP-watchdog reset at timestamp 74.888, before the
90-native-second target or second input check. No DSP execution backend was
enabled in either weighted run. This confirms repeatable initial input and
longer IPC progress, but is a failed endurance control, not a stability pass;
the next comparison enables the existing real native DSP backend rather than
suppressing that watchdog.

That comparison again verifies reversible native visual/input changes.
The original DSP executable reaches 730.08 million backend cycles without
a backend fault or an observed execution reset, but the original
`SYS_LINK` DSP watchdog still resets at timestamp 74.174. The final RCC
counter sample is approximately 73.7 native seconds, with 62 accepted
original M4 IPC renewal samples. DSP-command handle errors appear earlier
in the original RCC log. DSP instruction execution alone therefore does not
restore the host/DSP service connection; tracing that connection and handle
acquisition is the next target. Neither endurance control passes, and no
native watchdog or health failure is excluded from the result.

Read-only, exact-code-checked tracing subsequently confirms that original
`SYS_LINK` IPC startup succeeds and its local receive queue is created,
but opening `dspapp_inmsgq` repeatedly returns -5 through
`NameServer_getUInt32`. The original `MessageQ_open` implementation stores
the invalid destination ID `0xffff`; later command sends encounter that
same invalid ID. The subsequent `appe_inmsgq0` open is not reached in these
captures. This is failure to obtain the DSP queue initially, not a queue
handle shown to be working and then lost.

The private native DSP tracer has positive controls at the original entry
and idle-callback dispatcher. These execute while the traced DSP queue-setup
code is not reached during the bounded input check. This narrows the next
investigation to DSP application initialization before queue publication;
it does not by itself identify a specific peripheral as the cause.
The original DSP resource trace reports rpmsg service registration, which
is not publication of the application MessageQ name.

A subsequent unsaturated startup trace reaches the original system-setup
completion and the McASP-output setup stage, including its initializer at
`0x9506ef00`, but does not show that initializer completing before the
bounded input check ends. Application queue setup is still not reached.
This identifies the next initialization path to trace, not yet a proven
serial-clock or reset-register defect. A fetched continuation address in
the DSP's branch-delay interval is not evidence that the callee returned.
The narrower initializer trace reaches the stream-open call at
`0x9506f174`, targeting `0x950db9c0` with the original `/mcasp1` name,
without reaching the later initializer instructions. This further narrows
the driver path; it still does not establish which nested operation blocks.
That diagnostic repeat fails its native-input check with
`Missing original diagnosis response`, so it is not another input or
stability pass.

Further read-only tracing identifies the actual stream driver callback at
`0x95066f20` and its McASP2 high-clock reset wait at `0x950cd2e0`.
The original code requests `0x200`, reads zero back, and enters an OS sleep
before polling again. Timer5 is routed through DSP event 67 to INT14,
but the original timer writes enable overflow interrupts and start
auto-reload with both counter and reload equal to zero. At its selected
20 MHz input, the first overflow is approximately 214.75 native seconds
away, not a millisecond scheduler tick. This is a separate initialization
lead: neither a shorter timer reload nor clock-reset completion is injected.
Subsequent successful input repeats still do not establish DSP watchdog
endurance.

The zero reload was reproduced outside QEMU using the unchanged original
DSP unsigned-64-bit division routine: 19,200,000 divided by 1000 returned
zero rather than 19,200. Local backend debugging identified two instruction
defects: reversed `.S` subtraction read the wrong operand fields, and the
C66x unconditional doubleword `OR` updated only the low destination word.
With both corrected in the separate private candidate, the original
division returns 19,200 and native startup writes Timer5 reload
`0xffffb500` itself. No timer period or firmware instruction is patched.
The corrected timer lets the original McASP reset wait advance through
its timeout path, reaching the original `bsp_mcasp.c` line 4530 assertion
and DSP exit loop. Thus the missing McASP clock/reset completion remains
a real next boundary; correct arithmetic alone does not publish the DSP
application queue or establish watchdog health.

An unsaturated, all-ARM-core bus trace finds no McASP2 clock enable in
QNX/IPU startup; the DSP only changes its clock-source selector. Local
inspection of the original IPL explains this: its clock setup explicitly
selects MLBP_CLK and enables McASP1/2/3/6/8 before QNX startup.
The experimental direct-start handoff now preserves those settings and
the PRCM model accepts valid module enable/disable writes. A native repeat
confirms McASP2 `0x0d000002`, with the firmware-generated Timer5 reload
unchanged. The DSP still reaches the original reset-timeout assertion:
MediaLB also fails its original lock poll, and no external MLBP clock or
frame source is modeled by default. These are distinct from PRCM module enablement;
neither lock nor serial reset readiness is fabricated.

The MLBP-to-McASP high-clock source divider (`CM_CLKSEL_MLBP_MCASP`,
`0x4ae06130`) retains the documented divide-by-1/2/4/8/16 selections;
reserved encodings and incorrect access widths are rejected. This
configuration register does not create an input clock. The final native
McASP2 configuration clears HCLKXM, bypassing its internal AUXCLK divider.
Here "external" is relative to the McASP IP: DRA7 integration routes
that input from PRCM's MCASP2_AHCLKX, whose selected source is MLBP_CLK,
not necessarily from an externally driven McASP package pin. See
SPRUHZ6L section 24.6.4.2.1 and table 24-421.
A separate native trace confirms that MOST releases INIC reset on
GPIO8 pin 19 before enabling its MediaLB interface, but lock still fails.
The RCC I2C start trace (`-trace enable=dra7_i2c_start`) records attempted
transfers even when no target acknowledges. In a paired boot traced through
the DSP reset, the firmware did not address the OS81110's factory-default
7-bit address (`0x20`). It reached the board EEPROM at `0x50` and received
NACKs at other addresses. This does not rule out an INIC with a custom
address, but the trace does not establish an I2C configuration exchange.
Static inspection of the original MOST executable also puts its INIC I2C
open calls in the firmware and configuration programming routines, after
switching the INIC to boot mode. Its runtime NetServices control receive
path instead reads the MediaLB ping-pong buffers and passes the payload to
`PmsRx`. Emulating an I2C programming endpoint alone would not satisfy
that runtime path.

The public OS81110 hardware reference (Microchip DS60001289B, sections 7
and 12.1) distinguishes MediaLB operation from MOST network lock: local
INIC control messages remain possible with the network PLL unlocked.
MediaLB power-up availability depends on the INIC's persistent port/pin
configuration; its factory default is 3-pin at 512 times the frame rate,
not the 6-pin configuration requested by this RCC firmware. The original
P2865 update package specifically supplies OS81110 V01.02.05 firmware and
a separate customer-configuration image, rather than only naming that
family in generic support strings. Its packaged customer configuration
differs from the configuration embedded in the original MOST executable;
the [vendor IPF parser][inic-ipf] identifies identical 16-byte envelopes
but ten differing bytes in the 128-byte payloads. The parser does not
decode the port/pin settings, so this comparison does not establish which
configuration the board uses at cold boot. Factory defaults must
not be assumed to describe this board. A future external clock/MediaLB
model must establish those settings and keep clock presence, frame synchronization,
MOST network lock, and control-message transport distinct.

[inic-ipf]: https://github.com/MicrochipTech/inic-programming-library/blob/3da2d217db13cb448eb9cbe13114cdd5b76f5f55/ipl/src/ipf.c

For local clock-path experiments only,
`-machine experimental-power-clocks=on,experimental-mlb-clock-peer=on`
provides a nominal 98.304 MHz MediaLB clock while GPIO8 pin 19 releases
INIC reset. This is an explicitly selected 48 kHz clock-only peer, not a
decoded OS81110 customer configuration. PRCM source selection, module mode,
the shared high-clock divider and McASP bit-clock configuration determine
whether a serial clock reaches a requested reset transition. High-clock,
bit-clock and serializer reset bits synchronize after a serial-clock
interval. Transmit serializer release flushes its buffer and raises
per-serializer XRDY and aggregate XDATA for active transmitters. With
XBUSEL selecting CFG, buffer writes retain data and clear readiness
without entering the FIFO. XDATA supports W1C and its enabled interrupt routes through the IRQ
crossbar. Transmit state-machine release transfers each preloaded XBUF
into its shift register and makes the buffer ready for the next word.
An empty buffer raises XUNDRN and derived XERR, with W1C and enabled
interrupt routing. An underrun mutes the modeled shifter until the
transmit state machine is reset.
The DATA-port apertures accept aligned word writes with XBUSEL selecting
DATA and WFIFO enabled; all offsets within an aperture alias the same
FIFO port. With serializer DMA requests enabled, a complete
WNUMDMA group moves from the FIFO to active serializer buffers in index
order. Partial groups wait without consuming data. This service currently
requires WNUMDMA to equal the active transmitter count; other counts are
logged as unsupported.
Internal TDM frame generation supports 2..32 slots and 8..32-bit slot
widths in four-bit increments. Slot cadence is derived from the actual
selected serial clock, retaining fractional-nanosecond phase across slots.
Only active TXTDM slots transfer another word into each shifter, refill
serializer buffers and permit further DMA requests. TXTDMSLOT reports
the current slot. Overdue transmit instances are serviced in deadline order,
and a slot-triggered DMA request is scheduled relative to that slot rather
than the late host callback. Clock loss cancels pending serial service; reset clears
the timer. This is word-level serial timing, not an audio output sink.
External frame input, receive state-machine operation, DIT and burst
timing remain unsupported; their reset requests are not acknowledged as
implemented behavior.
The experimental DSP EDMA path can fill WFIFO through the DATA aperture.
Programmable DSP DMA selectors and global or access-enabled shadow-region
channel enables gate transfers. The supported subset is AB-synchronized
frames with ACNT=4, BCNT=WNUMEVT (1..64), signed source/destination BIDX
and CIDX, and linked PaRAM descriptors. Non-static descriptors support
multiple frames; static descriptors remain limited to CCNT=1. Normal and
early final or intermediate completion can set shared EDMA pending bits and
pulse the global and shadow interrupt outputs. For early notification, the
model snapshots one request per McASP, updates PaRAM and signals completion
at submission, then reads and delivers the frame on a later timer step.
Chaining remains unsupported. Transfers wait for enough FIFO space and
preserve actual source words. With the DSP backend present, source reads use
MMU1 when enabled by
DSP_SYS_MMU_CONFIG bit 4, not the CPU's MMU0. Translated sources must resolve
to RAM; unsupported descriptors and source faults leave the FIFO unchanged,
latch a missed event, and log the failure. Reprogramming the descriptor permits
retry. A fault after early notification is logged and blocks that DMA path;
the transfer-controller error registers are not modeled. DMA servicing is
deferred in 1 ns steps, not calibrated bus timing or a general TPTC queue.
This is not general EDMA emulation.
In a paired original-firmware run with the deadline ordering change, the
audio-thread endurance check reached 300.13 RCC guest seconds with all required
threads present. Across 543 DSP samples through 299.98 guest seconds, McASP2
transmit status remained zero, with no observed DSP reset, exit or backend
failure; no McASP2 underrun was traced. A reversible native HMI touch round trip
also passed during the run, but full HMI readiness was not established. All
543 snapshots of the first four McASP2 transmit buffers were zero. Those
infrequent snapshots do not establish that every transmitted word was zero,
and no known active audio source was supplied. These observations do not
demonstrate audible output.
The same run logged 71 original M4 CAN PDU timeout records for distinct
monitor entries: 69 before M4 tick 6000, followed by entries 68 and 73 at
tick 30108 and counter 3000. These are separate from the idle and thread
watchdog signatures checked above. The entry numbers are indexes into the original
firmware's timeout table, not CAN identifiers. A separate read-only capture
of the initialized table maps these entries to monitored PDU handles 32 and
21, respectively. Original receive tables route standard CAN ID `0x476`
(eight bytes) to COM PDU 32 and `0x473` (four bytes) to COM PDU 21. This
identifies the configured receive routes, not valid payloads or proof that
every other possible route is absent. Both COM entries select the original
receive callback that marks the matching timeout entry and forwards the
message; this does not establish that arbitrary message data is safe or
correct. The original driver's exact receive-object configuration assigns
both IDs to driver controller 0, whose register base is `0x48480000`. That
is DCAN2, wired to `canbus1` in this model; the paired diagnostic's `can2`
peer on that bus was ACK-only. This static assignment does not establish
valid payloads or rule out other routes. In the captured timeout table both
entries have notification selector `0x02`: on timeout the original firmware
constructs and dispatches a notification containing the PDU handle and timeout
state, in addition to logging the timeout. The original PDU 32 signal
consumer returns failure without reading its signals while that entry is
timed out. With that timeout check satisfied, the same consumer also reads
two signals from PDU 33, which the receive table maps to six-byte CAN `0x477`
on `canbus1`. Isolated execution with controlled COM buffer data showed that
the consumer ignores the PDU 33 signal-read failure status and still copies
buffered data when PDU 33 is inactive. This identifies a dependency, not valid
vehicle values or proof of a particular runtime failure.
All three entries select the same receive callback, which marks receipt and
forwards the PDU before returning acceptance. Isolated execution of the
original COM path accepted zero and every individual payload-bit pattern for
each entry (147 cases total), copied the data and marked receipt. The
forwarding and subsequent processing calls were intercepted, so this is not
proof that those payloads are valid downstream or representative of a car.
Isolated execution of the original firmware's receive marker and
timeout scan with captured table state confirmed that receipt of PDU 32 or
21 clears its timeout and dispatches a recovery notification. The downstream
meaning of that notification and the data values remain unverified. The
diagnostic vehicle peer supplied
only the ignition frame, while the other CAN peer acknowledged transmissions
without supplying a vehicle profile. These timeouts are distinct from the M4
idle and application watchdog failures; the missing vehicle messages and
their payloads remain unverified.
For the newer 300-second run, static analysis found CAN-to-COM routes for
all 71 timed-out entries: 68 direct and three through a multiplexer. Twelve
match exact receive objects: five on `canbus0` and seven on `canbus1`. For
the remaining 59,
the original software receive filter's descending, first-match scan maps
53 to shared objects for controller 1 (`canbus0`) and six to shared objects
for controller 0 (`canbus1`). The scan analysis was checked against 438
executions of the original firmware filter, covering all mapped identifiers
and additional nonmatching and extended identifiers. These are software-filter
candidates. A DCAN qtest using one firmware filter profile verifies reception
of all 2,048 standard identifiers on both emulated controllers, and checks the
exact `0x476` and `0x473` objects. It does not establish which filter profile
the running firmware selected or prove end-to-end delivery to COM.
The three multiplexed timeout entries receive eight-byte standard CAN `0x6b4`:
the original handler selects PDU 217, 218 or 219 from the low two bits of
the first byte for values 0, 1 or 2, respectively. Isolated execution of
the original handler verifies all 256 first-byte values, copying all eight
bytes unchanged for selections 0–2 and selecting none for value 3.
The parent route is a `canbus0` software-filter candidate. A public
[VW MLB CAN database](https://github.com/commaai/opendbc/blob/c55bd39ea2cd72cf60d7a746c56ecf67f446dd8a/opendbc/dbc/vw_mlb.dbc)
independently describes `0x6b4` as a multiplexed VIN message with the same
length and two-bit selector; the original firmware also defines byte-wide
signals at offsets 1 through 7 for each of the three child PDUs. This supports
the identification but does not establish that the database matches this
particular car, nor supply its VIN or other vehicle-specific values. Comparing
all 71 timeout entries against that database found 13 matching identifier and
length pairs (including the three `0x6b4` selectors), four identifiers with
different lengths and 54 identifiers absent. The relevant `canbus1` IDs
`0x473`, `0x476` and `0x477` are absent. An identifier and length match alone
does not establish signal compatibility or prove this is the same bus.
These
mappings alone do not establish vehicle signal meanings, timing, counters
or valid data.
The same run captured 22,511 RCC transmissions on `canbus0` and 60,294 on
`canbus1`; none used the corresponding mapped timeout IDs on either bus.
Those are outgoing RCC frames, not a capture of the missing vehicle traffic.
Its ignition-only fixture sent 57,562 frames at a host-clock interval of
0.1 seconds during the 300.455-second RCC guest-time observation, roughly
192 frames per guest second on average. That rate is not a verified vehicle
transmission profile. A guest-clock-paced ignition diagnostic was tested
separately, but it does not supply the other missing vehicle messages. The
private paired launcher now selects that guest-clock pacing: a short,
deliberately stopped paired check sent 36 ignition frames over 120,166 RCC
counter ticks (about 3.667 guest seconds). The second peer remained ACK-only.
This confirms launcher wiring, not a verified vehicle period or watchdog
endurance. The private supervisor also treats an early clean exit of a CAN or
SubCPU peer as a failure while the paired session is active, rather than
continuing without that peer. Recorded normal session shutdown remains allowed.
Seven focused lifecycle tests passed, including a clean peer exit, and a
separate paired check confirmed that terminating the active CAN peer stops and
reaps the owned guests. That deliberately interrupted check is not an
endurance run.

A fresh paired run with guest-clock ignition pacing completed its bounded
audio-thread check at 300.00 RCC guest seconds, taking about 5,536 host
seconds. The fixture sent 2,920 ignition frames (rather than 57,562 with the
old host-paced fixture); all required sampled audio threads were present and
the recorded M4 idle-watchdog, RCC SIGWD and thread-watchdog error signatures
were absent. Across 543 DSP samples, none reported `failed`,
`reset_after_execution` or `firmware_exit`, and McASP2 TX status was zero
in every sample. All five helpers and the owner exited zero. The same run still
logged 71 distinct CAN PDU timeouts, including the late entries 68 and 73.
Neither this bounded check nor the smaller fixture rate establishes valid
vehicle traffic, continuous watchdog health, audible audio or full HMI
readiness.
The original MMX image contains touchscreen WAV assets and a QNX `wave`
utility. In a separate paired run, direct playback of an original touchscreen
WAV failed with `device open: No such file or directory`; no `/dev/snd` was
present on either guest. In another paired run, the original MMX early-driver
script's `io-audio` command initially failed to find its Tegra driver; adding
the existing `/armle/lib/dll` directory to its library path loaded the driver.
The driver then faulted in `apbdma_init` on its first write of `0x80000000` to
the then-unimplemented Tegra APB DMA global register at `0x60020000`. That
global enable bit now has readback, APB DMA reset and machine-reset behavior;
the interrupt mask supports 32 channel bits and write-only set/clear aliases.
The Tegra K1 reference lists the mask readback reset value as unspecified;
this model initializes it to zero. Channel configuration registers and
receive-channel arming were added later; interrupt generation and sample
transfers remain unimplemented.
After the mask clear at `0x60020024` was handled, a separate original-driver
run advanced to an unsupported zero write at `0x70300000`, the first AHUB
APBIF channel control register, and faulted. It did not create `/dev/snd`.
Disabled channel control and audio CIF registers 0 through 9 retain
configuration and reset with APBIF. Channel clear accepts TX/RX soft resets
while the channel is disabled; the reset bits self-clear without altering
channel or CIF configuration. Later work also permits enable-state readback
and active soft resets of empty channels; neither provides FIFO transport
or DMA requests.
A subsequent original-driver run advanced to an unsupported zero write to
the APBIF channel-clear register at `0x70300004`, then faulted; `/dev/snd`
was still absent. With zero writes and CIF configuration modeled, another
run reached a nonzero channel soft reset and faulted there; `/dev/snd` was
still absent. A repeat with reset logging identified the operation as an RX
soft reset of channel 0: the original driver wrote `0x40000000` to
`0x70300004`, faulted, and did not create `/dev/snd`. The original driver's RX
reset routine polls for that bit to clear and restores the saved channel and
RX CIF configuration. The disabled-channel soft reset now covers that
empty-FIFO case; it does not establish progress beyond the reset, and FIFO
depth and active transfer behavior still need to be established.
In a subsequent paired original-driver check, the APBIF reset completed and
the driver next faulted in `i2s_clear_registers` on a zero write to
`0x70301000`. The Tegra I2S0-4 register configuration now includes the
documented reset values, disabled-channel control, timing, slot and CIF
configuration, flow-control status and counters while disabled, and
peripheral/machine reset. A second paired driver check passed the initial I2S
configuration but faulted on a zero write to I2S0 `FLOW_STATUS` at
`0x70301024`; the disabled-channel status control now handles that write.
The next original-driver check reached `apbif_unmask_i2s_under_over` and
faulted reading APBIF I2S interrupt mask `0x703000b0`. Its documented
`0x7fff03ff` reset value, writable mask and APBIF reset behavior are now
modeled; this is mask configuration, not interrupt generation.
With that mask available, the original driver reached `i2s_enable_rx` and
attempted to enable the I2S0 receiver. That first attempt failed explicitly.
The I2S receiver enable and corresponding APBIF I2S RX-enabled live-status
bits are now modeled from receiver control state (and cleared on reset).
Enabling a receiver is not proof of an incoming signal: there is no external
audio input, and no samples are synthesized. In the next paired run, the
original driver passed its I2S0 RX-enabled wait at APBIF `0x7030008c` bit 11
but faulted when it tried to enable I2S0 TX. The matching I2S TX control and
live-status bits are now modeled as enable state as well, without synthesizing
output samples. A further paired run reached the I2S0/2/4 RX and TX enable
steps before the driver faulted on the first ADX clear-register write at
`0x70303800`. `/dev/snd` was still absent, so this is not audio readiness.
ADX0 disabled-channel configuration and its addressed audio RAM were then
modeled. The original driver passed ADX0 initialization and next faulted on
the first ADX1 clear-register write at `0x70303900`. ADX1 now has separate
registers and audio RAM, with reset and readback covered by qtest. The next
paired check passed ADX1 initialization and faulted at the first AMX0
clear-register write (`0x70303000`). Both AMX register banks now use the
shared addressed-RAM implementation and distinct AMX control/CIF reset
values. Neither the AMX nor ADX model routes audio samples; their enable
controls are now retained but do not move samples. Driver progress after the
AMX addition was checked in a paired run: the driver passed both AMX banks
and faulted at AFC0 `0x70307000`, in `afc_clear_registers`, on a
`0x80000000` control write. The original AFC routine also polls bit 1 for
soft-reset completion and programs discrete configuration registers through
`+0x50`. AFC0 now retains those configuration writes and self-clears bit 1;
attempting to enable its transfer still fails explicitly. This is not an
AFC sample-flow implementation. The next paired run passed AFC0 and faulted
at AFC3 `0x70307300` on the same initial control write. The six AFC register
banks now have independent configuration/readback and reset behavior; driver
progress was checked after that extension. The original driver passed AFC
initialization and faulted at the first DAM0 write (`0x70302000`) inside
`dam_clear_registers`. DAM0-2 now retain the disabled configuration observed
in the original driver, including per-input/output CIF direction and machine
reset state. Actual DAM sample mixing remains unsupported; a paired
driver run passed DAM configuration and faulted on the first read of APBIF
DAM0 live status (`0x70300090`). APBIF DAM0-2 live status now reflects the
corresponding DAM input/output enable bits and empty FIFOs; it does not
claim sample availability or implement mixing.
The next original-driver run passed the live-status read and attempted to
program DAM0 filter coefficients at `0x703020fc`. DAM0-2 now retain 64
coefficient words each with addressed write/read and auto-increment behavior.
This only models coefficient storage; it does not perform filtering. Another
paired run passed coefficient programming and faulted on the disabled DAM0
conversion-configuration write at `0x703020f4`. DAM0-2 now retain the observed
`+0xf0` and `+0xf4` configuration registers without processing samples.
The next original-driver run reached DAM0 input enable, then stopped at its
output/mixing enable. The DAM output now accepts its enable control and reports
that state independently of FIFO availability, as the I2S controls already
do. Its FIFO remains empty because the input has no audio source; this is
not a working mixer or audible-audio solution.
The next original-driver run enabled DAM0 and DAM1, then faulted at
`0x70302400`. The Tegra124 device tree identifies DAM0-2 at
`0x70302000`, `0x70302200`, and `0x70302400`, respectively; the previous
`0x100` spacing was wrong. The three instances now have independent
`0x200`-spaced register and coefficient-RAM banks.
With that map fixed, the original driver configured all three DAMs and
reached AXBAR receive-port routing at `0x70300800`. The two AXBAR route
banks now retain the original driver's 41 receive-port source selections;
route readback alone does not move samples through the AHUB.
The next original-driver run passed AXBAR route setup and faulted at APB DMA
channel 10 AHB memory pointer `0x60021290`. APB DMA now retains separate
32-channel configuration registers at `0x40` intervals; channel status stays
idle and an actual transfer start still fails explicitly. Configuration
readback does not establish FIFO requests, interrupts, or sample delivery.
The next original-driver run configured channel 10 and stopped on its
actual transfer-enable write. The original process then terminated with
SIGBUS; `/dev/snd` was still absent. The DMA engine and APBIF FIFOs must
be connected before treating this as working playback.
The original channel-10 start requests APBIF channel-5 RX FIFO at
`0x70300230`, writing into guest memory, with count `0x5fc`. An APBIF
receive DMA channel can now be armed and stopped with busy status, but in
the absence of incoming samples it never copies data or reports completion.
Memory-to-FIFO DMA and actual output remain explicitly unsupported.
The next original-driver run armed channel 10 and stopped at APBIF receive
enable. APBIF TX/RX controls now retain enable state without claiming data
in the empty FIFO; no FIFO-to-memory transfer or audio input is implemented.
The next original-driver run enabled APBIF channel 5 RX and reached ADX0
output-channel enable. AMX input and ADX output controls now retain enabled
state independently of sample transport; neither routes or emits PCM yet.
The next original-driver run enabled ADX0, AMX0 and APBIF channel 1 TX,
then faulted during an active TX FIFO soft reset. The original driver
polls for reset completion and restores the channel configuration. Because
no APBIF FIFO storage exists yet, the reset now self-clears without changing
the enabled control or claiming that any samples were flushed.
The next original-driver run passed that reset and faulted starting APB DMA
channel 3, targeting APBIF channel 1 TX FIFO at `0x7030002c`.
Memory-to-FIFO DMA and subsequent AHUB sample routing are still missing;
this run did not create `/dev/snd`.
APB DMA playback now validates the guest RAM source, global/channel enable,
APBIF TX enable and transfer count, then reads a real 32-bit word from guest
memory into an APBIF TX holding slot. A TX FIFO read consumes that word and
stages the next word from the validated transfer range (`WCOUNT + 4` bytes)
while the DMA channel remains enabled. Stopping DMA cancels further staging
without erasing a word already in the FIFO; an active TX reset discards both
pending data and transfer progress. After stopping and rearming the channel,
a new transfer requested while the one-word slot is occupied waits for the
old word to be consumed; stopping that transfer cancels the queued request
without erasing the old word.
Channel busy status reports a transfer still waiting to stage data, not a
completed word held in the FIFO; an armed receive channel without samples
is idle. No clocked FIFO draining, AHUB sample routing or output sink exists,
so this is not working PCM playback. When DMA stages the final TX word in
the holding slot,
the channel reports end-of-count (status bit 30), even before that word is
read. It asserts its Tegra124 per-channel IRQ only when interrupt enable and
the global channel mask permit it, and clears that status/IRQ on a
write-one-to-clear.
An APBIF reset discards the held word but does not acknowledge the independent
DMA completion status. This models completion of a *staged* transfer rather
than autonomous playback: the original driver has no clocked FIFO consumer
in this machine.
In an earlier bounded paired original-firmware run, `io-audio` stayed alive
and created `/dev/snd`, including the `MPL1 -> pcmC0D0p` playback node.
That confirms device initialization, not sustained DMA, routed PCM, or audible
output. In a separate bounded repeat, the original
`/eso/audio/Wavefiles/system/All/DMB_Warntone.wav` was submitted to the
guest `wave` utility after `/dev/snd` appeared. The synchronous command did
not complete before the control timeout, and the paired audio helper stopped
that run. A separate nonblocking retry confirmed the utility opened its
48-kHz mono, signed 16-bit playback stream, then remained waiting in
`select` until interrupted. The hardware trace showed only the earlier
channel-3 staging event; no later FIFO consumption, sustained PCM or audible
output was observed. That bounded retry was shut down after inspection,
not run as an audio endurance test. No serial audio transport or clocked
sink is modeled.
After the completion/IRQ change, a bounded paired repeat still initialized
the original `io-audio` daemon and exposed `/dev/snd/MPL1`; its trace still
only staged the initial channel-3 TX word. This checks that driver startup
did not regress, not that any completion IRQ was triggered by native PCM.
The completion point is now the final *DMA write into* the modeled TX slot,
not the later FIFO read: a one-word transfer completes before any consumer
reads it. Channel busy status tracks unstaged words or a deferred request
rather than an already completed word held in the slot. The original warning
WAV was retried after this correction: `io-audio` again exposed
`/dev/snd/MPL1`, but the guest `wave` process remained waiting and the
hardware trace recorded no additional channel-3 staging beyond initialization.
This did not establish working playback.
With first-word logging enabled, another bounded paired repeat observed the
original driver stage `0x00000007` from guest RAM on channel 3. Starting the
original warning WAV did not cause another staging event over the observation
interval. A nonzero initialization word does not establish that the WAV's
samples reached the FIFO, much less an audio sink.
The original Tegra audio driver also reads APBIF channel status at channel
offset `0x08`: its TX-ready check compares the status high-byte free-word
count with the configured threshold plus one, and its TX-busy helper reads
status bit 1 (the public AHUB header names this bit TX_TRIG). The modeled
one-word TX holding slot now reports one free word
when empty and busy with zero free words when occupied. This is status for
the current bounded model, not an assertion about the real FIFO's depth; it
does not clock the slot, route samples, or produce sound.
The APB DMA byte-status register at channel offset `0x08` reports the number
of bytes staged by the current modeled TX transfer; the original driver's
position function reads that register. The separate word-transfer register
at offset `0x24` reports the remaining count in the `0xfffc` field, as used
by Linux on Tegra controllers with a separate word-count register. Both are
read-only. Earlier treatment of the count as part of channel status at
offset `0x04` was incorrect for that controller.
The modeled TX staging also honors the DMA channel pause bit at offset
`0x0c`: an already-held word can be consumed while paused, but no additional
word is staged until resume. A transfer armed while paused similarly waits.
A bounded paired run with both status changes again created `/dev/snd/MPL1`
from the original `io-audio` driver. The guest `wave` process opened the
original warning WAV and `/dev/snd/`, and remained blocked; the hardware
trace still recorded only the initialization DMA word `0x00000007`, with
no subsequent channel-3 staging. The WAV process was stopped and the paired
guests shut down explicitly. The bounded audio observer exited with status 1
on that deliberate shutdown, so this was not an audio-endurance pass.
Neither status readback nor DMA progress fields alone clock the TX FIFO.
The modeled TX DMA also stops staging when the global DMA controller or its
APBIF TX channel is disabled, and resumes once both are enabled. A word
already in the modeled slot remains available independently of DMA staging.
Starting a TX channel before either enable is now retained as a deferred
request rather than rejected; it stages only after both enables are set,
and stopping the DMA cancels the request without producing completion.
The modeled slot also remains owned by a DMA channel with unstaged words
when a pause or disabled gate leaves the slot empty. Another channel cannot
replace that pending transfer, but may be armed after the first DMA transfer
ends even if its final word remains in the slot. The next transfer waits
until that word is consumed, or can be cancelled while waiting.
Reprogramming the APB pointer while a TX transfer is pending no longer
redirects its status, pause/resume or cancellation to the new FIFO. The
pending transfer stays associated with the FIFO selected at start; the new
register value is retained for a later start. This is not an implementation
of continuous-mode reload or ping-pong DMA.
A paired run with that correction reached live control and exposed MPL1
using the original driver. The warning-tone process remained in SIGWAITINFO;
the trace again showed only initial MPL and SAD TX words and receive DMA
armed without input. The tone was stopped and shutdown requested. The
interrupted audio observer exited with an error, so the run is neither a
playback nor an endurance pass.
After the subsequent TX ownership handoff correction, a separate guest-paced
watchdog run completed at 300.541 RCC guest seconds with all required
sampled audio threads present and no checked fatal watchdog signatures.
All 592 DSP samples reported no failure, reset-after-execution or firmware
exit, and sampled McASP2 TX status was zero. The owner and helpers exited
successfully. The run still logged 71 distinct CAN PDU timeouts, including
indexes 68 and 73; it did not test original-driver WAV playback, audible
output, continuous watchdog health or full HMI readiness.
The watchdog checker also recognizes the QNX `sloginfo` timestamp and
severity prefix before its supported RCC failure records. This prevents
such a prefix from hiding a matching error in a final slog capture; it does
not establish that every watchdog failure is emitted there. The saved
endurance logs were rechecked with the extended parser.
With that enable-order change, another bounded paired-firmware run started
the original audio driver and exposed MPL1. The original warning-tone
process remained in SIGWAITINFO, and the trace again showed only the initial
channel-1 MPL zero and channel-3 SAD word while channel-10 receive was armed
without input. The test tone was stopped and shutdown requested. The CAN
replay helper then reported a QMP disconnect during shutdown, so the launcher
exited with an error; this run is neither a playback nor an endurance pass.
The private guest-clock replay helper now recognizes that disconnect only
after a recorded requested shutdown, while unexpected disconnects still fail.
In a subsequent shutdown check the CAN helper exited normally via its CAN
socket-close path; the QMP-disconnect race itself was covered by focused
tests, not reproduced in that check. The audio observer reported an
incomplete capture after the deliberately early shutdown, so that launcher
also exited with an error and is not an endurance pass.
After the pending-DMA ownership correction, a fresh paired run failed its
original HMI display-management wait before live control was available. Its
captured HMI log recorded bundle-start exceptions, including an
SMInterpreter activator failure, and no display-management success line.
The owner shut down both guests; the run did not reach an audio playback
check. The log does not establish that the DMA correction caused the HMI
failure. A fresh repeat reached live control, initialized the original audio
driver and exposed MPL1, but the warning tone remained in SIGWAITINFO with
only the initial MPL and SAD TX words and receive DMA armed without input.
The tone was stopped and shutdown requested; the interrupted audio observer
reported an incomplete capture. This repeat is not a playback or endurance
pass, and does not resolve the preceding HMI startup failure.
The original audio configuration associates MPL1 with eight-channel, 32-bit,
48-kHz playback, and APBIF channel 0 with the MPL TX path feeding the first
AMX input. APBIF channel 1 is the separate SAD TX path, so the previously
observed channel-3 word is not an MPL1 sample. The configuration associates
APBIF channel 5 RX with synchronization. In a bounded run with DMA byte
position support, the original driver initialized `/dev/snd/MPL1`, and the
WAV process opened the file and audio service but remained blocked. The log
contained an initial zero word from DMA channel 1 to APBIF channel 0 as well
as the earlier SAD word; neither proves WAV samples reached an output.
The channel-10 synchronization receive DMA remained armed without input.
This association identifies a potentially relevant missing input path, not
proof that it is the only cause of blocked playback. The run was shut down
deliberately and did not verify audio endurance.
The configuration routes ADX0 output 0 to both APBIF0 RX (ENT1) and APBIF5
RX (SYNC). Its ADX0 byte map labels the two output channels ENT1L and ENT1R.
Thus SYNC shares the configured source with ENT1; it is not evidence of a
separate synchronization data wire. The configuration alone does not establish
the external source, sample values, or whether the driver uses those values
or only the receive cadence. A local disassembly of the driver's
`sync_thread_cb` shows it updates stream counters and dispatches callbacks;
that callback itself does not directly inspect the receive-buffer samples.
The driver's DMA callback also invokes the synchronization trigger for its
configured sync channel. This supports the importance of actual RX DMA
progress, but does not establish that no other driver code uses the buffer.
An armed APBIF receive DMA now reports busy and its latched remaining word
count while no input is available. It still transfers no bytes, raises no
completion interrupt and leaves guest memory unchanged; stopping the channel
or resetting the DMA controller clears that armed state.
A subsequent bounded repeat with DMA pause/resume support again opened the
WAV and audio service, observed the same initial zero MPL word and stalled
with synchronization receive armed. It did not demonstrate routed PCM.
A paired original-firmware check with the receive status change again exposed
MPL1, but the warning WAV remained waiting with synchronization DMA armed
and only the initial MPL and SAD words staged. The guests were shut down
deliberately; this check established neither playback nor audio endurance.
A repeat using the global-controller and APBIF enable gating changes reached
live control and again exposed MPL1. The warning WAV opened the audio service
and file but remained in `SIGWAITINFO`; DMA logging showed only the channel-3
SAD initialization word and the initial channel-1 zero word for APBIF0. The
channel-10 receive DMA remained armed without input. The change fixes gating
behavior but does not unblock playback.
An original-driver AXBAR trace also captured nonzero receive-port selections:
ports 0-3 select bank-0 bits 21-24, port 4 selects bank-1 bit 0, port 8
selects bank-0 bit 20, and ports 18, 23-25, 27 and 34 select bank-0 bits
21, 0-2, 8 and 4 respectively. The public Tegra124 device tree identifies
port 4 as I2S0's AHUB receive CIF; these selections establish programmed
routes, not which playback branch actually carries samples. No route is
clocked or mixed by the current model.
The original board audio configuration also describes I2S5 as an eight-slot,
32-bit slave and routes its AHUB connection through AMX and ADX. Complete APB
DMA transfers and that audio path are not modeled; device initialization alone
does not establish usable playback. These diagnostic runs are not
audible-output tests.
The configuration numbers components from one, but its AXBAR appendix names
hardware instances from zero. Thus APBIF component 1's AMX component 1 is
hardware AMX0, and the fixed route sends AMX0 to I2S4 (I2S component 5).
This describes the programmed MPL path, not proof of sample flow, external
clocking, or connection to an audible sink.
In the same paired run, a late RCC register sample showed McASP2 configured
for 32-bit slots with an eight-slot transmit frame and all eight TX slots
enabled. McASP1's receive configuration also described eight 32-bit slots.
The slot count and width match MMX I2S5, but this does not establish matching
serial timing or identify the board's data and clock wiring. Neither sample
establishes that a McASP instance is connected to I2S5 or provides
synchronization data.
No MediaLB frame lock, MOST network lock, MediaLB control replies or
completion interrupts, or watchdog responses are invented.
The option defaults off.
A bounded original-firmware repeat observes McASP2 clock-reset readback
`0x300` and successive native requests `0x200`, `0x300`, then `0x700`.
That clock-only repeat preceded the serializer-buffer implementation; the
DSP ultimately reached its original exit loop. It validates clock-path
progress, not completed McASP initialization, DSP application-queue
publication or watchdog endurance.
A subsequent native serializer repeat reads back `0x700`, raises XDATA
with serializer 0 empty, and advances to the original `0xf00` request
for transmit state-machine release. DSP EDMA shadow region 2 has channel
3 enabled, but the FIFO stayed empty before host DMA support was added.
That repeat preceded transmit state-machine support, and the DSP still
exited. Serializer progress is not DSP startup success.
A native repeat with the DMA subset fills WFIFO to 63 words after
preloading serializer 0, clears XDATA, and preserves the original
shadow-region-2 channel-3 enable and linked descriptors. The original
firmware still requests `0xf00` while readback remains `0x700`, then reaches
its exit loop. This validates DMA preloading, not transmit state-machine
operation, DSP queue publication or watchdog endurance.
A subsequent transmit-release repeat reads back `0xf00` and consumes the
next FIFO word (62 remain), without an underrun. It still exits before
frame generation was implemented, and its paired HMI input check timed out;
this is not a startup or stability pass.
With internal frame timing implemented, another bounded native repeat reads
back `0x1f00` and continues FIFO service without a reported transmit error.
Nevertheless the DSP reaches its original exit loop, and the paired HMI
input check again times out after 300 host seconds. The cause of this exit
was subsequently traced to an original DSP opcode exception at `0x950aeb38`.
An experimental DSP backend now supports the comparison, unsigned-to-float
conversion and reciprocal instructions reached in successive runs. The next
failure was a floating-point multiplication. The backend now has an opt-in,
diagnostic-only normal-range multiply subset; exceptional operands and
overflow/underflow explicitly fault rather than silently produce a result.
It subsequently reached `FSUBSP`, `MPYSP2DP`, and `FSUBDP`; bounded
diagnostics for those instructions are also available, but do not cover all
floating-point inputs. A bounded `MPYSPDP` diagnostic is also available in the
private backend; it rejects unmodeled floating-point inputs and conservative
pipeline hazards rather than claiming full instruction fidelity. A subsequent
bounded run reached `SPDP`; normal and zero conversions are now also modeled
experimentally, while special values still fault.
The next bounded run reached `FMPYDP`; an experimental normal/zero subset is
now available in the private backend. HMI input still timed out.
A later bounded run passed `FMPYDP` and reached `DPSP`; a normal/zero
conversion diagnostic is also available, but special inputs and extreme
results are not yet modeled. The next diagnostic reached `FADDSP`, for
which a bounded `.L` implementation is now available.
A subsequent diagnostic reached `ABSDP`; normal and zero inputs are modeled
experimentally, while special values still fault.
A further bounded run progressed past that fault and reached an unimplemented
`CMPLTDP` instruction. A bounded diagnostic for normal/zero inputs now reads
its operands in separate pipeline stages; special values fault explicitly.
A subsequent run passed the comparisons and reached `.L FADDDP`, for which
a similarly limited diagnostic is available, including exact zero-operand
handling. The following run reached `CMPGTDP`, which also has a bounded,
staged diagnostic; subsequent runs reached `DPTRUNC` and `INTDP`. The former
has an in-range normal/zero diagnostic, and the latter converts signed
integers exactly. A later run reached the `.S` form of `FSUBDP`, now
available with the same bounded subset as its `.L` form. The next run reached
the `.S` form of `FADDSP`, for which the same bounded diagnostic as the `.L`
form is available. The next run reached `CMPEQDP`; a staged normal/zero
comparison diagnostic is now available. Both network pings succeeded in
that run, but HMI control was not ready before the input verification
deadline and the DSP entered its exit path. The next run reached an
`FSUBDP` with a denormal operand.
With a shorter, still bounded diagnosis-listener poll, a later diagnostic
reached the original listener and completed one reversible native touch
round. This took 320 host seconds, exceeding the 120-second acceptance
deadline; the DSP still faulted on the same denormal operand. It is not
an HMI readiness or endurance pass.
The private backend now handles zero operands in `FSUBDP` and a bounded
`SPTRUNC` subset. A separate, default-off local assumption treats a normal
minus denormal `.L FSUBDP` like the documented `SUBDP` case; the `FSUBDP`
entry does not establish that equivalence. With that assumption enabled,
the original DSP progressed to `FSUBSP` with an infinity operand. A second,
independent default-off assumption handles that `.L FSUBSP` case as the
related `SUBSP` instruction; the `FSUBSP` entry does not establish that
equivalence. With both assumptions enabled, later diagnostics reached
same-sign infinity `FADDSP` and normal-times-infinity `MPYSP`. The private
backend now handles those documented cases and reached an infinity input to
`SPTRUNC`. Its documented infinity and finite-overflow saturation is also
implemented in the private backend. A subsequent diagnostic reached
`CMPGTSP`, then `INTSP` after that comparison was modeled. A signed `.L`
`INTSP` diagnostic is also available in the private backend; its `.S` form
is not modeled. A further diagnostic reached a packed signed-32 conversion
whose manual entry inconsistently describes its source. A third, separate
default-off assumption enables only exact pair conversions for local
investigation; inexact operands still fault. The next run reached `RCPDP`,
now modeled with a host-computed reciprocal seed that is not claimed to be
bit-exact to hardware. A later run reached equal-normal `FSUBDP` operands.
A fourth, independent default-off assumption enables cancellation using the
related FADDDP signed-zero rule, which FSUBDP's own entry does not state.
With these assumptions enabled, a subsequent run reached `CMPLTSP`, now
modeled as an S-unit comparison with its documented FAUCR flags. The next
run reached `INTDPU`, now modeled as an exact unsigned-to-double conversion.
A subsequent run reached `MPYDP`; the private backend has a bounded staged
diagnostic for normal/zero operands, with conservative resource guards.
With that candidate and all four opt-in assumptions enabled, a further
diagnostic reached a `SUBDP` encoding. It completed one reversible screen
round but exceeded the 120-second startup deadline; RCC `MessageQ_open`
failures remained. The DSP observer also exited with a connection reset during
shutdown, so the launcher reported failure.
The next candidate added a bounded `.L` `SUBDP` diagnostic and advanced to a
conservative `MPYDP` unit-overlap guard; the input round and pings again passed
only in the extended window. The observer shutdown-reset fix completed in that
run. A later candidate permits another `MPYDP` at E8 as specified by the
instruction scheduling table and advanced to `FSUBSP` with two zero operands.
A separate default-off diagnostic assumption uses the related `SUBSP` zero
rule; another independently gated assumption covers normal-minus-zero and
zero-minus-normal. Neither is established by the `FSUBSP` manual entry. The
next run reached ordinary `SUBSP`; the private backend now models a bounded
`.L` subset. A later run reached `ADDSP`, for which a bounded `.L` subset
has also been added. The next run reached McASP1 receive FIFO enable and
stopped on the unsupported write. With the experimental clock peer enabled,
the model now accepts a preconfigured receive FIFO while the receiver is in
reset, retaining an empty FIFO without inventing samples or DMA requests.
Receive serialization, input and DMA are still unimplemented. These remain
diagnostics, not full DSP support.
With that receive configuration, a subsequent capture kept the DSP running
through the input check without a recorded DSP exception. One reversible HMI
round and both network pings succeeded, but the diagnostic took 312.5 host
seconds and full readiness remained false. RCC logged earlier
`MessageQ_open` failures; successful DSP queue publication and RCC queue
opening have not been verified. Repeated McASP2/3 transmit DMA descriptors
used multiple AB-synchronized frames and final completion interrupts in
early-completion mode. The bounded path now models a separate submission
stage for those descriptors. In a native diagnostic, McASP2's descriptor
count and source advanced across linked buffers while the transmit FIFO was
serviced. The DSP queue-creation call returned a non-null handle, and a
separate SYS_LINK trace recorded successful opens of both `dspapp_inmsgq`
and the APPE queue after retries. This does not establish successful DSP
requests, audible output, DSP watchdog renewal, or full DSP/RCC readiness.
The earlier RCC `MessageQ_open` failures were from M4 and must not be
conflated with those SYS_LINK results.
An endurance diagnostic with the refactored DMA candidate again recorded
both SYS_LINK opens, one reversible input round, and 27 accepted original
M4 IPC renewal samples. It reached about 38.4 native seconds from boot
before the 1800-host-second diagnostic limit, short of the 90-native-second
target. The guest also logged a SYS_LINK `SLK_ALV` thread-watchdog warning;
the second input round and full readiness were not verified.
The experimental RCC interrupt crossbars now propagate a changed input only
to selectors using that source; programming or resetting a selector still
refreshes all outputs. In one sampled native comparison this reduced the
interrupt-propagation samples substantially and advanced the DSP from
63.1 million to 68.7 million cycles at roughly 302 host seconds. Both
runs completed a reversible input round, but the comparison is diagnostic,
not proof of a repeatable speedup or a 120-second acceptance pass.
The experimental display scanout now stops its fallback DMA read at the
first failing page rather than traversing the entire framebuffer after an
SMMU fault; it still reports the translation and window DMA faults. A
firmware-free regression reproduces the former fault-log storm and verifies
the bound. A subsequent native startup diagnostic passed one reversible input
round in 319 host seconds, but did not encounter that fault and did not
verify the RCC display connection. It therefore demonstrates neither a
native fault-path speedup nor complete readiness.
Display pixels are drawn on demand from the active scanout state, while frame
ticks still validate DMA and signal completion. A display refresh or
`screendump` can therefore repeat a scanout DMA read and report a fault.
The DSP EDMA interrupt enable and pending registers now have shared global
state with region access masks, rather than independent shadow copies.
Normal completion pulses the DSP's global and region 0-3 event inputs and
the corresponding device interrupt crossbar inputs. Transfers and normal
completion happen synchronously; early completion precedes a later delivery
step. This does not model actual transfer-controller latency or full queueing.
A native diagnostic with the shared-register candidate completed one
reversible input round and both network checks, without a recorded DSP
exception, but took 338.1 host seconds and did not verify full readiness.
These assumptions are not claims of hardware fidelity.
Several diagnostic runs completed a reversible HMI round but still exceeded
the 120-second acceptance deadline.
These are not complete floating-point implementations.
DSP application startup and watchdog health remain unverified. The reciprocal
seed meets the documented precision bound but is not a bit-exact hardware seed.

Shortening RCC's round-robin instruction slices was also tested and
rejected: 1,000- and 16,384-instruction caps advanced only 0.84 and 1.09
guest seconds in a 10-host-second window and did not improve startup.
The experimental cap code and launcher hook were removed; no scheduling
quantum override remains from that experiment.

There is a separate, reproducible native RPC-forwarder startup failure.
Retained paired captures record `irpc_comm_forwarder` aborting in thread 13.
Its captured abort stack contains the return address of the original
listener constructor's failed-bind abort call. The original process manager
launches it with local IPv6 address `fd53:7cb8:383:3::73`; the original network
manager assigns that address through the vehicle `dm0`/VLAN path. The
captures report missing `dm0`, VLAN setup failure and an unreachable IPv6
gateway. Successful PCIe `rcc0` IPv4 ping does not validate this separate path.

A short isolated original-QNX control reproduced the abort without that
IPv6 address. With only a local loopback address fixture, the unchanged
forwarder instead retained TCP listeners on ports 42519, 42520 and 29171.
The controls took approximately four and five host seconds respectively.
They disable the original broker-wait option to reach listener creation
without booting the HMI; they do not prove broker connectivity, vehicle
Ethernet/VLAN emulation, watchdog endurance or that the forwarder causes
the HMI's visible stalls. No loopback alias is added to normal startup.

A separate original-driver attach control fails in approximately 2.4 host
seconds with `ti814x_findphy:895 - No PHY found` and `Unable to find a PHY`.
The GMAC scaffold deliberately completes MDIO transactions without an
external PHY acknowledgement; it does not implement full Ethernet TX/RX.
This identifies a missing device/transport path, not a reason to synthesize
PHY acknowledgements or to alias the vehicle address during normal startup.

The graphics bridge is explicitly diagnostic. Development helpers can
change copied configuration, add local persistence or load diagnostic
libraries; inspect their manifests and options before use.
[build_graphics_development.py](build_graphics_development.py) rebuilds
adapters in an existing diagnostic IFS and verifies source/resource hashes;
it is not a stock-firmware-to-HMI builder.

For a local GLES latency experiment, build separate baseline and candidate
directories from the same diagnostic IFS using
`--experimental-poll-spins 0` and `--experimental-poll-spins 4096`
(up to 65536). The budget permits that many additional MMIO polls before
sleeping on each reply chunk or bridge-lock acquisition. It never resets
while that wait is pending; after exhaustion the existing sleep and reply
timeout behavior remains. The default is zero.
The compiler commands and selected budget are recorded in the manifest.
Compare identical HMI actions, host CPU time, wall time, guest time and
watchdog health; a larger budget is not an established performance improvement.
Host-side reply waiting already avoids many guest sleeps.

A short original-QNX Screen-adapter check used two runs per budget, in
order 0, 4096, 65536, 65536, 4096, 0. Each performed 1000 synchronous
`glGetError()` queries and verified rendered pixels. Guest timer readings
were 377 microseconds per batch at zero and 378 at either nonzero budget;
all six frames had identical hashes. These are emulated guest-time readings
under icount, not host query latency. Whole-client host wall times ranged
from 0.167 to 0.202 seconds, without a demonstrated improvement. This
uncontended smoke check does not cover full-HMI transitions, bridge-lock
contention or watchdog endurance; polling remains disabled by default.

### Emulated RCC persistence service

The original MMX `rccpersistencebackend -r /dev/rstp/persistence` talks to
the RCC persistence service on RSTP channel `0x60`; the RCC M4 itself owns
vehicle coding and identification keys. The MMX-side `mh2p-rstp` chardev
emulates that service. It is a model of the protocol, not execution of the
RCC applications or their EEPROM commit lifecycle:

- Reads subscribe and are answered with an update carrying the stored
  value. Accepted writes are stored and answered with the same update, as
  the RCC's `nvdPersis_Write_Update_Res_Uart` does. The backend refreshes
  mapped partition keys only from such updates; without the echo a
  successful write read back as the old value.
- `qom-set /chardevs/<rstp> persistence-file <path>` keeps values in a host
  file that survives a QEMU restart.
- Without a catalog, every missing key gets `PE_NO_SUCH_KEY`.
  [rcc_persistence_catalog.py](rcc_persistence_catalog.py) extracts the key
  catalog from your own RCC `/App/PERSISTENCE` ELF; load it with the
  `persistence-catalog` property. Then unknown namespaces and keys get
  `PE_NO_SUCH_NAMESPACE`/`PE_NO_SUCH_KEY` (writes to them are rejected), RCC
  built-in defaults are returned, and RCC-owned keys without a value get
  `PE_IO_ERROR`, like a fresh RCC.
- Keys owned by the RCC M4 (vehicle coding and identification) are served
  by the M4 itself on the real unit, from its NvM cache. With a blank EEPROM,
  the emulated M4 serves its NvM ROM defaults. `--m4-image` with
  your own RCC M4 `app-ipu1.xem4` adds those defaults to the catalog (120 keys
  for this firmware). M4 keys without a default get `PE_NO_SUCH_KEY`; leaving
  them unanswered stalls MMX consumers, including the HMI display wait. Four
  keys still get `PE_NO_SUCH_KEY` at boot:
  - `0x5F22:0x2425` and `0x5F34:0x4500` are absent from the M4 routing table,
    and the real M4 answers them the same way.
  - `0x5F22:0x9CE` has no NvM mapping; the real M4 would answer
    `PE_IO_ERROR`.
  - `0x286F058C:0x2` is a live M4 value that is not modelled.
- `--provision-rcc` zero-fills every RCC-owned key that has no built-in
  default. This approximates a production-provisioned unit so the backend
  initializes its mappings; the zeros are not real calibration or coding
  data.

Example catalog command:
`rcc_persistence_catalog.py PERSISTENCE.elf catalog.txt --provision-rcc
--m4-image app-ipu1.xem4`.

Start the backend the way the firmware does. `rstp` must have received the
RCC INIT first: `main_stage2.2.sh` waits for `/tmp/rstpinitframe` before
`main_stage2.3.sh` starts the backend. If the backend starts earlier, its
open of `/dev/rstp/persistence` fails and it sleeps 5 s. Meanwhile its
4.5 s mapping timers expire, which logs "Mapping (0x2CC0121:0x190) could not
be initialized" and many "status SUBSCRIBED" lines. The RCC answered
promptly in that case; the launch order was wrong.

The backend types values from `persistence_mapping.json`. A mapping without
a type is a blob, and int writes to it fail with `PERS_STATUS_FAILED`; for
example partition `678364556` key `20` (mapped to `0x5F22:0x180B`) must be
written as a blob. In two private paired boots with the provisioned catalog,
a blob written through the original Persistence Service read back in the
same boot and again after a restart from the host file, and the HMI display
wait passed both times. With M4 defaults in the catalog and the original
launch order, a later private restart initialized every mapping without
errors and logged only the four `PE_NO_SUCH_KEY` keys above. That covers one
written key and default M4 data. The separate ModKit fixture below also writes
and reads one synthetic M4-owned firmware-version value across a restart.
Other written M4 data, consumers and endurance remain unverified.

#### Native RCC persistence diagnostic

A separate bounded local experiment connected the original MMX backend
directly to the original RCC M4 over UART, without an `mh2p-rstp` responder.
With `experimental-uart-efr=on`, diagnostic replay of startup and UART-enable
reply frames generated by unchanged original SubCPU code enabled the M4
link. This is not a running SubCPU board or the normal supported launch path.

The original `pc` read a coding bit as 0, wrote 1 and read back 1. Read-only
tracing showed the native M4 marking its NvM block dirty. A host-constructed
internal reset-with-persistence diagnostic event then exercised the original
shutdown handler and `NvM_WriteAll`; it was not an authentic SubCPU shutdown
or a ModKit workaround. The EEPROM contained the changed coding and a valid
CRC. Fresh MMX and RCC processes using that retained disposable EEPROM read
back 1. A separate write without the commit event read back 0 after a cold
boot. These checks used unchanged original firmware and verified source
hashes; neither coding data nor persistence replies were synthesized.

Two DRA7 I2C model bugs blocked this path: halfword/word DATA accesses
incorrectly transferred two bytes instead of DATA[7:0], and ARDY became
visible before the receive FIFO was drained. The latter truncated a native
29-byte EEPROM read after 13 bytes, causing CRC rejection and ROM-default
fallback. Firmware-free regressions cover wide accesses, transfers across
the 16-byte FIFO boundary and completion interrupt ordering. The programming
model follows the [DRA72x TRM](https://www.ti.com/lit/ug/spruic2d/spruic2d.pdf),
section 24.1.5.

Follow-up tests sent actual `gem-reset` and `swup-reset` commands to the
original MMX OOC resource manager. The original M4 received normal reset
`0x10` and SWUP reset `0x30`, respectively. Static analysis of that firmware
shows normal reset selecting the persistence-enabled power flow, while
SWUP reset selects the flow without persistence. A normal-reset trace also
reached the original persistence-write request and its 30-second guard.
These are different reset policies, not interchangeable reboot names.

The end-to-end Update-versus-Post comparison remains inconclusive: the
minimal MMX startup has not established service-manager alive reporting to
OOC, and watchdog fallback can replace the requested reset with a fast
reset. Native service-manager tracing also exposed incomplete startup
and filesystem-access setup. Clock pacing, original startup ordering and
startup lifecycle-event checks have not produced a clean durable GEM
positive control. A failed GEM control must not be presented as evidence
of real-unit Update behavior, and no watchdog bypass or synthetic commit
is a validated ModKit solution.

Save-command analysis of the examined P2865 firmware found no exposed
save/flush option in `pc`; `-s` and `-S` subscribe to changes. The generic
`IPersistenceA.flush` operation does exist, but coding namespace `0x5F22`
maps to the `asi.persistence` RCC backend. Its partition-flush implementation
only queues a local `Engine event ok()` acknowledgement, without requesting
a backend write or M4 NvM commit. A successful generic flush is therefore
not a coding-durability check. Filesystem `sync` and the backend's diagnostic
file `fsync` calls must not be confused with that commit either.

The original UpdateManager's normal-mode reboot path first selects normal
mode, but still sends `swup-reset` to OOC. Selecting the next boot mode and
selecting the persistence policy for the current reset are separate actions.
This connects the updater to the no-persistence reset policy above; it is
static evidence for the examined firmware, not a completed real-update
reproduction or a cross-firmware guarantee.

A further native probe sent the original `active` notification to
`/dev/rmgr/swup` and `swup-start` to `/dev/ooc/system`, then wrote coding and
requested GEM. OOC accepted the request as normal reset `(1, 0, 8)`, the M4
received `0x10`, and shutdown began with the update state on. Static OOC
analysis also shows that its SWUP-runmode admission guard does not reject
GEM's source. Neither result establishes an updater-completion interlock.
This fixture still reported normal OOC runmode, rather than a complete
UpdateManager transaction; SWDL metadata writes failed, a later fast reset
occurred, and the coding EEPROM CRC remained invalid. It does not validate
GEM durability or interruption safety during an actual update. A reset
inside an Update hook could preempt the hook's return and updater
bookkeeping, so it is not a validated substitute for Post.

Interrupted-update analysis of the original P2865 script installer found
two separate completion boundaries. Its JobManager writes `RUNNING` to
the instance's `/mnt/persist_new/swup/script-<installer-name>.txt` journal
before executing a script, and writes the returned status afterward.
The script runs through `/bin/sh`; only a zero return sends the original
installer's module-finished acknowledgement. The recipe-completion path
renames its journal with a `.done` suffix and calls `sync()`.

The original script setup reconstructs jobs, loads that journal, and
starts asynchronous execution. Journal loading changes saved `RUNNING`
and `FAILED` jobs to `TODO`; execution selects `TODO` or `INTERRUPTED`
jobs. Thus, **if the updater retries the unfinished script**, its job can
run again from the script's entry, rather than resume after the interrupted
command. Script side effects are not thereby rolled back. An unconditional
GEM request could repeat on each retry; an actual reset/retry loop has not
been demonstrated, and neither journal durability across that reset nor
automatic retry selection is established by this static trace.

The updater also has separate transaction records: its `done()` path
saves state under `/mnt/misc1/swup/done.txt`, then deletes the pending
`save.txt` record and its backup/checksum companions. An examined recovery
path checks `save.txt` and `save.txt.emr` and reports interrupted updates.
These records and the installer's finish acknowledgement are not completed
merely by requesting GEM.

A disposable original-service bring-up now runs the original updater,
version manager, content detector, GUI server and FBlock manager, using
the original SWUP filesystem at `/mnt/swup` and diagnostic QNX prefix
links for missing installer paths. Enabling the `SWUP` console trace
exposed the updater's initialization gate: it connected ContentDetector,
VersionManager, CarTime and FBlockService, but still reported missing
Guiserver, Diagmanager, Dtc, Powermanager and Fecmanager interfaces.
The initial persistence-only fixture also lacked `/dev/rmgr/swup` and
`/dev/ooc/system`. A later fixture starts original runmode manager/OOC and
explicitly selected original download persistence, diagnosis and FEC jobs.
It connects the updater's PowerManager, diagnosis/DTC and FEC interfaces,
but not all simultaneously: diagnosis/DTC disconnect before FEC connects.
Setting `MINGUI_RESOURCES` to the original `/mnt/swup/usr/share/mingui`
gets GUI startup past resource initialization; it then fails to access
`/dev/screen` and create the default display. A subsequent diagnostic
graphics run starts the original screen/display-manager stack and an
owned host renderer, which links original shader programs and swaps
frames. The original GUI server then terminates with SIGSEGV in string
assignment with a null reference, rather than the earlier missing-screen
error. Those earlier runs also report missing
service-manager/sentinel watchdog activity and request FAST resets.
Further local startup debugging identified the unchecked GUI
`getenv("QB_BL")` input. Providing an explicitly diagnostic bootloader
label removes that null-input fault. Starting the service manager before
graphics, running graphics/updater processes at priority 10 rather than
the diagnostic shell's inherited priority 30, and loading graphics
drivers against the diagnostic boot image's libraries keeps original
service-manager heartbeats and GUI service connections alive in the
bounded follow-up. Watchdogs are not disabled; the follow-up observes
neither the prior SIGSEGV/SIGBUS nor an OOC watchdog reset.

The updater then reaches its required interface mask (`0x37e`), despite
still listing Guiserver as missing at that gate. Its separate RCC-mode
handshake remains blocked: FBlock sends
`01 00 03 00 00 00 01 00` on RSTP update channel `0x70`, receives no
application-channel reply, and times out waiting for RCC mode. Repeated
`RCCEmergencyStateGet` calls return the cached unknown value `255`.
The catalog peer has no update-channel application handler; transport
acknowledgements do not supply RCC mode.

A separate paired test now starts the original MMX updater against the
original RCC `/App/SWUP`, original `IPC_APP` and original M4 over native
UART, without the catalog responder or a GUI. Required updater interfaces
connect and native persistence reads work, but FBlock still times out
waiting for RCC mode after about 15 seconds and the updater still sees
`255`. The RCC SWUP process remains alive; merely launching it does not
establish that its original initialization/IPC handshake has completed.
No ready-state or installer-success response is fabricated to pass this
gate. The original RCC SWUP initialization/handshake is the remaining
concrete bring-up blocker, not evidence that GEM interrupted an update.

Actual boot runmode remains normal despite the SWUP-active notification.
Both startup approaches remain diagnostic, not native download-mode boot.
No complete original update transaction or reset-induced
interruption/recovery comparison was reached; failed-update, automatic
retry, recovery-screen and boot-loop outcomes remain unverified.

A separate disposable actual-ModKit core-hook A/B experiment now runs the
same Update coding write with and without a subsequent genuine
`gem-reset` request. Both variants complete the unchanged packaged core
installer, stage Post, and execute Post on a harness-controlled cold
restart with the same case's media. Original OOC receives the candidate's
GEM request and logs `RESET_TYPE_NORMAL`; the Update hook nevertheless
returns and core installation continues. This does not demonstrate a
completed hardware reset, native M4 coding durability, or interruption of
the original updater. In particular, retained coding in the catalog-backed
peer cannot validate the vehicle's reset-time persistence policy.
The catalog backend saves changed persistence values as part of handling
the write request itself, not at M4 `NvM_WriteAll`. Its PWRMAN handler
parses events and publishes clamp/power inputs but does not implement MMX
hardware reset. Both cold restarts in this comparison were explicitly
performed by the harness, not caused by GEM.

A stronger local actual-ModKit experiment uses the original native RCC/M4
transport and EEPROM, without the catalog responder. All three cases use
the same unchanged core package and coding write, with paced MMX/RCC
clocks. Each requires a QMP RESET event and a fresh original MMX kernel
boot banner; separate fresh MMX/RCC processes then read coding through
the original `pc`, without running Post:

| Native test | Warm coding | Fresh cold coding | Post staged before cut |
| --- | --- | --- | --- |
| Core completes, no persistence commit, forced reset | 1 | 0 | Yes |
| Original M4 receives GEM; force reset at an Update test barrier | 1 | 0 | No |
| Core completes; diagnostic internal persistence-enabled shutdown event, forced reset | 1 | 1 | Yes |

The initial coding value is 0 in every case. Only the diagnostic positive
control produces a valid coding EEPROM CRC. The first two cases leave
the coding EEPROM block erased; its raw set bits are not retained coding.
In the GEM-cut case the M4 logs raw reset type `01` and encoded request
`0x10`, with no later MMX fast-reset event in the captured interval. The
Update hook is deliberately held at a test barrier, and neither its core
completion file nor staged Post exists when the reset is injected.

This demonstrates real loss versus retention and an actual cut inside
ModKit Update, not merely acceptance of a reset command. However, the
reset is **host-injected before native shutdown completion**, not an
automatically completed GEM reset. The diagnostic commit control is not
a genuine GEM control or a proposed ModKit workaround. Native SubCPU
power sequencing and a complete original updater transaction remain
unverified; these results do not establish updater retry/recovery behavior
or show that a normally completed GEM fails to save coding.

An uninterrupted native follow-up now lets the genuine GEM shutdown run
through its original timers, without a host reset or diagnostic commit
event. Original signed Sentinel manifests and original process-notification
services are available before core installation; watchdogs are not disabled.
The same Update coding write reads back as 1, the unchanged core completes,
and Post is staged but not executed.

In that run, the M4 receives GEM at 70.278 seconds and generates its own
`EV_POWERCTRL_INF_ALLAPP_SHUTDOWN(1,1)` at 204.360 seconds. Native tracing
observes the original `NvM_WriteAll`, and the coding block obtains a valid
CRC with the requested bit set. A separate fresh original MMX/RCC pair,
using the exact retained media and no ModKit/Post hooks, reads 1 with
original `pc`. The save sequence therefore occurs about 134 seconds after
the initial GEM request in this fixture, not when the command returns.
Original guard timeouts occur along this path; this is not a recommended
vehicle sleep duration or proof of a fully healthy shutdown.

A matched no-GEM wait control uses the same startup, core, Update write
and SWUP-active notifications, omitting only the GEM command and markers:

| Uninterrupted native test | Warm coding | Valid coding CRC | Fresh cold coding |
| --- | --- | --- | --- |
| Update write followed by genuine GEM | 1 | Yes | 1 |
| Same Update write, no GEM command | 1 | Yes | 1 |

Crucially, the control independently receives an original NORMAL reset
request (`RESET_TYPE_NORMAL (1, 1, 2)`, encoded `0x11`) and subsequently
commits too. The GEM case also receives that additional NORMAL request;
it does not cancel the original persistence-enabled shutdown. This is
not a clean no-reset negative control, and the source of the independent
request has not been established. The comparison demonstrates actual
native saving and cold retention with GEM in Update, but does **not**
establish that GEM alone is necessary or sufficient to fix vehicle
Update-phase coding loss.

These are actual ModKit Update hooks in a diagnostic **normal-mode**
startup with original SWUP-active notifications, not a complete original
UpdateManager transaction or download-mode boot. Automatic hardware reset,
updater interruption/recovery, complete native SubCPU sequencing and other
firmware versions remain unverified. ModKit Post coding remains unchanged.

### Local ModKit install/restart check

[check_modkit.py](check_modkit.py) is a bounded **local experiment**, not an
upstream contribution or a complete SWUP/HMI launcher. It requires your own
original P2865 assets and an experimental ModKit ZIP; none are redistributed.
It uses the rebuilt local emulator, original QNX drivers, RSTP backend,
mapper/broker, tracing, service manager and managed Persistence Service.
It does not replace `pc`, `showimage` or firmware services with success stubs.

For local fixtures that additionally start OOC, `--pace-clock` selects
`icount` shift 1 with idle clock pacing, rather than the default unpaced
shift 0. This avoids artificial idle-time leaps and allows bounded Post
waits in the comparison fixture. It does not fix missing native watchdog
activity or add hardware reset handling.

The checker:

- Clones an app-only disk made by [prepare_mnand.py](prepare_mnand.py);
  source media are opened read-only. Other disk layouts are rejected.
- Adds disposable volumes with the original logical numbers for app `.1`,
  SWUP `.2`, misc1 `.4`, persistence `.5`, IRC `.6` and OTA `.16`.
  Sizes and unused volumes are synthetic. Test payload `.7` and media `.17`
  are diagnostic additions, not physical SD/USB emulation.
- Loads the original stage-two IFS and starts a persistence-only original
  service-manager configuration. Only the diagnostic configuration copy
  bypasses the enforcer executable prefix.
- Writes the explicitly synthetic bench train `MH2p_ER_POG35_P2865`, padded
  to 25 bytes, through the original persistence writer to M4-owned
  `46924065:401`. It compares the complete original `pc` readback.
- Manually stages the ZIP's supported FileCopy operation, then runs the
  **unchanged core installer**. It checks managed-file integrity and
  independently supplied expected hashes.
- Starts a fresh QEMU process with the same disposable disk and RCC store,
  **without rewriting that key**. It checks the firmware value, installed
  boot guard, target hashes and original service-manager process. It does
  not manually install the boot wrapper.
- Retains input hashes, commands, UART/QEMU logs and a scoped `result.json`.
  Failed guest checks produce a nonzero host exit; temporary media and
  owned QEMU processes are cleaned up.

The diagnostic observer shell uses
`diagnostic_shell(image, fs_offset, priority=30)`; its default remains
unchanged when priority is omitted. Priority must be an integer from 1 to 63.
Guest scenario scripts run at priority 10. This is not a scheduling or
watchdog-endurance test.

Example, from the checkout root, for the current experimental Global_5GHz
sample and original P2865 inputs:

```sh
python3 tools/mh2p/check_modkit.py \
  --media /private/p2865-shell \
  --mnand /private/p2865-mnand/mnand.bin \
  --swup /private/swup.img \
  --package /private/MH2p_SD_ModKit-Experimental-Global_5GHz.zip \
  --mcc-xml /private/mcc_countrycode.xml \
  --service-config /private/original-production-config \
  --rcc-catalog /private/catalog-provisioned-m4.txt \
  --expected-file /mnt/app/eso/bin/apps/connectionmanager=3cf7c19a275bf50f9da421be00440c3f15e15c211e479528ec4e6fd2d5432e11 \
  --expected-file /mnt/misc1/connectivity/mcc_countrycode.xml=ad6d3b960919db97ecf7786d741ecdb98f9ebf7b02242c3227234b63653e90e2 \
  --output /private/new-modkit-fstab-report
```

The boot directory must contain prepared `startup.bin`, `board.dtb` and
their matching manifest. The configuration directory supplies original
`servicemgr.json` and `dsistartup.json`. Generate the RCC/M4 catalog as
described above. Expected hashes must be calculated independently for the
specific mod/firmware, not copied from the tested guest.

The default `fstab` profile applies the
firmware mount table's `noexec,nosuid` options to the test data volumes.
The earlier sample ZIP SHA-256
`1298ef7335a9ccfedbb8722cf8a8cf9bee09955c2a47214b9cd8997c7767677f`
failed because staged `native_sha256` and `native_io` could not execute from
`/mnt/persist_new`. The updated ModKit copies shared helpers to owned executable
app storage, invokes Java scripts through `ksh`, and runs Patch helpers/probes
from verified private executable snapshots with their sibling resources.
It does not relax staging/OTA mount permissions.

Updated sample SHA-256
`196d214fd59dcd9480c374361aaecb34a65d251dd7185b4cf96d0b4c2c31b5ff`
passes the core installer, independent P2865 binary/XML hashes and installed
boot guard across a cold restart. The checker also confirms that direct
execution from staging **and** OTA still fails with `Permission denied` in
both boots, recorded as `noexec_enforcement_verified: true`. It checks that
private executable snapshots were cleaned up. The profile is based on the
mount table; it does not establish every mount option used by a real SWUP run.

For dependency/boot experiments only, explicitly add
`--mount-profile executable-bench` and choose a new output directory.
That relaxed profile is no longer needed for the updated core. Its results
alone are **not** evidence of `noexec` compatibility or readiness for deployment.

The optional display check uses original Screen/DisplayManager, stock
`showimage` and the unchanged packaged postscript after the core/restart checks:

```sh
# Add these options to the checker command above:
--probe-display \
--graphics-media /private/rebuilt-graphics-build \
--renderer /private/mh2p-glhost \
--shader-cache /private/original-program-cache
```

All four options are required together. Build the renderer with
[glforward/build_host.sh](glforward/build_host.sh). Rebuild the separately
prepared diagnostic graphics IFS with
[build_graphics_development.py](build_graphics_development.py); an older adapter
rejects the BGRA pixmaps used by the stock JPEG path. These additions replace
only diagnostic adapters, not original firmware services. The DTB still comes
from `--media`. The pixel check additionally requires Pillow on the host.

The checker connects and owns the graphics renderer, enables the existing
experimental SOR/DC/VIC/GPU initialization profile, and supplies the original
image configuration and codec-library search path. In particular, VIC firmware
execution must be enabled: the upload-only default rejects the driver's Falcon
CPU-start write. The earlier capture crash was an incomplete diagnostic
configuration, not evidence that the emulator lacked display support.

BGRA imports now convert channels at the guest/Mesa boundary, preserving alpha
and native storage. They use the verified guest-copy path because the bridge
DMA descriptor has no channel-order field. RGBA DMA behavior is unchanged.

The checker waits for actual native display-controller frames, not a fixed
sleep or just a successful client exit. It compares the visible splash against
an independent decode of the packaged JPEG, allowing at most three levels of
error per RGB channel, and requires `showimage h 0` to clear the splash to
black. `before.ppm`, `splash.ppm`, `hidden.ppm`, renderer logs and input hashes
are retained. It then checks the unchanged postscript's success log and managed
file hashes. Background scenario scripts keep the observer responsive; failures
and timeouts remain failures rather than fake `showimage` success.

The combined strict P2865 fixture passes core installation, cold restart,
native splash display/hide and the unchanged packaged postscript with sample
SHA-256 `196d214fd59dcd9480c374361aaecb34a65d251dd7185b4cf96d0b4c2c31b5ff`.
The 1920x720 native splash frame differs from the independent JPEG reference by
at most one RGB level per channel; hiding it clears the frame completely.
Both expected Global_5GHz outputs remain correct afterward, and staging/OTA
`noexec` enforcement remains verified. No ModKit runtime change was needed
for these display repairs.

Neither profile exercises original UpdateManager/FileCopy orchestration,
signature acceptance, a healthy normal HMI, Native shim interposition, RF or
wireless CarPlay. Automatic uninstall and interrupted-update scenarios are
not yet included in this checker.

### MOST video and cluster research

Static inspection of the original P2865 firmware confirms a native video
encoding path: display management uses the ASI VideoEncoding interface,
and the video encoder service imports IPTE displayable capture and
`NvVideoStreamEncoder*` APIs, with ISO transmit targets `/dev/mlb/isoTX1`
and `/dev/mlb/isoTX2`. Its NVIDIA library supports H.264 with Screen or
EGLStream input; the Screen encode entry converts its buffer using
`NvxScreenCreateNvMediaVideoSurfaceSibling`. The removed legacy bridge's
native-image interpretation was not verified against these Screen buffers.
Encoder settings and callback layouts also need verification before reuse.

MOST support does not establish that the cluster uses MOST in this variant.
The original PAG_HIGH_G35 production display-manager configuration maps
display 4, "Cluster Display", to LVDS2 (INTERNAL2), marks it optional, and
maps display 5, "HUD", to MOST. It separately declares HMI Cluster
displayable 41. These are configuration observations, not proof of an
active physical output or of every vehicle variant's routing.

The original RCC ISO driver also contains split-driver virtual-IP socket
interfaces and MOSTV0 through MOSTV4 endpoints. Its connection setup and
packet framing remain unverified; no synthetic PCIe BAR/channel constants
are established as an MH2P transport implementation. The next bounded checks are
to observe cluster displayable 41 on the Screen bridge, then verify the
native encoder ABI and RCC ISO handoff independently. No end-to-end MH2P
MOST/cluster-video emulation is claimed.

CarPlay, Bluetooth, Wi-Fi, trusted-kernel and physical-unit ModKit helpers
are research tools, not supported preview features. No active CarPlay
backend, phone compatibility or physical-unit installation safety is claimed.
The separately generated CarPlay ModKit package and all firmware-derived
payloads are excluded from emulator publication.

### Latest bounded watchdog repeat

On 2026-11-29, a second isolated paired run with the corrected, bounded
channel-6 scheduling gate reached 300.078 RCC guest seconds. The gate observed
the real channel-6 state already open before task 22 registered. All 19,846
task-22 sends returned, all 1,080 DSP samples were free of failed, reset-after-
execution, or firmware-exit flags, the required audio-thread and slog captures
completed, and all helpers and the owner exited zero. No checked fatal RCC,
MMX, or M4 watchdog signature was found. This corroborates the earlier 300.253-
second pass, but the host-side gate is a scheduling workaround, not
proof that the underlying startup race is fixed or that indefinite operation
is reliable.

The repeat still recorded 71 distinct CAN PDU timeout indexes. Its fixtures
were diagnostic-only, and full HMI display readiness and audible playback
were not verified. The missing CAN profile and source audio remain separate
validation gaps; no traffic or audio was synthesized to mask them.

For iteration, the private runner now offers a 10-120 guest-second watchdog
smoke window (`--watchdog-smoke-seconds=N`), separate from the unchanged
300-second endurance mode. A 20-second smoke completed after 29.769 RCC guest
seconds from boot; all 450 traced task-22 sends returned, and no selected fatal
RCC, MMX, or M4 watchdog signature appeared. The channel-6 gate observed the
channel already open, so this run did not exercise its waiting path. The smoke
used the private deferred-OOC launcher option; the service manager started
about 1.84 host seconds after the OOC phase. This is harness sequencing, not a
firmware fix. The private paired launcher now enables both the bounded
channel-6 gate and deferred OOC sequencing by default; neither disables a
watchdog or changes guest memory. The smoke is not an endurance or
full-HMI/audio-readiness result.
A subsequent 10-second smoke through those defaults observed 20.156 RCC guest
seconds from boot; all 439 task-22 sends returned, no selected fatal watchdog
signature appeared, and all paired helpers exited zero. The gate again saw the
channel already open, so this validates launcher wiring, not a closed-channel
wait or the underlying race.

The private startup-only observer was changed to stop after
the channel gate and four successful task-22 sends without waiting for HMI
control readiness; an optional `--watchdog-smoke-seconds=N` can then check
watchdogs over a bounded RCC guest-time window. Its orderly stop closes helper
QMP clients before terminating the paired owner. With two-host-CPU affinity,
no deferred OOC start and a five-second injected channel-open delay, a
startup-only run exercised the gate for 5.004 host seconds and recorded four
successful sends. This did not observe a subsequent watchdog interval.

A separate two-host-CPU, no-deferred-OOC run with the same delay exercised the
gate for about 1 ms, then failed its 10-second guest-time observation when the
MMX service-manager-alive watchdog fired at about 163 host seconds. Deferred
OOC sequencing remains the default workaround for that separate failure. With
deferred OOC and the same host affinity, a 10-second guest-time startup smoke
completed 10.012 RCC guest seconds after the first four successful sends,
without a selected fatal RCC, MMX or M4 watchdog signature or a traced
task-22 exit/watchdog entry. In that run the gate saw channel 6 already open
(1 µs wait), so it did not exercise the closed-channel path. The owner and
helpers were stopped intentionally after the observation window. These
bounded experiments improve startup diagnostics but do not establish an
underlying firmware fix, full HMI readiness, audio playback, or endurance.

The next combined two-host-CPU run kept the five-second channel-open delay,
the task-22 registration gate and the ten-guest-second watchdog window in one
experiment. The gate waited 5.003 seconds, all first four task-22 sends
returned successfully, and the observer then covered 10.011 RCC guest
seconds without a selected fatal RCC, MMX or M4 watchdog signature or a
traced task-22 exit/watchdog entry. The run took about 413 host seconds and
stopped the owner and helpers intentionally after the bounded observation.
This validates the diagnostic gate and short observation together, but does
not demonstrate a firmware-level fix or endurance.

Repeating that test with four host CPUs did not reach the gate's wait path:
the channel was already open when task 22 registered. The startup observer
rejected that run rather than counting it as a closed-channel test. Forcing
the race with this delay therefore still depends on the constrained
two-host-CPU schedule.

The private tracer now records `task22_channel6_coverage` with an explicit
`observed_closed` flag. Startup race tests require that flag, not a nonzero
hook duration: an already-open state can take 1-2 microseconds to read and
must not be counted as a closed-channel wait. Older records without the
coverage flag cannot satisfy the new test. For a combined race/endurance
experiment, `MH2P_REQUIRE_TASK22_CLOSED_CHANNEL=1` applies the same coverage
requirement to the existing endurance observer without shortening its
300-guest-second target or removing its final thread and slog captures.
The deliberate `MH2P_TRACE_DELAY_CHANNEL6_US=5000000` delay is only for
reproduction, not part of the default launch.

Two subsequent endurance attempts met this explicit coverage requirement
(both observed a closed channel, waited about five seconds, and completed
the initial task-22 sends), but neither completed endurance. The first
timed out executing MMX graphics startup under two-host-CPU affinity. In the
second, the paired owner and its identified QEMU/GL-host threads were restored
to all twelve available host CPUs after the gate succeeded; MMX startup
commands completed, but the original HMI display-management wait timed out.
Neither attempt reached control readiness or the observer's endurance
interval. No selected watchdog signature or task-22 exit/watchdog entry was
found in the captured logs. These are failed overall runs, not endurance
passes; the existing HMI checks were not bypassed to make them pass.

Automatic HMI failure archives from the next bounded startup identify an
`ATIPHMIPAG2p` exception: `HMIRegistry` receives a null `HMIService` reference.
This does not establish a missing bundle dependency. Inspection of the
original variant activator shows that it registers that service before
calling the initialization that fails. The original framework can queue
registrations while another registry change is in progress. A bounded
host-only reproduction using the unmodified original registry bytecode
confirmed that a blocked service listener makes a subsequent registration
return before lookup can find it: the immediate `getService` throws the same
null-reference exception, and lookup succeeds after the listener is released.
This verifies a possible mechanism, not that it caused the guest exception;
concurrent startup remains under investigation. The display
wait now stops immediately on the original core-bundle failure log instead
of consuming the remaining 180 polling attempts. Its verifier rejects that
failure even if a display-success line is also present. Other bundle errors
do not independently change this display-readiness check.

With the same private paired defaults but one MMX vCPU, the next cold start
observed the original display-management success line and reached control
readiness. Its bounded watchdog smoke then advanced from 363699 to 699809
RCC counter ticks (10.257 guest seconds after control readiness), with no
selected fatal watchdog signature, and the owner and all helpers exited
zero. This is a successful startup comparison, not proof that one vCPU
eliminates the registry race: the host-only reproduction also fails under
single-host-CPU affinity. The private launcher's `MH2P_MMX_CPUS` override
permits this comparison. After the covered endurance pass below, the private
launcher's default was changed to one MMX vCPU; setting `MH2P_MMX_CPUS=2`
retains the previous diagnostic configuration.
The subsequent `native-watchdog-task22-singlecpu-endurance-20261130-e`
combined run completed the existing endurance target. It explicitly observed
channel 6 closed, waited 5.011 host seconds for the real open state, and
completed the first four task-22 sends before releasing the paired owner's
identified threads from two-host-CPU affinity to all twelve allowed host
CPUs. The MMX guest retained one vCPU. Original HMI display initialization
succeeded and control became ready. The RCC counter reached 300.174 guest
seconds from boot, including 288.279 seconds after control readiness.
All 21007 traced task-22 send entries had matching returns; final watchdog
checks found no selected fatal RCC, MMX or M4 signature or traced task-22
exit/watchdog entry. Final thread and slog captures completed with no missing
required audio/watchdog threads. Across 508 DSP samples there was no recorded
backend failure, firmware exit, or reset after execution. The owner and every
helper exited zero after intentional shutdown.

This is a covered, bounded endurance pass for that private configuration,
not an all-two-host-CPU pass, proof that the startup race is eliminated,
full HMI readiness, or audible playback. It took 86.53 host minutes because
the existing DSP pacing slowed RCC virtual time; no guest-time threshold
was reduced to obtain the result. The launch, explicit coverage, affinity
release, observer result and final captures remain in that experiment's
directory.

For this local experiment installation, the persistent private launcher is
`/path/to/private-tools/run_mlb_compat.sh`.
It now defaults to one MMX vCPU, deferred OOC sequencing, the bounded
task-22 channel gate, and the unchanged endurance observer. Give each run a
new name, for example:

```sh
private=/path/to/private-tools
bash "$private/run_mlb_compat.sh" my-watchdog-endurance
```

The normal command does not inject a channel-open delay or constrain host
affinity. To reproduce the closed-channel test, use the separate controller;
it deliberately injects the five-second delay and releases only its owned
processes' affinity after observing the gate and four successful sends:

```sh
export PYTHONPATH="$private:$PWD/tools/mh2p"
python=/path/to/venv/bin/python3
"$python" "$private/run_task22_covered_endurance.py" my-covered-endurance
```

For a quicker cold-start check, append `--watchdog-smoke-seconds=10` to
either command. With the covered controller this still requires a genuinely
closed channel, recovery, original HMI control readiness, and ten subsequent
RCC guest seconds. It does not substitute for the full endurance result.
Neither command disables firmware watchdogs or establishes full HMI/audio
functionality. This remains private debugging tooling, not an upstream
contribution or a portable release package.

The first follow-up covered cold-start attempt
(`native-watchdog-default-coldstart-20261130-f`) saw channel 6 already open
and completed its initial sends. The controller rejected it for lacking
closed-channel coverage and stopped the run before HMI validation. This is
neither a watchdog failure nor a second covered pass; the artificial delay
still does not deterministically reproduce the race. A normal default
cold-start check must not require this diagnostic coverage.

The normal default command was then verified in
`native-watchdog-default-coldstart-20261130-g`, without an injected delay,
CPU-count override, or host-affinity intervention. Original display
initialization and control readiness succeeded, followed by 10.528 RCC
guest seconds of watchdog observation. Final watchdog and task-22 checks
passed, all 37 DSP samples were free of the monitored failure/reset/exit
conditions, and the owner and every helper exited zero after intentional
shutdown. Channel 6 was already open, so this validates the persisted normal
defaults rather than adding closed-channel coverage. Together with the
covered endurance run, this establishes the tested private watchdog
workaround, not a firmware repair or an unlimited-reliability guarantee.
The focused observer, readiness and covered-launcher regression suite
contains 59 passing tests.

### Measuring the private DSP pacing bottleneck

The next two bounded cold starts measured performance without changing the
backend, cycle budget, clock policy, watchdogs, or ten-guest-second
post-readiness smoke threshold. Kernel `perf` access was denied by the host;
the existing DSP counters and userspace host-sampling plugin worked without
changing system permissions.

* `native-watchdog-dsp-profile-20261130-h`: 33 complete timing intervals
  covered 336.3 host seconds. DSP steps occupied 240.24 seconds (71.4%),
  including 7.29 seconds in host-memory callbacks (3.03% of step time).
  Throughput was 2.740 million emulated DSP cycles per host second, with
  1.304 ms average for each 5000-cycle step. Adaptive clock-rate samples
  had a median and final value of 5%.
* `native-watchdog-dsp-sample-20261130-i`: userspace sampling and counters
  independently measured 2.760 million cycles per host second and the same
  1.303 ms average step cost. Among 23338 samples attributed to the backend,
  the leading nearest text symbols were `Cpu::step` (13.06%),
  `Cpu::decode_new` (12.64%), `Cpu::cycle_boundary` (11.35%),
  `Fabric::tick_device` (10.15%), and `Cpu::commit_due_writes` (7.12%).
  The sampler reported no dropped samples.

These are not call-stack profiles: samples combine the main loop and vCPU
threads, symbol ranges include inlined work, and libc lock/futex samples
must not be attributed to the DSP without thread/caller evidence. DSP step
timing includes final BQL reacquisition, while callback timing includes BQL
acquisition. The measurements identify interpreter/device-cycle work as the
next profiling target, rather than supporting a speculative shared-memory
fast path. They do not demonstrate a speedup.

Both original HMI startups and bounded watchdog observations passed; all
helpers and owners exited zero. Generated `dsp-profile-summary.json` reports
remain alongside their raw experiment logs. To reproduce:

```sh
MH2P_DSP_STATS=1 MH2P_DSP_PACE_LOG=1 \
    bash "$private/run_mlb_compat.sh" my-dsp-timing --watchdog-smoke-seconds=10
"$python" "$private/summarize_dsp_profile.py" \
    /path/to/private-data/my-dsp-timing/rcc-qemu-stderr.log

MH2P_DSP_STATS=1 bash "$private/run_mlb_compat.sh" my-dsp-sampling \
    --watchdog-smoke-seconds=10 --rcc-host-sample
"$python" "$private/summarize_dsp_profile.py" \
    /path/to/private-data/my-dsp-sampling/rcc-unimplemented.log \
    --backend /path/to/private-backend/libc64xemu_backend.so
```

Only complete timing intervals are aggregated; missing diagnostics,
nonpositive timing totals, missing backend symbols/samples, and dropped
host samples produce errors rather than an empty success report. The
focused suite including profile-summary tests contains 63 passing tests.

### Initial private DSP optimization trials: not promoted

Two isolated backend experiments retained the original firmware, 5000-cycle
step budget, adaptive clock policy, watchdogs, and ten-guest-second
post-readiness smoke threshold. The original backend checkout and the primary
QEMU worktree were not edited. Both experimental source snapshots and their
exact patches remain in the private session files, not in this preview.
The launcher gained `MH2P_DSP_BACKEND` for explicit experiments; at this stage
its default remained the previously endurance-tested `target-exit-cause` backend.

The first experiment skipped dormant, unscheduled SYSCLK3 device work while
still advancing the edge and performing full interrupt sampling. It excluded
dirty peripherals, active device-level blocks, asserted levels, combiners,
and due deadlines. Five new regressions covered edge accounting, deadlines,
pending event reception, dirty/level/combiner refresh, and comparison against
full ticks. Nevertheless, its first apparent performance gain did not survive
a reversed-order control:

| Run suffix, in execution order | Backend | Host seconds for RCC guest seconds 12-19 |
| --- | --- | ---: |
| `idle-tick-baseline-20261130-j` | Unchanged rebuild | 142.08 |
| `idle-tick-candidate-20261130-k` | Idle-edge skip | 131.61 |
| `idle-tick-candidate-repeat-20261130-l` | Same candidate | 133.94 |
| `idle-tick-baseline-repeat-20261130-m` | Same unchanged rebuild | 130.40 |

These are suffixes of `native-watchdog-` run names. The candidate was about
7.4% faster in the first pair but about 2.7% slower in the reversed pair.
The unchanged controls themselves varied by about 8.2%. The idle-edge
optimization was therefore rejected rather than promoted on the first result.

A separate writeback experiment moved floating-point flag collection outside
the eight-bit saturation loop: the first collection already consumes all due
flags, so seven further collections are redundant. Its added regression
checked overdue/current/future flags, simultaneous control-register clears,
sticky flags, and execution both with and without saturation. The
`native-watchdog-writeback-candidate-20261130-o` window took 127.73 host
seconds versus the recent control's 130.40 seconds. That single 2.0%
difference is within the observed control variation and is not an established
speedup. This candidate also remains isolated and is not the launcher default.

All five completed controls/candidates passed original display initialization,
control readiness, and at least ten RCC guest seconds of post-readiness
watchdog observation. Independent final checks found no monitored watchdog
failure or DSP backend failure/reset/firmware-exit; all owners and helpers
exited zero after intentional shutdown. Channel 6 was already open in these
runs, so they add no closed-channel race coverage or candidate endurance
claim. They do not establish full HMI readiness or audible playback.

The first writeback attempt, `native-watchdog-writeback-candidate-20261130-n`,
failed before readiness because a process-monitor sleep-exit line preceded
the service-manager JSON readback. It is not counted as a passing run.
The private parser now accepts only that exact observed prefix grammar,
in addition to the previously supported exact `cat` suffix. Unrecognized
prefixes, interleaved diagnostics, damaged JSON, and extra JSON still fail;
the decoded configuration must still exactly match the transferred object.
The actual failed capture was replayed successfully against that equality
check before rerunning the native test.

The private `compare_dsp_progress.py` makes future comparisons repeatable:

```sh
"$python" "$private/compare_dsp_progress.py" \
    /path/to/private-data/native-watchdog-idle-tick-baseline-repeat-20261130-m \
    /path/to/private-data/native-watchdog-writeback-candidate-20261130-o \
    --guest-window 12 19
```

It checks the completed smoke threshold and all recorded DSP failure states,
rejects counter/time/cycle regressions, invalid values and missing window
coverage, then interpolates host time and executed DSP cycles at identical
RCC counter positions. Endpoints in these captures have approximately
ten-host-second sampling brackets; interpolation is not exact timing.
The seven-guest-second windows each executed about 348 million DSP cycles.
Reports and complete-interval profiles remain with the raw captures.

The focused private/readiness Python suite now has 71 passing tests.
The idle-edge Rust suite passed 1090 tests and the writeback suite passed
1086 tests; each had two ignored tests and explicitly excluded the known
pre-existing failing
`embedded::tests::queue_trace_is_read_only_bounded_and_exclusive` fixture.
These results must not be described as an unfiltered green Rust suite.
No backend performance improvement has been established by these trials.

### Validated private DSP external-memory routing optimization

A subsequent decoder-dispatch experiment matched the original decoder over
8291456 encoding/header/mode cases and reduced a small alternating synthetic
decode benchmark by about 29%. Its native guest-seconds-12-19 comparison
improved only from 130.16 to 126.97 host seconds, within the variation seen
above. It was not promoted. Neither this decoder change, the idle-edge skip,
nor the writeback cleanup is included in the optimized backend below.

The effective change was in external-memory routing. Ordinary DDR loads and
stores still entered the internal-peripheral router, marked every internal
device active, and scanned megamodule configuration even when the embedding
explicitly bypassed those peripherals. The optimized route goes directly
through the existing memory hierarchy for external-memory accesses outside
the megamodule configuration aperture. Local interrupt/cache/MPU/IDMA
registers still take their existing path; standalone device routing, access
checks, cache behavior, observation hooks, callback widths, and bus-failure
handling are preserved.

External CPU and EDMA event entry points now explicitly wake the fabric.
Without that wake, eliminating incidental DDR wakeups could defer a raw
interrupt until a later SYSCLK3 edge or leave an EDMA controller dormant.
Regressions require next-cycle interrupt sampling at every divider phase
and a wake on an external EDMA event. The optimization does not skip clocks,
reduce the 5000-cycle step budget, or suppress interrupt sampling.

Matched, sequential native controls showed a repeatable reduction over RCC
guest seconds 12-19, reversing the run order for the second pair:

| Run suffix | Backend | Host seconds |
| --- | --- | ---: |
| `decode-control-20261130-q` | Unchanged rebuild | 130.16 |
| `routing-candidate-20261130-r` | Preliminary routing change | 119.08 |
| `routing-candidate-repeat-20261130-s` | Same routing change | 121.03 |
| `routing-control-repeat-20261130-t` | Same unchanged rebuild | 133.59 |

These are again suffixes of `native-watchdog-` names. Host-time reductions
were 8.5% and 9.4%, with approximately 348 million executed DSP cycles in
each seven-guest-second window. Endpoints are interpolated between
approximately ten-host-second samples; this is a measured workload result,
not a universal performance guarantee.

The final event-safe build was then validated by
`native-watchdog-routing-covered-endurance-20261130-w`:

* Explicit `observed_closed=1`; the real channel-open wait was 8004697 host
  microseconds, below the unchanged ten-second gate limit.
* Original display initialization and control readiness passed.
* Final RCC counter 9832913: 300.076599 guest seconds since boot and
  287.644440 guest seconds after readiness.
* Required final audio/watchdog threads were present and final slog checks
  passed. All 481 DSP samples were free of the monitored backend failure,
  reset-after-execution, and firmware-exit conditions.
  Task-22 trace totals contained 20846 send entries and 20846 matching returns.
* Owner and every helper exited zero after intentional shutdown. Total host
  time was 4905.95 seconds (81.77 minutes). This remains far from real time;
  no validation threshold was shortened to manufacture a faster result.
* The final build's guest-seconds-12-19 window took 117.18 host seconds.
  Its covered startup uses an injected delay and an owned-thread affinity
  release, unlike the normal controls, so this is supporting evidence,
  not another identically configured reversed-order pair.

The covered controller retains its five-second default fixture delay and
now accepts `--channel-open-delay-us=1..9000000`, always below the ten-second
gate bound. This run explicitly selected eight seconds to make closed-channel
coverage more reliable under host scheduling variation. It began constrained
to two host CPUs, then released only its owned threads after the closed gate
and four successful sends; it is not an all-two-CPU endurance result.
The exact intervention remains in `startup-affinity-release.json`.
Earlier run `...-u` was intentionally stopped to correct event wakeups;
`...-v` was correctly rejected because its channel was already open.
Neither is counted as a passing endurance run.

The private launcher's default is now the exact endurance-tested
`$private/dsp-routing-event-safe.so`, SHA-256
`d997733a04f194d9740ff356c7db37a7fc9debfa8434b4734bb027bcdc1ca565`.
The original dirty backend checkout and primary QEMU worktree were not
modified. Rebuildable sources remain in `$private/dsp-routing-experiment`,
with the isolated change in `$private/dsp-routing.patch`. The backend was
built offline with Rust 1.85.1, the existing lockfile, release optimization,
one codegen unit, and fat LTO. Its suite passed 1089 tests, with two ignored
local-ELF diagnostics and the same explicitly excluded pre-existing
queue-trace fixture failure described above. The focused Python suite
contains 74 passing tests, including strict smoke/endurance comparison and
bounded fixture-delay coverage.

After persisting that default,
`native-watchdog-routing-default-coldstart-20261130-x` launched without a
backend override, injected channel delay, affinity intervention, or timing
counters. The actual QEMU command selected the tested event-safe library.
Original display initialization and control readiness passed, followed by
10.401672 RCC guest seconds of watchdog observation. All 34 DSP samples were
clean, strict final watchdog checks passed, and the owner and every helper
exited zero after intentional shutdown. This normal cold start does not add
closed-channel coverage.

Normal launches need no backend override. To reproduce the covered run:

```sh
PYTHONPATH="$PWD/tools/mh2p" \
    "$python" "$private/run_task22_covered_endurance.py" my-routing-endurance \
    --channel-open-delay-us=8000000
```

For an explicit rollback/control using the former default:

```sh
MH2P_DSP_BACKEND=/path/to/private-backend/libc64xemu_backend.so \
    bash "$private/run_mlb_compat.sh" my-former-backend-control \
    --watchdog-smoke-seconds=10
```

The comparison helper now accepts completed endurance captures as well as
smoke runs. Endurance requires at least 300 guest seconds since boot,
60 after readiness, and the final thread/slog captures without missing
threads; incomplete observations and invalid hardware counters are errors.
These results establish a tested private optimization and watchdog
workaround, not a firmware repair, full HMI readiness, or audible playback.

Those are watchdog/backend results, not the current HMI-mod-testing
acceptance criteria. Vehicle completeness and audible playback are not
prerequisites unless they directly block the screens being tested.

### Private functional HMI checks

The private launcher now has a separate, bounded original-HMI check:

```sh
bash "$private/run_mlb_compat.sh" my-hmi-baseline --hmi-mod-test
```

This mode uses one MMX vCPU and instruction-driven MMX time (icount shift
`-1`), while leaving the RCC clock, real DSP backend, channel gate and
firmware watchdogs enabled. The ordinary watchdog/endurance launch retains
its previously tested host-clock MMX configuration. HMI mode does not
pretend that an endurance or display-readiness result proves usable screens.

Two host-clock functional attempts under heavy host load failed with
`InitSystem` and `AppSystemBl` startup watchdog errors. Restoring the original
DSI registration user-event alone did not fix that failure, so it was not
promoted. The instruction-clock attempt
`hmi-functional-instruction-clock-20261130-aa` passed three native RSTP
Home/Media round trips with logical IDs `100221 -> 262 -> 100221`, at least
780,078 changed content pixels per transition and first visible changes in
0.76--1.75 host seconds. Initial control readiness took 333.27 host seconds;
the complete check took 404.01 seconds. The no-override HMI-mode repeat
`hmi-functional-default-repeat-20261130-ab` also passed all three round
trips, with visible changes in 1.21--2.43 seconds, readiness at 197.20 seconds
and complete checking at 294.00 seconds. Both owners and all helpers exited
zero. Final watchdog evidence was checked, including the actual task-22
channel hook and successful startup sends.

Each run saves `functional-hmi-result.json`, original bundle information,
per-transition PPM captures, and `home.png`/`media.png`. Startup and transition
failures stop the owned run rather than becoming successful readiness
reports. The result deliberately keeps `full_hmi_readiness_verified` false.

For a bounded live session after the same checks, use:

```sh
bash "$private/run_mlb_compat.sh" my-hmi-session --hmi-mod-session
```

The native VNC address is printed in the private owner log. Read-only
diagnosis, scanout and orderly shutdown use the existing serialized
`hmi_live_control.py` client and that run's control directory. Maximum live
lifetime is 1800 host seconds and idle timeout is 600 seconds. The
functional checker continues monitoring watchdog logs during the live
session. This is still a local debugging installation, not a portable
release or an upstream contribution.

Current limitation: captured Home tiles still show **Starting Car Menu** and
**Starting Navigation**. The repeat found `InitSystem` and `AppSystemBl`
ACTIVE, but Car, Navigation and Settings bundles only RESOLVED. The observed
Audio domain reports `0xe` (audible/operable/fully-operable flags), so missing
audio-domain readiness should not be assumed to explain these spinners.
Native selection of those applications and their real startup dependencies
remain to be checked before calling the overall HMI mod-testing task
complete. Do not remove dependency gates or fabricate vehicle/backend
readiness to hide the spinners.

The bounded live follow-up `hmi-functional-menu-probe-20261130-ac` passed
the same three Home/Media cycles, then exercised actual Car selection.
`AppCar` became ACTIVE through that input, so its earlier RESOLVED state
alone was not a fault: application startup is lazy. The rendered Car page
still said **Starting Car Menu, please switch on ignition**. Native Home
configuration selection reached screen 345, but that capture only showed
**Loading data**; it is not evidence of a usable configuration editor.

Read-only diagnosis then isolated an actual input gap:

- The original HMI power manager reported all clamps false and
  `HMI_STANDBY`.
- MMX's `mh2p-rstp` peer had `clamp-state=-1` and `power-state=-1`, meaning
  unknown/unpublished, not an actual ignition-off sample.
- The M4 UART log had received real parsed KL15 ON from the existing
  diagnostic CAN input. This did not reach the HMI.
- In input-peer mode, `connect_native_uart` intentionally gives MMX the
  standalone RSTP input/persistence peer and captures RCC UART0 to a file
  instead of connecting those UARTs. That native RCC capture remained zero
  bytes in this run.

`native-power-input-gap.json`, `original-hmi-car-readiness.json`,
`native-home-configuration-probe.json` and the PNG captures preserve those
observations. The missing MMX power feed must not be mistaken for an audio
failure or repaired by merely marking bundles ACTIVE. The existing peer
does support explicit simulated power inputs, but this experiment did not
set them or claim native power forwarding. The next native-only work is
the original SubCPU/M4 UART-power path and its connection to the MMX peer.

An explicitly labelled alternative for local bench work is:

```sh
bash "$private/run_mlb_compat.sh" my-powered-hmi --hmi-mod-session --hmi-bench-power
```

This opt-in profile sets the existing RSTP peer's clamp input to S+KL15 and
its power input to ON, verifies both QOM readbacks, and saves
`hmi-bench-power.json`. It is not native RCC power forwarding, does not
supply vehicle coding, and is never enabled by an ordinary HMI launch.
The `hmi-explicit-bench-power-20261130-ad` experiment verified the original
HMI getter reporting both clamps true and `HMI_ON`; Car no longer asked
for ignition. It still showed **Starting Car Menu**, with `NO_BRAND` and
zero vehicle-class/generation values. Navigation and Telephone still
showed startup indicators. The main Settings menu rendered actual choices,
but the captured System submenu only showed **Loading settings**, and
Devices reported that Connections could not be opened. Those pages are
not counted as functional. Home/Media passed three native-touch round
trips, and the owner and all helpers exited zero after orderly shutdown.

### Temporary HMI Java/resource mod loop

The private HMI launcher accepts an explicit overlay JAR:

```sh
bash "$private/run_mlb_compat.sh" my-hmi-mod \
    --hmi-mod-test --hmi-java-overlay=/absolute/path/to/overlay.jar
```

Use `--hmi-mod-session` instead to retain the bounded interactive session
after the same automatic checks. The option is rejected outside HMI test
modes and cannot be combined with the separate CarPlay contact-class
overlay or diagnostic class override.

Supply only the replacement classes and classpath resources, using their
original package/resource paths and a class-file version supported by the
firmware JVM. This is a classpath overlay, not a KZB/image installer; it
does not replace resources loaded directly from other filesystems. It also
does not manufacture backend services or bypass their startup gates.

The owner validates the ZIP entries, snapshots their hashes and the exact
JAR bytes, and places them in a derived diagnostic boot image. Before HMI
startup it verifies the complete guest archive, prepends its path to a
temporary copy of the development launcher, and verifies that launcher's
complete readback. No source JAR or original firmware image is patched by
this overlay operation. Class-load tracing is enabled for inspection.
`hmi-java-overlay.json` records those steps and deliberately leaves
`mod_behavior_verified` false: installation and Home/Media success do not
prove that a particular mod works.

The repeatable sequence is:

1. Run `--hmi-mod-test` without an overlay and keep its Home/Media captures.
2. Run with the overlay and review installation evidence, native-input
   results, and captures. The same three Home/Media cycles and watchdog
   checks must still pass.
3. Use a live session to exercise the mod's actual affected screen/behavior.
   Record that separately; do not treat a spinner or class-load line as
   functional validation.
4. Start a new run without `--hmi-java-overlay` to restore the original
   classpath. The mod is not installed into the persistent firmware.

The local loader smoke `hmi-java-overlay-smoke-20261130-ae` used one original
class with only its SourceFile debug label changed; no method or vehicle
coding was changed. Exact boot-resource, guest-JAR and guest-launcher
readbacks passed, and the original JVM reported loading that target class.
All three Home/Media cycles passed with at least 779,148 changed content
pixels and visible responses in 1.39--2.22 host seconds. Startup took
192.97 seconds and the full check 324.99 seconds. This is a loader smoke,
not proof of a visual or behavioral mod.

The subsequent no-overlay restore `hmi-java-overlay-restore-20261130-af`
verified in the actual guest that the overlay JAR was absent and the
launcher had no overlay classpath entry. Its three native round trips
also passed, with at least 779,128 changed content pixels and visible
responses in 1.24--2.23 seconds. Startup took 196.73 seconds and checking
288.72 seconds. Both runs passed the selected final watchdog/task-22
checks; all owners and helpers exited zero and were confirmed stopped.
The restore directory contains `hmi-overlay-roundtrip-result.json` with
the combined evidence. The focused private regression suite now has 84
passing tests, including malformed overlays, exact binary readback,
explicit power provenance and the final interactive watchdog check.
Actual mod-specific visual/behavior acceptance and the remaining backend
loading screens are still outstanding.

The powered live follow-up `hmi-settings-native-wait-20261130-ag` inspected
the settled sidebar instead of reusing coordinates after automatic
scrolling. Original Sound pages do render: Balance/fader is screen
1000072 and Bass/treble is 1000073. This corrects the earlier Sound probe
that had actually selected Devices. Rendering is not working adjustment:
the attempted balance change remained zero, with the original
`DSISoundHandler` reporting **No active entertainment connection found**
and a balance callback reporting a null-reference exception. No audio
connection or playback was fabricated to hide that failure.

The same run selected System settings and polled actual screen state for
60 host seconds. It remained on loading screen 17079; `AppSettings`,
`AppSettingsBl` and `AppENIBl` were still RESOLVED. Original startup logs
also show repeated Phone-domain `0xc00` request timeouts, while diagnosis
reports states `0xc1000` and later `0x4c1000`, neither containing the
requested bits. That is a concrete backend-startup failure, but has not
yet been proven to cause the Settings stall. Original startup dependencies
were not reordered or bypassed. `native-menu-readiness-result.json` and
the per-screen captures preserve these distinctions.

### Explicit Settings startup priority for local HMI work

The next original dispatcher dump (`getvalue,821,getStartup`) established
that the startup worker was executing a background `StartDomain(5, 0xc00)`
job. `AppSettingsBl` and `CheckDependenciesJob(Settings)` were still queued
behind that and other background domain requests. This is stronger evidence
than inferring startup state from a spinner.

In the live `hmi-startup-queue-probe-20261130-ah` experiment, an explicit
request to the original `cmdStartApp("Settings")` API made the original
Settings bundles ACTIVE. Native touch then reached the actual System menu
(1100087) and Date/Time page (1100091), replacing the previous loading
screen. Some choices remained disabled due to missing backend data; this
did not establish working date/time or unit changes.

That API uses the original `enqueueStartFull` dependency scheduler and its
delayed queue. It is not direct bundle activation or fake backend readiness.
The private harness exposes this only as an explicit bench option:

```sh
bash "$private/run_mlb_compat.sh" my-settings-hmi --hmi-mod-test \
    --hmi-bench-power --hmi-prioritize-settings
```

The ordinary HMI profile is unchanged. With this option the control client
permits exactly the original Settings-start command, not arbitrary
diagnostic mutations. The observer retains all three Home/Media cycles,
captures original startup queues before/after the request, checks both
Settings bundles, navigates through System and Date/Time using native
touch, requires screen IDs plus at least 100,000 changed content pixels
per submenu, and returns to Home/Media before final watchdog checking.
`hmi-prioritized-settings.json` records that the action was an explicit
bench request and keeps `settings_adjustments_verified` false.

Cold acceptance `hmi-prioritized-settings-20261130-ak` passed all three
Home/Media cycles, both exact Settings screen IDs, and the complete native
return through System, Home and FM. System and Date/Time changed 121,651
and 376,583 content pixels respectively. Startup took 192.59 host seconds;
the complete observer check took 363.93 seconds. Final watchdog/task-22
checks passed, every owner/helper exited zero, and all were confirmed
stopped. The focused private regression suite has 97 passing tests.

The preceding `ai` wiring attempt was stopped, and `aj` was correctly
rejected even though its Settings pages rendered: its fixed sidebar Media
tap selected the wrong entry after the sidebar scrolled. Return navigation
now uses the visible FM tile on Home instead. Neither failed attempt is
counted as acceptance.

The combined `hmi-overlay-settings-20261130-al` cold run also passed with
the temporary Java debug-label smoke overlay enabled: exact boot-resource,
guest-JAR and launcher readbacks, all three Home/Media cycles, both
Settings pages and the full native return. Its System and Date/Time
changes were 121,653 and 376,544 pixels. Startup took 191.59 host seconds;
checking took 400.45 seconds. Final watchdog/task-22 checks passed and all
owners/helpers exited zero and were confirmed stopped. This verifies
compatibility of the overlay workflow and explicit Settings startup
request, not the behavior of a user-selected visual mod.

This makes those original menus available for local rendering/navigation
work; it does not repair native background startup. Date/Time controls
remain disabled, audio adjustment still lacks an entertainment connection,
and Car/Navigation/Phone readiness and actual mod-specific behavior are
not established.

### Observable Java-mod smoke and rollback

The private `prepare_hmi_clock_smoke.py` builds a deliberately small,
observable presentation-only fixture. It accepts only the fingerprinted
original `ClockPresenter` and changes one byte: the clock model's visible
status becomes hidden. It does not change system time, power inputs,
vehicle coding, dependency gates or watchdog behavior. No firmware source
archive is edited. This is a local test fixture, not a feature patch or a
clock repair.

```sh
"$python" "$private/prepare_hmi_clock_smoke.py" "$original_hmi_jar" \
    "$private/my-clock-smoke.jar"
bash "$private/run_mlb_compat.sh" my-clock-mod --hmi-mod-test \
    --hmi-bench-power --hmi-prioritize-settings \
    --hmi-java-overlay="$private/my-clock-smoke.jar"
bash "$private/run_mlb_compat.sh" my-clock-restore --hmi-mod-test \
    --hmi-bench-power --hmi-prioritize-settings
PYTHONPATH="$private:$scratch/tools/mh2p" "$python" \
    "$private/check_hmi_clock_smoke.py" \
    "$data/my-original-baseline" "$data/my-clock-mod" "$data/my-clock-restore" \
    "$original_hmi_jar"
```

Use the harness's existing QEMU-enabled virtualenv interpreter as
`$python`, unique output names and a no-overlay baseline made with the same
bench-power and Settings-priority options. The checker requires completed,
closed owners, final watchdog/task-22 evidence, all three native Home/Media
cycles and successful Settings navigation in every run. It validates the
exact installed one-byte class patch and checks Home, System, Date/Time
and returned Media captures: the clock region must contain at least 100
bright glyph pixels before and after the mod, and exactly zero with the
hide-clock overlay. System and Date/Time content must each contain at
least 5,000 foreground pixels in the menu region and be byte-identical
across original, modified and restored captures. Blank transition frames
or unrelated menu changes cannot pass. It writes
`hmi-clock-visual-roundtrip.json` only after all checks pass. The generic
installation manifest still leaves `mod_behavior_verified` false;
target-specific acceptance lives in this separate report.

The preceding `hmi-clock-visual-20261201-am` experiment changed the clock
metric kind instead. Although its original navigation/watchdog checks
passed, the displayed clock did not visibly change, so it is not counted
as visual-mod acceptance. This distinction is why installation and
class-load logs are not substitutes for target-screen checking.

The actual visual round trip passed using the no-overlay `ak` baseline,
`hmi-clock-hidden-20261201-an`, and the no-overlay
`hmi-clock-rollback-20261201-ao`. Clock-region bright-pixel counts were
465 / 0 / 465 on Home and 380 / 0 / 380 on System, Date/Time and returned
Media. Both Settings menu regions were byte-identical across all three
runs, with 27,992 System and 8,044 Date/Time foreground pixels. The
apparent blank menu in one full-size image-viewer display was ruled out
by an explicit crop and exact PNG/PPM pixel equality; the saved menu is
fully rendered.

The modified cold run started in 191.26 host seconds and completed its
observer check in 406.98 seconds; rollback started in 193.40 seconds and
completed checking in 368.76 seconds. Both passed all three native
Home/Media cycles, Settings navigation and final watchdog/task-22 checks;
all owners/helpers exited zero and were confirmed stopped. Actual guest
rollback readback also confirmed the overlay archive absent, no overlay
classpath entry and the original launcher assignment present.

The rollback directory contains `hmi-clock-visual-roundtrip.json` and
`hmi-clock-rollback-guest.json`. The focused private regression suite has
105 passing tests, including wrong firmware, exact one-byte mutation,
visibility thresholds, blank-menu rejection and changed-content rejection.
This establishes a working local Java-presentation mod/rollback test
workflow on the reachable original screens. It does not establish
complete vehicle-service readiness, working disabled Settings controls,
audio adjustments, or arbitrary KZB/filesystem-asset mod support.

### Native connectivity diagnosis

The private controller now preserves explicitly requested native tracing
after applying lean defaults and forwards the targeted telephone/startup
trace options. Trace verification compares the actual guest configuration
against the exact installed profile, rather than a fixed profile filename.
Targeted startup tracing omits unrelated broad directory/communication
channels. The harness also copies missing original production JSON files
after their filesystem becomes available, preserving already installed
trace settings; copying only during early tracing left connectivity using
defaults because its production configuration was not yet mounted.

```sh
bash "$private/run_mlb_compat.sh" my-connectivity-diagnosis \
    --hmi-mod-session --hmi-bench-power \
    --native-tracing --telephone-debug-tracing --startup-debug-tracing
```

In `hmi-domain-traced-20261201-au`, the original launcher loaded its actual
5000 ms health interval, five retries and original application map. Its
connection-manager initialization waited for `/tmp/uap0`, then failed after
60 guest seconds; srelay subsequently initialized successfully. The next
job, btstack, required `/dev/serbt1`, also absent. The original boot scripts
create the former only after their Broadcom Wi-Fi interface becomes ready;
the latter normally links to the original Bluetooth UART resource manager
after Broadcom patchram loading. Neither endpoint was fabricated.

That diagnostic run passed its original Home/Media baseline and all owned
processes exited zero, but did not make Phone ready. Run `as` exposed the
missing configuration and is not correct-configuration acceptance. Run
`ar` failed trace-readback verification, and `at` was rejected after the
native DSP reported a null external-memory read. Neither is counted as a
successful cold boot.

The new explicitly opt-in `--hmi-bluez-controller` experiment connects the
original Tegra Bluetooth UART driver to the existing, fingerprint-checked
BlueZ virtual HCI controller. It requires an HMI mod-testing mode, checks a
real HCI command response before launching the guests, and creates the UART
alias only after the actual guest character device exists. The controller
is owned and stopped with the run. This is a different controller profile,
not execution of the original Broadcom firmware or emulation of its patchram
loader. It does not create Wi-Fi readiness markers, change domain masks,
force bundles, or disable watchdogs. Phone startup and pairing are not
accepted merely because that profile is selected; they require separate
native evidence. The focused private regression suite currently has 115
passing tests, including the controller identity, HCI response and UART
endpoint guards.

The first BlueZ run, `hmi-domain-bluez-20261201-av`, was rejected before
HMI startup because the existing generic socket option had already invoked
the original Bluetooth boot function, creating its UART and alias before
the distinct BlueZ profile attempted to start them. All owned processes
were stopped. The explicit BlueZ profile now selects its own UART-only
startup instead of also invoking the original Broadcom patchram path;
the generic socket option retains its existing behavior. The boot
function's final zero status and symlink alone are not evidence that
Broadcom firmware was loaded.

The corrected `hmi-domain-bluez-20261201-aw` run started the real UART
character device and passed three original Home/Media cycles. After the
unchanged connection-manager timeout, the original launcher successfully
initialized and ran btstack, telephone and bluetooth. Native btstack logs
show actual HCI commands and command-complete events over that UART. Phone
domain diagnostics advanced from `0xc1000` to `0x6f1c0e`, which includes
the requested `0xc00` and has no failure bit. The private
`phone_startup_evidence` checker requires both original job successes,
actual HCI traffic and the original domain's final state; it rejects the
previous missing-bit state or a subsequent failure state.

This removes the observed Phone backend startup blocker for this explicit
standard-controller profile, not for the original Broadcom hardware path.
`bluez-native-phone-startup.json` records that narrow result. Bluetooth
pairing and the Phone UI remain unverified. In particular, extended native
startup exposed a separate real display failure: subsequent captures of
display 0 were entirely black, and native touch changed the logical screen
without producing visible pixels. The pixel acceptance correctly failed.
QEMU reported display translation faults for scanout address `0x80400000`;
read-only page-table inspection found its PDE absent at `0xff001804`
under the guest-programmed ASID-0 root `0xe00ff001`. Both the original HMI
power readback (`HMI_ON`, S and KL15 true) and watchdog/task-22 checks still
passed, so power state or watchdog survival is not a substitute for fixing
that display fault. No mapping or framebuffer was fabricated.

All guests, observers and the owned BlueZ controller then exited zero;
the controller removed its socket. This is native Phone-startup progress,
not full-HMI or post-startup rendering acceptance.

The subsequent `hmi-domain-bluez-20261201-az` diagnostic isolated why that
mapping disappeared. Read-only host observations saw the actual PDE change
from `0xf00ff004` to zero. At guest time 1:40 the original `devg-nvrm`
resource manager logged `nvhost: wait mmu fifo space too many retries`,
then faulted in `libnvhost.so`; its GPU topology read at `0x22700` was
unsupported. The resource manager died before the scanout pages were
reclaimed. Restoring a PDE would therefore conceal the dead graphics service,
not repair its lifetime. All owned helpers in this diagnostic exited zero.

The opt-in `gk20a.experimental-engine-init` subset now exposes an empty MMU
PRI FIFO with available space while the memory engine is released, rather
than exposing space only in the broad permissive diagnostic mode. It accepts
the documented invalidate-PDB apertures and full-address-space invalidate
requests synchronously: this model has no cached GPU translations or
in-flight GPU memory work. Unsupported command fields still produce logged
bus errors. Memory-engine, CAR, powergate and machine resets clear the
invalidation registers. The first cold check,
`hmi-domain-bluez-20261201-ba`, rejected an incomplete version: the original
driver writes back FIFO status while changing the page-size bit, and treating
these read-only bits as invalid caused a new bus fault at guest 1:40.
`FB_MMU_CTRL` now ignores writes to the documented read-only FIFO fields,
preserving their computed status and accepting the original read-modify-write.
Unknown fields remain errors. Six focused GPU qtests pass, including the new
invalidation, field-validation, read-modify-write and reset checks. This is
not a GPU rendering or job-completion implementation; original post-startup
pixels and graphics service survival still require a cold-run acceptance
check beyond the original crash time, not just Phone's earlier startup.

The next `hmi-domain-bluez-20261201-bb` run passed the initial three
Home/Media cycles but was also rejected: initialization advanced past the
MMU-control write and faulted at the unsupported topology register. Static
inspection of the original faulting routine identifies a bounded 64-word
`PTOP_DEVICE_INFO` enumeration, not a timeout diagnostic. The same opt-in
engine-init subset now provides the documented read-only GR/CE2 topology
on runlist 0/PBDMA 0, with interrupt/reset enums matching their MC bits;
unused table entries are invalid. No execution commands or completions
are synthesized. A seventh focused qtest checks all entries, write
rejection and reset stability. The original guest's diagnostic connection
also stalled during this run; that observation is not graphics acceptance.

`hmi-domain-bluez-20261201-bc` advanced through topology discovery, then
faulted on the original BAR1 coherence read at offset `0x1000`. The existing
BAR1 page walker had been reachable only under the broad permissive switch.
The engine-init profile now permits real, mapped linear BAR1 CPU accesses
while the memory engine is released, without enabling permissive fallback.
Walks read the current guest instance block, PDE and PTE each time, honor
4 KiB/64 KiB/128 KiB page sizes and read/write permissions, reject unsupported
surface kinds, and report page-table transaction errors instead of treating
failed reads as zero-valued entries. Data accesses use explicit little-endian
loads/stores and stop while the GPU is reset or clamped. An eighth qtest
verifies actual RAM read/write coherence, PTE replacement plus invalidation,
permissions, invalid mappings and memory-engine/reset gating. A ninth qtest
routes the instance block, GPU page tables and data through the real Tegra
SMMU path, including rewritten mappings and denied accesses.

`hmi-domain-bluez-20261201-bd` advanced through the original BAR1 coherence
sequence and reached the next missing configuration register,
`FIFO_BAR1_BASE` (`0x2254`). This run was rejected when that write faulted,
not counted as a display fix. The engine-init subset now stores its documented
28-bit USERD page pointer and valid bit, with existing FIFO reset/gating and
reserved-field validation; it does not execute USERD work. All nine focused
GPU tests pass. Native GPU command execution and extended HMI acceptance
remain separate requirements.

`hmi-domain-bluez-20261201-be` then reached MC interrupt configuration and
faulted at `MC_INTR_MASK_1` (`0x644`): those common controller registers
were incorrectly gated by the optional PMU-firmware protocol experiment.
The engine-init subset now exposes both MC interrupt masks/enables and
actual pending status independently, while leaving PMU firmware emulation
disabled. A tenth GPU qtest checks enable validation, both masks, reset
semantics and the absence of invented interrupts. All rejected cold runs
above were shut down with their owned controller/helpers exiting zero.

Private iteration now also probes a real read/write open of the original
`/dev/nvhost-gpu` once guest control becomes available. This can expose
initialization faults before Phone's unrelated startup timeout, rather
than waiting a fixed interval. It does not force any domain, complete any
GPU job or replace the original resource manager. This hardware probe is
not the final acceptance gate: the original graphics process must still
survive beyond the old crash time with visible, reversible native HMI
navigation and enabled watchdogs.

The early original-driver probe in `hmi-domain-bluez-20261201-bf` exposed
an unsupported SLCG write (`0x4041f4 = 0x03fffffe`) at guest 56 seconds.
The original resource manager died and the real device open failed. This
was a rejected diagnostic run; its baseline observer and run controller
exited nonzero, although all owned guest/controller helpers shut down.

The four original GR/performance clock- and power-gating configuration
tables were compared numerically against the
[public GK20A gating register list](https://raw.githubusercontent.com/kfractal/nvgpu/master/gk20a/gk20a_gating_reglist.c):
all 246 rows match, representing 245 distinct addresses. Engine-init
now retains configuration at these addresses. Supported bits are
the union of the production/disable profile values, not a claim to model
every silicon field. Other bits, sub-word accesses and unlisted registers
remain rejected. These controls do not generate automatic power gating,
interrupts, firmware responses or GPU execution/completion. Configuration
survives individual MC engine-enable changes and clears on full GPU,
CAR and power-gate resets. An eleventh GPU qtest checks representatives
of all four profiles, independent register retention, opt-in isolation,
bad bits/access widths and each full-reset path. All eleven focused GPU
qtests pass; real original-driver initialization and visual HMI acceptance
remain required separately.

`hmi-domain-bluez-20261201-bg` advanced beyond the previous SLCG fault,
then faulted reading THERM engine clock control (`0x20200`). The full
original helper configures GR and CE2 clock/power policy and clears the
FECS/HUBMMU idle filters. The corresponding four documented THERM
registers (`0x20200`, `0x20204`, `0x20288`, `0x2028c`) now retain their
supported fields with the same full-reset behavior; unlisted engine
indices remain rejected. The clock-configuration qtest also covers all
four registers.

`hmi-domain-bluez-20261201-bh` advanced through this helper and faulted
writing `GR_GPFIFO_CTL` (`0x400500 = 0x10001`), which configures GR FIFO
access and semaphore access, not interrupt enable. Engine-init now
retains these two control bits and the separate `GR_INTR_EN` register
(`0x40013c`). `GR_INTR` acknowledges/readbacks the actual empty pending
state; neither enabling access nor clearing interrupts executes work.
These GR controls require PGRAPH reset release and clear on PGRAPH,
CAR, power-gate and machine resets. A twelfth GPU qtest checks these
paths, rejected reserved bits and sub-word writes, opt-in isolation,
and absence of invented GR/MC interrupts. All twelve GPU qtests pass.

Both `bg` and `bh` were rejected at the real early GPU-open gate around
guest 56 seconds. Their now-obsolete baseline observers were explicitly
terminated, so the observers/run controllers exited nonzero; the owned
guest, BlueZ, DSP, subcpu and CAN helpers shut down normally. Neither
run is extended HMI/display acceptance.

`hmi-domain-bluez-20261201-bi` advanced through the GR access/interrupt
controls, then faulted at the next actual initialization command:
`GR_SCC_INIT` (`0x40802c = 1`, SCC RAM initialization). This is not an
ordinary retained configuration register and is deliberately still
rejected. The original resource manager died at guest 56 seconds and the
real GPU open failed. Stopping the obsolete baseline observer caused the
paired controller to terminate the owned guests/helpers; the controller
exited nonzero, not as successful acceptance. Its interrupted diagnostic
transaction is retained as evidence and the closed run must not be reused.
No live graphics-survival or full HMI acceptance is claimed.

A separate private CPU-only bench experiment is selected explicitly with
`MH2P_CPU_ONLY_GPU_BENCH=1` alongside the existing live HMI bench profile.
It adds a small QNX namespace guard, not a patch to an original firmware
binary. After original NVRM startup, the guard attaches before the original
`/dev/nvhost-gpu` endpoint and rejects opens with `ENODEV`; startup waits for
its actual namespace-attachment readiness. Other display/memory endpoints,
original service dependencies and watchdogs are unchanged. This rejects an
unsupported capability rather than acknowledging GPU work or inventing
initialization, readiness or completion. It is not full GPU emulation and
cannot count as a successful native GPU-open test.

The private early-open probe has a separate explicit CPU-only policy:
it requires a real failed open, the guest's `ENODEV` error, a logged
guard rejection and the original NVRM process still alive. Unexpected
successful opens, other errors, absent guards and dead original processes
all fail; eight probe regression tests cover these distinctions. Cold
visual testing beyond the old crash time is still required before treating
this workaround as usable for HMI-mod testing.

The first guarded cold run, `hmi-domain-bluez-20261201-bj`, verified the
real `ENODEV` rejection at guest 56 seconds with original NVRM still alive,
and passed all three original visible Home/Media touch cycles. The startup
resource addition uses the existing ImageFS builder, including necessary
XIP physical-address relocation, rather than modifying original driver
logic. Extended survival and navigation after Phone startup are tested
separately; the initial cycles alone do not establish that result.

The extended `bj` observation initially hit its host-time bound at guest
113 seconds with original NVRM still alive. It was resumed on the same
running guest, not rebooted: at guest 139 seconds it verified 1,950,297
nonzero framebuffer bytes, 772,260 changed pixels, and visible native
Phone-attempt-to-Home-to-Media navigation beyond the former graphics
crash. Final health at guest 199 seconds still showed original NVRM and
the guard alive, with three real rejected GPU opens. Enabled watchdog and
task22 checks passed, and the owner, baseline observer, BlueZ, DSP,
subcpu and both CAN helpers all exited zero on orderly shutdown.

Original startup also advanced naturally to `StartupFinished` at guest
141.620 seconds. Both original Settings bundles became ACTIVE without
the priority-start profile or a manual startup request. Real touch checks
rendered System and Date/Time with 225,819 and 358,708 changed pixels,
then returned visibly to Home/Media. This accepts the CPU-only workaround
for the tested original HMI presentation/navigation surfaces, not native
GPU execution or full vehicle functionality. Phone still renders the
real "Telephone was not installed" page and its AppPhone bundle remains
RESOLVED; Phone UI/pairing and Settings backend adjustments are not
accepted.

The private convenience launcher selects this explicit bench profile:

```sh
bash "$PRIVATE/run_hmi_cpu_only_bench.sh" UNIQUE_RUN_NAME
```

Here `PRIVATE` is the local session helper directory. Existing options,
including `--hmi-java-overlay=/absolute/path/to/overlay.jar`, are forwarded
without changing the original Java-overlay workflow. Future functional
results explicitly include the CPU-only profile's limitation/provenance
record. Twelve GPU qtests and 126 focused Python tests pass.

The original Phone startup gate is separate from the telephone backend's
domain state. `SystemServicesActivator` initializes disabled components
from `AppConfig`: Phone requires either available Bluetooth + Bluetooth
phone + Bluetooth activation policy 1, or an enabled/activated NAD.
Marking the component absent here explains why its bundle is never queued
and why the genuine "Telephone was not installed" page can coexist with
a started telephone backend.

The private, opt-in `MH2P_PHONE_BENCH_CODING=1` experiment requires the
CPU-only bench. After persistence startup and before original HMI startup,
it uses the original persistence reader/writer, preserving all unrelated
coding bytes. Diagnostic namespace 24354/key 1536 holds the 25-byte coding
record (Bluetooth availability/phone are byte 16 bits 0/2). An absent coding
record is deliberately kept absent: original `CodingImpl` defaults both
capabilities to true in that case, so inventing replacement vehicle coding
is unnecessary. Key 2867 holds the one-byte Bluetooth activation policy;
its original mapping feeds byte 6 of namespace 28442848/key 100.

The helper records preimages, supplies policy 1 as explicitly synthetic
bench configuration, and requires exact original raw readback plus the
original 90-byte composite's activation byte. Unexpected read/write
errors, sizes and composite mismatches fail rather than falling back.
This provisions configuration, not backend readiness, bundle states,
FECs or a paired telephone. It neither patches `AppConfig` nor bypasses
its original component/dependency scheduler. Every functional result
includes the synthetic fixture provenance and keeps Phone UI acceptance
false until separately tested.

Runs `bk` and `bl` were rejected before Java startup: the first exposed an
incorrectly early provisioning hook (before persistence startup), and the
second proved that original car coding was absent rather than zero-filled.
Their failure records are retained; neither is successful HMI acceptance.
The corrected `bm` run preserves the absent coding and has verified
policy 1 through the original raw and composite persistence interfaces.
The original AppPhone bundle and Phone guide component then started
naturally at guest 97 seconds. The actual screen changed from "Telephone
was not installed" (254) to "Starting Telephone" (253), but never reached
a usable Phone page during this observation. This is progress in original
startup, not Phone UI acceptance. At guest 115 seconds original NVRM was
alive with 1,949,655 nonzero framebuffer bytes and 784,782 changed pixels;
native Phone-attempt/Home/Media navigation remained reversible.
Original Settings again became ACTIVE naturally, and its real
System/Date-Time pages passed. Final health at guest 259 seconds retained
original NVRM and all watchdogs. Owner and all six managed helpers exited
zero on requested shutdown.

The read-only diagnosis allowlist additionally permits bounded
`getmodelvalue,APP_ID,MODEL_ID` requests. This exposes existing original
model inspection without enabling model setters or component-state
overrides, allowing the remaining Phone presentation gate to be traced
instead of assuming that an ACTIVE business bundle means a usable UI.
The exact wire name is verified from the original TCP implementation;
`getmodel` is not a supported alias and is rejected by the allowlist.
Existing hyphenated read-only state-machine getter names, such as
`getvalue,103,SM-0_statistics`, are also supported. The TCP client's
`model(app_id, model_id)` method preserves the original status/value
instead of substituting a ready value.

The same-guest `bo` trace verified the remaining Phone presentation guard
in original `SystemSMM`: both System choice 367 (`STATE_PHONE_CHOICE`) and
509 (`STATE_CONNECTIVITY_CHOICE`) must equal 1. The actual original
values were 1/status 1 and 0/status 0 respectively. Connectivity's
original component requires Phone-domain mask `0xE00`; the current native
backend reaches `0x6f1c0e` and still lacks bit `0x200`, owned by the
connection-manager module. Its Wi-Fi startup prerequisite `/tmp/uap0`
is not provided by the current emulated hardware. Phone therefore remains
on genuine `TEL_WAIT`/screen 253 even though AppPhone and its guide are
started. This is not a missing Java activation request, a graphics crash,
or proof that a telephone is usable. Neither the Wi-Fi readiness marker
nor the required mask is fabricated/relaxed.

The initial `bn` model probe interrupted its still-running Home/Media
baseline after the unsupported `getmodel` request timed out; its unresolved
transaction is retained and the stopped run is not acceptance. In `bo`,
model tracing was sequenced after the baseline. Inspection of the
original TCP archive identified the correct `getmodelvalue` wire name.
The unsupported request had stopped only the owned diagnostic client;
that helper was restarted, while the original HMI and guest remained
running. Correct model reads then succeeded on that same guest.
At guest 224 seconds original NVRM was still alive, the real Settings
System/Date-Time/return checks passed again, and final watchdog checks
passed. Requested shutdown stopped owner and all managed helpers with
exit zero. All 153 related Python tests pass. The scoped bench remains
usable for the verified presentation-mod surfaces; native Wi-Fi-backed
Connectivity and a usable Phone page remain unverified/unimplemented.

The subsequent `hmi-settings-controls-20261201-bp` run was rejected before
its input baseline: an asynchronous original process-monitor notice
arrived between the console reply marker and the separate `cat` of a
valid `getbundles` response. This was a diagnostic transport failure,
not evidence of an HMI failure or a successful Settings test.
`persistent_diagnosis_command()` now reads the response before emitting
the marker and value together in one `printf`. Failed reads still fail
explicitly; reply validation and the original request timeout remain
unchanged. Regression tests cover the observed notice timing, failed
reads, shell quoting, and invalid multiline requests. All 155 related
Python tests pass.

The corrected `hmi-settings-controls-20261201-bq` bench passed the three
original Home/Media cycles and the existing explicit, dependency-preserving
Settings startup/page check. Its baseline completed in 406 host seconds;
subsequent controls were tested on that same guest, without another cold
boot. The private `check_settings_language.py DIRECTORY` checker now
verifies a real, reversible Settings adjustment, starting on the original
System page in English (UK), with the Language dialog closed:

- Native RSTP input selects German in the original Language dialog.
- Original LanguageManager diagnosis (`getvalue,818,getHmiLanguage`)
  confirms `de_DE`, and the original persistence reader confirms the
  22-byte namespace 1101/key 10 record changed accordingly.
- The original transition completes and its progress popup disappears.
  Original popup lists may contain `[-1]`, which means no active popup;
  that sentinel is not a permanent progress dialog.
- Captured German text differs from the initial English content by
  70,997 pixels. Native input then selects English (UK) again.
- Original manager state returns to `en_GB`, all 22 persisted bytes
  exactly match their preimage, and the restored visible English content
  differs from the German frame by 70,997 pixels.

The checker attempts native rollback even when the changed-state visual
check fails, retains explicit failure evidence, and never writes backend
language values itself. It is an intentionally narrow 1920x720,
English/German coordinate profile, not a generic language automation API.
It preserves the original language manager's own 15-second transition
watchdog; this test does not establish navigation/TTS acknowledgments,
speech support, or audio output. Disabled Units and Date/Time format
controls remain disabled.

After rollback, native Home/Media navigation passed again, original
`devg-nvrm` remained alive, both unsupported GPU opens had returned real
`ENODEV`, and final enabled-watchdog checks passed. All 164 related Python
tests pass, including the new language parser, popup-sentinel, visual
failure/rollback, persistence mismatch, and final-watchdog failure cases.
Detailed scoped results and screenshots are retained under the run's
`settings-language-roundtrip/` directory. Full HMI readiness remains false;
the separate native Wi-Fi/Connectivity blocker is unchanged.

### Single-command private HMI-mod regression workflow

The private `run_hmi_mod_workflow.py` combines the proven checks instead
of requiring manual coordination of live owners, native inputs, and
cold rollback runs:

```sh
data=/path/to/private-data
scratch="$PWD"
private=/path/to/private-tools
python=/path/to/venv/bin/python3
original_hmi_jar="$data/mh2p-lsd.jar"
PYTHONPATH="$private:$scratch/tools/mh2p" "$python" \
    "$private/run_hmi_mod_workflow.py" my-unique-hmi-test "$original_hmi_jar"
```

This is a local experiment using the existing firmware, bench dependencies,
and private helpers; it does not install tooling or modify the original
firmware archive. It builds the fingerprint-checked one-byte hide-clock
overlay, then runs three cold benches serially: original, modified, and
restored. Every bench retains original enabled-watchdog monitoring and
must pass three real Home/Media touch cycles, original Settings page
checks, and the original Phone UI regression. The workflow enables the
explicit original Wi-Fi startup and disposable Phone database profile
for all three runs. Phone acceptance checks original Phone,
Connectivity, AddressBook and disabled-Messaging model values before
and after three Phone/Home cycles, search/back and return to Media.
It requires the original Explorer process to remain running without
a restart, retains exact screen/pixel evidence, and verifies original
NVRM/JVM liveness after the Phone sequence. It never uses the failing
Bluetooth backend getter as a proxy for UI operation.

The known first-use language screen is cancelled through its native
Cancel button, only after checking its exact screen/state identifiers.
Active language must remain unchanged, and an unknown screen, repeated
wizard, unavailable provider or failed visual transition fails the
regression instead of receiving further blind input.

The restored bench additionally performs the original
English/German/English Settings control round trip, with active-language,
full persistence-preimage, popup-completion, and visual checks, then
returns to Home/Media through native input.

The existing Settings sidebar/System entry sequence is shared between
the page check and the workflow, rather than maintaining a second set
of navigation logic. Extra diagnostics are not issued until the original
baseline has completed. Boot readiness is polled against milestones with
a 900-host-second failure bound for the combined checks, not a fixed boot
sleep. Native Settings diagnosis uses the same bounded 60-second
transaction allowance as Phone, since an expired transaction cannot be
safely retried while the original request is unresolved. Only the
workflow-owned controller is terminated on failure; it unwinds its owned
guests/helpers. A controller that cannot stop is reported explicitly and
no subsequent bench is launched.

Each successful bench must close by requested shutdown and exit zero,
with its owner gone, before the next starts. The final clock comparison
checks all three closed runs, exact overlay installation, visible clock
removal/restoration on Home, System, Date/Time, Media, Phone selector and
Phone search surfaces, and byte-identical visible Settings
content. A failure at any stage stops the sequence and cannot produce
`workflow_verified: true`.

The command refuses unsafe prefixes and existing output, persistence-store,
or console-tee paths. Evidence is retained in
`$data/PREFIX-{original,modified,restored}` and the aggregate
`$data/PREFIX-workflow/result.json`; the latter starts false and is
updated after each stage. The workflow report deliberately keeps
`full_hmi_readiness_verified: false`, even when all scoped tests pass.
The CPU-only GPU guard, explicit bench power, and opt-in Bluetooth-phone
provisioning remain recorded limitations. This smoke fixture establishes
the mod-testing pipeline, not the correctness of arbitrary user mods or
unsupported GPU, Wi-Fi, speech, audio, Car, or Navigation functionality.

If a bench stage fails after earlier stages have completed, rerun the
same command with `--resume`. This is not a readiness bypass: it requires
the same original archive and exact fingerprinted fixture, verifies
previous owners are gone, and rechecks every completed stage's final
watchdog evidence, native navigation results, and requested shutdown.
It preserves the failed directory and its error in `failed_attempts`,
allocates a new `-retry-N` directory for the failed stage, and does not
repeat already verified cold boots. Active previous owners, changed
fixtures, incomplete intermediate stages, and a final visual-comparison
failure cannot be skipped using resume.

The initial `br` consolidation run exposed a real navigation assumption:
the original Settings app can remember its System page when reentered.
The workflow initially expected Settings main screen 17044 and timed out
when the real screen was already System 1100087. That attempt remains
failed evidence. The shared navigator now explicitly accepts the
remembered System page only for the workflow's reentry path; the existing
main/System/Date-Time page-regression path retains its original checks.
The failed owner/helpers were stopped, and only the restored stage was
retried after the two completed cold runs were revalidated.

The final `hmi-mod-workflow-20261201-br` aggregate passed with the original
and modified cold runs plus `restored-retry-1`. Their native
Home/Media/Settings baselines took 406.09, 447.42, and 408.25 host seconds.
The restored run then passed native English/German/English adjustment,
exact 22-byte persistence rollback, and final Home/Media input. Clock
glyph counts were 465/0/465 on Home and 380/0/380 on System, Date/Time,
and returned Media. Both visible Settings menu regions were byte-identical
across original/modded/restored captures. The modified PNG was additionally
decoded and checked against its PPM; a menu crop confirmed its text was
present despite an ambiguous full-image viewer display.

All accepted owners and managed helpers exited zero. Every recorded
owner/helper PID, including those from the retained failed attempt, was
confirmed gone. The aggregate contains `workflow_verified: true` and
`full_hmi_readiness_verified: false`, with the failed attempt preserved.
All 177 focused Python tests pass. No original watchdog, startup gate,
or backend-ready state was disabled/forced to obtain this result.

### Native Wi-Fi controller investigation (local experiment)

The `hmi-native-wifi-20261201-bs` bench established that the original
QWDI driver can mount against the existing BCM4359 endpoint and create
guest interfaces. The HMI bench did not start that driver automatically.
Registration was not proof of working Wi-Fi: the original `wl ap` getter
returned garbage, and the synthetic controller accepted unknown numeric
commands using an incorrect odd/even GET/SET heuristic.

The controller now implements explicit AP and frameburst GET/SET commands,
validates their scalar inputs, preserves separate AP state per interface,
and resets that state on controller boot. Known initialization settings
are recorded explicitly; unknown numeric commands return a logged
`BCME_UNSUPPORTED` instead of success. With no association, the BSSID
query returns `BCME_NOTASSOCIATED`. Onboard Wi-Fi BAR accesses no longer
require an unrelated RCC transport connection.

The firmware-free `/arm/mh2p/wifi-ioctl-state` qtest exercises the actual
PCIe windows, DMA request/completion rings, state changes, interface
separation, invalid lengths/values/indices, ring wraparound, unsupported
commands without response-buffer writes, and cold reset. It and eight
related PCIe/PLL qtests pass.

On the corrected `hmi-native-wifi-20261201-bt` bench, the original
Home/Media baseline passed. Captured original-console output shows
successful driver mounting, AP and frameburst `0 -> 1 -> 0` roundtrips,
and an explicit unsupported-channel error. However, the combined probe
exceeded the console's input-line limit and truncated its completion
token. The probe remains failed evidence, not an accepted native run.
Timeout diagnostics paused both guests; subsequent short requests failed,
including after an explicit resume. Both benches were shut down by request
and their owners/helpers exited zero.

Live `shell` and `rcc-shell` requests now reject commands exceeding 960
UTF-8 bytes before publication, leaving space for the transport marker
inside the 1024-byte console line. The private owner enforces the same
check. Split longer probes into shorter serialized requests. The focused
Python suite, including byte-boundary and pre-publication tests, passes
190 tests.

No Wi-Fi readiness markers were created and no Connectivity/domain state
was forced. The original Wi-Fi startup routine remains unwired. The model
still does not execute the downloaded radio firmware, receive wireless
frames, or provide a working AP. Its generic iovar handling, including
virtual-interface creation, remains incomplete. These changes do not
establish native Phone readiness or full HMI readiness.

The subsequent `hmi-native-wifi-20261201-bu` run used short serialized
requests and completed the native controller probe without transport
timeouts. Exact console sequences verified AP and frameburst
`0 -> 1 -> 0`, not merely successful setter exit codes. Original driver
output now reported `name:wl0.1, bsscfgidx[1]` rather than the previous
empty name and index -48. The original interface and controller both
reported the same configured virtual-interface MAC. No Wi-Fi readiness
markers were present; the original Home/Media baseline passed and all owned helpers exited
zero on requested shutdown.

That reply was traced against the original driver's unmodified
`qwdi_device_create_if_continue` at 0x1d5d4 and its iovar helper at
0x19590. The caller constructs a 20-byte version-zero creation structure
with interface type at offset 14 and radio index at offset 16, then
obtains its BSS index from the returned interface name. This local
structure is not proof of the transmitted values: the subsequent native
trace shows a padded 239-byte creation body and a `wl0.1` reply, not the
previously inferred `wl1.1`. The model preserves the radio index actually
received, stores per-interface MACs, and rejects malformed, unsupported,
or capacity-exhausted creation requests.

The next controller revision removes blanket iovar success as well:

- Known initialization scalars, event masks, and multicast lists retain
  their actual configured values and provide bounded readback.
- Country defaults come from the original board NVRAM.
- CLM chunks are validated and stored with bounded size, begin/end
  sequencing, and reset handling. Regulatory tables are **not**
  interpreted; storing bytes is not proof of working radio firmware.
- BSS role configuration is recorded, but attempts to enable a BSS
  return unsupported because the radio/data path is not implemented.
- Unknown iovars return explicit unsupported errors. The capability
  reply no longer advertises unsupported AP/STA/RSDB/radio features.

Firmware-free tests additionally cover the exact interface response,
MAC readback/isolation, invalid multicast MAC input, allocation limits,
event-mask roundtrip, configuration isolation, multicast-list readback,
NVRAM country layout, inactive BSS reporting, rejected BSS enable,
unknown/malformed iovars, and CLM upload sequencing/capacity/reset.
All eleven related Wi-Fi/PCIe/PLL qtests pass. This remains an idle
controller/control-protocol experiment, not functional wireless
networking, and it does not justify publishing native readiness markers.

The strict-model `hmi-native-wifi-20261201-bv` probe failed its native MAC
acceptance check; its passing firmware-free tests did not establish
native compatibility. Saved QEMU stderr exposed padded SET_VAR payloads:
`assoc_listen` contains 15 bytes after its name, `cur_etheraddr` contains
18, and `event_msgs` contains 17. Requiring exact scalar/MAC lengths
incorrectly rejected valid original-driver writes. These handlers now
require the field's minimum size, ignore transport padding, and continue
to reject truncated input without state mutation. Multicast lists
similarly use their validated count rather than the padded buffer length.

The original event subscription routine at 0x19758 explicitly builds
GET/SET requests from a **16-byte** mask into a 28-byte ioctl buffer
(0x19782 and 0x19aac). The model now uses that legacy mask size, not the
ioctl buffer capacity. Regression cases cover padded scalar, MAC,
multicast and event-mask writes, truncated requests, and a zero-filled
256-byte interface-creation ioctl. The original CLM upload in the failed
native run did pass validation and store all 4695 bytes in four chunks;
this still does not establish regulatory processing or radio operation.

The corrected `hmi-native-wifi-20261201-bw` run passed the original
Home/Media baseline and its short serialized native controller probe:

- The original driver mounted successfully and completed
  `dhd_preinit_ioctls` with `ret[0]`.
- Interface `wl0.1` and its configured virtual-interface MAC matched
  original-driver output and controller readback.
- AP and frameburst each read back exactly `0 -> 1 -> 0`.
- The original driver's nonzero 128-bit event mask survived a changed
  bit, exact readback, and exact rollback.
- Original `assoc_listen` read back `10`, and unsupported channel ioctl
  29 failed explicitly rather than returning success-shaped data.
- The HMI JVM and native resource manager remained present after these
  probes. No `/tmp/uap0`, `/tmp/uap1`, or `/tmp/mvloaded` was published.

This verifies the corrected native control protocol, not Phone readiness
or a working wireless data path. No radio/BSS readiness is fabricated.

The private `probe_native_wifi_fast.py` now isolates original-driver
testing from HMI startup. It boots only the diagnostic MMX, starts the
original resource/PCI/network services, mounts the original QWDI driver
and reads its virtual-interface MAC. Successful controls took 39--40
seconds, including clean QEMU shutdown, rather than a paired HMI boot.
It uses a storage snapshot and does not start RCC, the HMI, or a radio
network. Optional short commands reuse that boot. The initial isolated
attempt exposed a missing QNX pipe service; that dependency is now
started explicitly. Skipping the original PCIe initializer was tested
and failed, so it remains required.

The `hmi-native-wifi-20261201-bx` paired control verified native
administrative interface activation and rollback: bcm0 acquired its
original address and `UP,RUNNING` flags, while truthfully reporting
`status: no network`. No Wi-Fi readiness markers were published in that
control, and all owned processes exited zero after requested shutdown.

An opt-in private startup experiment, `MH2P_NATIVE_WIFI_STARTUP=1`,
requires the explicit CPU-only Phone bench. It restores the omitted
original network handoff only after the actual stack is running. The
handoff is extracted from the guest's original `main_stage2.1.sh`,
read back, compared byte-for-byte with the original source, and then
executed without changing the original file. It next calls the original
`start_wifi_driver`, with revision read from `/dev/nvsku/rev`, rather
than mounting the radio manually. The first paired attempt correctly
failed when its handoff hook did not run on the direct-owner path; the
hook was moved to the actual post-network startup path.

In `hmi-native-wifi-20261201-bz`, the original routine completed with
revision 202 and status zero. Both original administrative interfaces
were verified at their original addresses. Any `uap0`, `uap1`, and
`mvloaded` markers in this profile are written by that original routine,
not manually created by the launcher. These markers establish only the
original script's administrative startup, **not** functioning RF,
wireless traffic, BSS activation, or native Phone readiness. The opt-in
is not enabled by default. Four private startup-helper tests and all
88 shared PCIe/network evidence tests pass; the interface verifier now
checks the actual /24 subnet broadcast rather than hard-coding the
crossboard broadcast for Wi-Fi interfaces.

The same `bz` boot subsequently reached the original Phone known-device
selector (screen 2500164), after original connectionmanager and btstack
initialization/run succeeded. Three Phone/Home native RCC/RSTP input
round trips passed the existing exact-screen and 100,000 changed-content
pixel checks. The original "Search for new phone" action reached screen
2500165 ("Searching for phones", "No devices found"); a separate native
back/search round trip passed the same checks. This is verified Phone
**UI** operation, not verified Bluetooth discovery. No HCI inquiry was
observed in the retained trace, the Home tile still displayed "Starting
Telephone", and the Phone domain remained at `0x6f1e0e`.

An initial exploratory tap encountered the original first-use/language
wizard. It was cancelled, and English (UK) was restored through native
Settings, with settled language-manager state and original persistence
readback. No pre-wizard persistence record was captured, so exact
byte-for-byte rollback of that record is not claimed. A diagnosis
Settings-start request was correctly rejected by this profile's existing
allowlist; native sidebar navigation was used instead. The unrelated
navigation activation/GPS limitations remain.

`phone-native-ui-result.json` records this scope and the evidence paths.
Final original watchdog/health checks passed, Media was restored, and
all owned paired-bench processes exited zero after requested shutdown.
Pairing, calls, audio, wireless traffic, and full HMI readiness remain
unverified. Future private startup runs additionally require exact AP
and frameburst readbacks of 1 and all three original marker files; the
live-session identity includes the startup helper and original handoff
source. These stricter checks do not change the default-off opt-in.

The subsequent `hmi-native-phone-20261201-ca` investigation separated
the remaining Home telephone spinner from Wi-Fi startup. Original Phone
and Connectivity models were already ready; the Home tile also requires
AddressBook, whose original Explorer dependency repeatedly failed.
The diagnostic storage image had no `/mnt/adb`, the target of the
original `/var/app/explorer` symlink. Its partition numbering differs
from the factory layout: diagnostic partition 12 contains recovery, not
the factory encrypted AddressBook volume. Do not mount or format it as
an AddressBook database.

The private, explicit Phone bench now creates a separate **32 MiB
volatile RAM disk** using the original `create_ramdisk` helper before
application startup. It supplies only the original Explorer,
AddressBook and Search directories with their original 0755 permissions
and named owners; it rejects a pre-existing mount/device, records the
readback, and does not supply factory data or readiness flags.
`hmi-native-phone-20261201-cb` verified original Explorer running without
a restart, AddressBook model 350 naturally ready, and the Home telephone
tile displaying "Connect a phone" instead of "Starting Telephone".
Three subsequent native Phone/Home round trips, search/back and return
to Media passed. The original first-use wizard interrupted the first
attempt; native Cancel restored Home without changing English (UK),
and the interrupted attempt remains recorded as a failure.

That boot was nevertheless **rejected** by a deliberate late-driver
regression: read-only `mount` enumeration reproduced the original
NVRM SIGBUS at GPU SCC initialization. Rejecting only
`/dev/nvhost-gpu` was insufficient, even with opaque registration.
The captured live namespace also contained `/dev/nvhost-ctrl-gpu` and
`/dev/nvhost-as-gpu`. The private CPU-only guard now covers these
GPU-specific paths too, while leaving global `/dev/nvhost-ctrl` and
display paths untouched. This is explicitly unavailable GPU hardware,
not successful emulation of GPU execution. The `cc` cold boot verified
all three ordinary pathname opens were rejected with NVRM still alive,
but raw `mount` enumeration still killed NVRM, this time in another
Falcon initialization operation. These guards do **not** isolate every
direct driver connection.

The QNX `mount` reporting implementation traverses `/proc/mount` and
stats individual server-handle entries directly. Those requests bypass
ordinary device-path shadowing and can initialize unsupported hardware.
The reproduced failures therefore occurred during an explicit broad
hardware-enumerating diagnostic, not spontaneously during the accepted
Phone interaction sequence. For this CPU-only HMI workflow, inspect
specific mounted directories and filesystem information for known
paths instead; do not treat raw `mount` listing as a harmless filesystem
query. Full original GPU/multimedia hardware remains unsupported, and
the failed `ca`, `cb` and `cc` runs are not sustained-readiness evidence.
The functional checker now rejects recorded original NVRM termination,
requires direct original NVRM/JVM process evidence, and revokes a prior
baseline pass if later checks fail.

Native Bluetooth remains a separate limitation: original configuration
is invalid and the original provider reports no Bluetooth entitlement
entries. No entitlements are invented or checks bypassed. Phone UI
operation does not establish discovery, pairing, calls, audio or full
HMI readiness.

The final `hmi-native-phone-20261201-cd` cold boot passed the supported
CPU-rendered workflow: three Home/Media round trips, three Phone/Home
round trips, search/back and return to Media. All eleven Phone-workflow
transitions met the exact original screen IDs and 100,000 changed-content
pixel threshold. Original Explorer remained running with restart count
zero, AddressBook/Phone/Connectivity models were ready, and final original
NVRM/JVM and watchdog checks passed. Specific storage inspection with
`df -k /mnt/adb` and directory readback did not trigger unsupported
hardware initialization. All owned bench processes then exited zero
after requested shutdown. The original first-use wizard was cancelled
through native input without changing English (UK); interrupted attempts
are retained.

`phone-ui-result.json` is the scoped acceptance record. The optional
original Bluetooth-state getter raised an original Java
`NullPointerException`; this backend failure is explicitly retained,
not interpreted as Bluetooth readiness or ignored in full-HMI
acceptance. All 147 combined private Phone/startup/functional and shared
HMI-control/PCIe evidence tests pass. This remains a limited HMI-mod
bench, not a fully functional vehicle, wireless, audio or GPU emulator.

The subsequent `hmi-phone-mod-20261201-ce` workflow passed three cold
stages: original, clock-hidden overlay, and restored original. Every
accepted stage verified Home/Media, native Phone selector/search/back,
Settings, original NVRM/JVM health and enabled watchdogs, then shut down
all owned processes with status zero. The restored stage also completed
the original English/German/English Settings round trip. The aggregate
`hmi-phone-mod-20261201-ce-workflow/result.json` retains the earlier
failed attempts rather than replacing their evidence.

The combined regression exposed native diagnosis transactions taking
more than ten seconds. Settings screen transactions now have a bounded
60-second timeout; the full baseline has a 900-second failure deadline
with milestone polling, not an unconditional sleep. The original
first-use wizard can also arrive at a later transition boundary.
Automation cancels only its exact known screen/state, only once, verifies
unchanged language, and restores the interrupted source through checked
native transitions. Unexpected screens or repeated wizards still fail.

The visual comparison requires the clock present in the original and
restored captures and exactly zero clock pixels in the modified captures
on Home, System, Date/Time, Media return, Phone selector and Phone search.
Phone captures additionally require their screen-specific title and
non-empty body; a logical screen ID alone is insufficient during an
animation. The selector comparison uses the verified return frame before
leaving Phone, not an earlier entry-animation frame. Settings menu
content remains byte-identical across the clock-only modification.
The strengthened comparison passed again against all three retained
cold stages. The combined private/helper regression suite passes all
204 tests.

The stricter Phone renderer separately waits for the correct title/body
regions to remain identical for at least 0.5 host seconds, excludes the
clock and title spinner from that stability check, then reads the native
screen and captures again. Its first cold attempt,
`hmi-phone-render-20261201-cf`, correctly failed when the original
first-use wizard arrived during that final readback; it is retained as a
failed attempt and its owned guests were stopped. The same exact,
one-time language-preserving recovery now applies at that readback as
well as transition entry. The next retained attempt, `cg`, exposed the same
first wizard during a transition rather than at its entry or final
rendered check. Recovery now applies at each native screen readback:
restore the source before input, or the target after input. Each
restoration uses verified native transitions, unchanged language and
the same single-cancellation guard; unexpected or repeated wizards still
fail.

The final `hmi-phone-render-20261201-ch` cold boot passed that strengthened
acceptance on the actual clock-hidden HMI. All six principal Phone
captures had settled, screen-specific title/body content and exactly
zero clock pixels. The original first-use wizard was cancelled once
through native input with English (UK) preserved, and verified Phone
restoration produced one additional settled capture. The actual search
frame displayed the original "Searching for phones" title and "No devices
found" body, not an entry-animation frame. Original models, Explorer
without restart, NVRM/JVM and enabled watchdog checks passed. The observer
saved `phone-render-acceptance.json`, requested shutdown, and every owned
helper and owner exited zero; no owned guests remained. The final live
session records `control-closed` with stop reason `requested`.

Together these results establish the repeatable private HMI-mod testing
workflow, not complete PCM hardware emulation. Native GPU execution,
real Bluetooth discovery/pairing/calls, audio, wireless traffic and
vehicle/navigation services remain unsupported or unverified.
