# Sekiro temporal upscaling investigation

Notes from a session on an M5 MacBook Air running Sekiro (DX11) through Wine, DXMT and the Highball launcher, 28 Nov 2026.

## Goal

Find out whether Sekiro, which has no native upscaler, exposes the data a **temporal** upscaler such as MetalFX temporal needs, so one could be hooked in through DXMT.

## Bottom line

- **Depth: available.** Depth32Float_Stencil8 at 1920x1080, plus extra copies kept from the previous frame.
- **Colour: probably available.** An RGBA16Float 1080p target written by the main geometry pass (likely HDR light accumulation). Not confirmed as the exact input to TAA.
- **Motion vectors: not found.** No dedicated velocity buffer in the G-buffer or elsewhere at render resolution, even with Motion Blur = High and Antialiasing = ON and the camera turning.
- **Jitter: not examined.** It lives in camera constants, not a texture.
- **Frame rate: would not improve.** The game is CPU-bound at roughly 45 fps (GPU about 10-14 ms of a 22 ms frame), and upscaling only reduces GPU work.

## What the frame looks like

A classic deferred renderer. The main geometry pass (about 584 commands) writes five colour targets plus depth, all 1920x1080:

| Target | Format | Looks like |
|---|---|---|
| Color 0 | RGB10A2 | normals |
| Color 1 | RGBA8 | material data |
| Color 2 | RGBA8 sRGB | albedo |
| Color 3 | RGBA8 | material data |
| Color 4 | RGBA16Float | HDR light accumulation |
| Depth + stencil | Depth32Float_Stencil8 | depth |

The frame totals 929 draw calls, 72 render passes, 10 compute passes and 9 blit passes. The final image is 3840x2160 from three MetalFX *spatial* scaler calls, with the UI already drawn (the correct place for spatial, the wrong place for temporal).

Shader names in the capture are hashes (for example `cs_5f5d01b2_...`), so nothing in the capture names a TAA or motion-blur pass.

## Why velocity looks absent

- Only two RG16Float textures exist in the first capture: texture 3932 (1080p) and 1994 (about quarter size). Xcode reported both as last bound about 19 s before the capture, so neither is used in that frame.
- In the second capture (settings on, camera turning) none of the 20 render-resolution textures shows a smooth two-channel pattern following camera motion. The ones that decode cleanly as half-floats have identical x and y.
- Three copies of the 1080p depth are kept, which is what an engine does when it **reprojects from depth and matrices**. So TAA and motion blur probably rebuild camera motion that way. This is an inference, not verified.
- A grey single-channel mask of the player character (outline or highlight) exists; it is not velocity.

## What a Sekiro hook would take

DXMT's NVNGX shim maps game DLSS calls to `IMTLD3D11ContextExt::TemporalUpscale` (`MTL_TEMPORAL_UPSCALE_D3D11_DESC`: colour, depth, motion vector, output, jitter offsets, exposure, reset flag), so the MetalFX call itself needs no DXMT fork. The game-side data is the problem:

1. Find or rebuild depth, pre-tonemap colour and jitter.
2. Build velocity from depth and the previous and current view-projection matrices. That covers camera motion only; the character, enemies and sword would get no motion vectors and would ghost.
3. Replace TAA, run before tone mapping, and keep the UI out of the upscale.

Verdict: poor return for Sekiro. It would likely look worse than the current spatial MetalFX in fights, and it would not raise fps.

## Better targets for temporal upscaling

A DX11 game that already ships DLSS, FSR 2+ or XeSS, where the engine supplies real motion vectors. Unverified: whether Highball's DXMT build includes the `nvngx` shim (its build hash is not in upstream DXMT history).

## Reusable technique

1. Highball env vars: `MTL_CAPTURE_ENABLED=1` and `DXMT_CAPTURE_EXECUTABLE=sekiro` (exe name without extension). Press **F10** in game. The `.gputrace` is saved next to the exe. Remove both variables for normal play.
2. Xcode: open the `.gputrace` and replay it. The Memory view lists every texture; its filter box accepts format names such as `rg16`. Double-click a texture, then the (i) icon shows its format and size.
3. Faster and scriptable: the `.gputrace` bundle holds raw texture contents at capture start (`MTLTexture-<id>-0-mipmap0-slice0`). Read the first width x height x bytes-per-pixel bytes, decode as the suspected format, and look at it. File IDs do not match Xcode's numbering. See [`tools/decode_texture.py`](tools/decode_texture.py).
4. Limits: the bundle may sit in a protected location (`~/Library/Application Support`) and may need copying into a normal folder to be read.

## Other findings

- DXMT spatial MetalFX: `DXMT_METALFX_SPATIAL_SWAPCHAIN=1`; factor `d3d11.metalSpatialUpscaleFactor`; frame cap `DXMT_CONFIG="d3d11.preferredMaxFrameRate=40;"`.
- 40 fps on a 120 Hz display gave even pacing.
- Fullscreen input lag was seen; windowed mode is always "Composited". The cause was not isolated.

## Open questions

- Jitter: does Sekiro jitter its projection for TAA?
- Exact input of the TAA pass, and where tone mapping and UI sit relative to it.
- Whether Highball's DXMT build has `nvngx`.
- Cause of the fullscreen input lag.

## Not included

The captures themselves and decoded texture images are left out on purpose: they contain the game's assets.
