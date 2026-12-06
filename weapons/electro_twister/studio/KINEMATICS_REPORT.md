# Electro Twister v0.2 — kinematic preflight report

The browser studio (`index.html`) and PAC3 auto-demo use the same intended motion envelope. Values below are weapon-local HU (Source Hammer units), +X toward the guide nose.

## Geometry and solved targets

| Quantity | Value | Check |
|---|---:|---|
| Fixed spring anchor | X = 5.25 HU | Remains invariant under spring scaling |
| Carriage ready center | X = 19.35 HU | Spring rest length = 14.10 HU |
| Carriage drawn/locked center | X = 7.80 HU | Pullback = 11.55 HU |
| Compressed spring scale | 0.180851 on local X | Gives 2.55 HU anchor-to-carriage length |
| Pusher face to rod base at lock | 0.12 HU | Positive clearance; rod base X = 8.40 HU |
| Rear to forward hand target | 1.65 → 12.00 HU | 10.35 HU grip spacing |
| Bolt visual feed | 0.72 HU | Separate from carriage's spring-driven path |

The spring OBJ contains its rest-pose geometry in X = 5.25–19.35 HU. Scaling it around OBJ origin would also move the rear end, so the PAC3 auto-demo adds the pivot correction `anchor_x * (1 - spring_scale_x)` to the spring part's position. Carriage translation and spring scale are driven by the same time-based load envelope; the resulting transformed spring endpoint equals the carriage center.

## Cycle samples

| Time | Phase | Carriage X | Spring endpoint X | Spring scale X | Endpoint error |
|---:|---|---:|---:|---:|---:|
| 0.00 s | Ready / pull begins | 19.35 | 19.35 | 1.000 | 0.000 HU |
| 0.26 s | Pullback | 13.58 | 13.58 | 0.590 | 0.000 HU |
| 0.52 s | Locked | 7.80 | 7.80 | 0.181 | 0.000 HU |
| 1.20 s | Locked / rod feed | 7.80 | 7.80 | 0.181 | 0.000 HU |
| 2.88 s | Return | 13.57 | 13.57 | 0.590 | 0.000 HU |
| 3.14 s | Ready | 19.35 | 19.35 | 1.000 | 0.000 HU |

`studio/verify_kinematics.py` checks 3,201 samples across the 3.20-second cycle. Result: maximum spring endpoint error `1.776e-15 HU`; maximum fixed-anchor drift `8.882e-16 HU`; maximum transformed carriage-end error `3.553e-15 HU`. These are floating-point roundoff, effectively zero in the model.

## Scope of verification

This report validates the local geometry equations and output asset structure only. It does **not** test PAC3's in-game proxy interpreter, downloaded texture rendering, third-person hand IK, playermodel sequence availability, model-specific grip fit, GMod mounting or gameplay. A GMod/PAC3 session is still required for those checks.
