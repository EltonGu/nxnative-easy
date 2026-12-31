# Trails in the Sky 2nd Chapter, Asian release (`0100E8B028B54000`)

Update 1.0.3a (v327680), SDK 21.4.4, NVN. It shares Nihon Falcom's engine with
[Trails in the Sky 2nd Chapter](../01007A2027548000/README.md) and
[Trails in the Sky 1st Chapter](../01002C9022770000/README.md). Modules `main`,
`subsdk0` (the SDK's movie player) and `sdk`. The cartridge image holds base v0,
update v327680 and 26 DLC; the extracted RomFS is 111,090 files, 23.5 GB. Its
11,340 shaders (11,322 GLSLC compiler outputs in `asset/nx/shader/*.nvn` and 18
in `main`) split, translate and build on the Mac.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x180000000`, `mem_alias 0xd8000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | the 1st Chapter layout for the SORA allocator cut: a 6 GB block with a 3.375 GiB alias region and a 2.125 GiB heap region; this build has not had the NSP script's heap check yet |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM declares 16 MB of system resource: virtual address memory |
| `depth_mode zero` | `game.tsv` | the engine calls `nvnDeviceSetDepthMode` with near = 0 at boot, as the 1.0.4 release does |
| `MATCH_CUTS`: SORA allocator reservation | [`patches.py`](patches.py) | lowers the allocator's 10.0x (11.27 GiB) address region to 2.75x (3.10 GiB) on iOS and restores 10.0x on the Mac; matches `main` `7e1de35b` at `0x6a11c4` |
| 7 cheat switches | `patches.py` | build-time switches for the source TXT's data-like effects (HP, EXP ×1024, support EXP ×1024, power attack, achievement, CP, EP) |

## Cheats

The source `7E1DE35BFA52F4A8.txt` has 12 sections. Seven effects are rebuilt as
pre-signed switches at their original instruction sites in [`patches.py`](patches.py):
`hp`, `exp` (the source instruction is LSL #10, 1024x, though the source label
says 10x), `support-exp` (also 1024x), `power-attack`, `achievement`, `cp` and
`ep`. The source's code cave at `0x72e680` and later lies outside the text
segment and is not used. Five source effects remain unadapted: the two
button-gated effects (hold ZL for items, hold R for chest locations), the
map teleport (multi-branch cave), the hold-L instant kill (button-gated cave)
and the master enable row. The seven switches were validated on the matching build on 2026-12-30 on
both Mac and iOS: enabled behavior and switch-off restoration passed. They are
production-ready (`ios-build-patch-ready` and `mac-data-ready`).

## Testing

- **Mac:** built on 2026-12-30 (app 24.9 GB; 11,340 Mac shaders; 2,295 prewarm
  rows, 3 files 162 MB). The seven cheat switches passed enabled behavior and
  switch-off restoration on the matching build.
- **iOS:** built as a split IPA + `romfs.img`; the seven cheat switches passed
  enabled behavior and switch-off restoration on the matching build.

## Open

- The seven cheat switches are validated for enabled behavior and switch-off
  restoration; full game progression, save/load and long-run coverage remain
  open.
- The memory layout and allocator cut are taken from the 1st Chapter and need
  broader confirmation here.
- Five source cheat effects remain unadapted (see [Cheats](#cheats)).
