#!/usr/bin/env python3
"""Numerically verify the browser preflight's slider/spring linkage."""
from __future__ import annotations

ANCHOR_X = 5.25
READY_X = 19.35
REST_LENGTH = READY_X - ANCHOR_X
DRAW_HU = 11.55
LOCK_X = READY_X - DRAW_HU
MIN_SCALE = (LOCK_X - ANCHOR_X) / REST_LENGTH
ROD_START_X = 8.40
PUSHER_HALF_LENGTH = 0.48
RIGHT_GRIP_X = 1.65
LEFT_GRIP_X = 12.00
CYCLE = 3.20


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def load_envelope(t: float) -> float:
    pull = clamp(t / 0.52, 0.0, 1.0)
    release = clamp((t - 2.62) / 0.52, 0.0, 1.0)
    return max(0.0, pull - release)


def state(t: float, draw_hu: float = DRAW_HU) -> dict[str, float]:
    load = load_envelope(t % CYCLE)
    slider_x = READY_X - draw_hu * load
    spring_scale = clamp((slider_x - ANCHOR_X) / REST_LENGTH, MIN_SCALE, 1.0)
    spring_end_x = ANCHOR_X + REST_LENGTH * spring_scale
    spring_origin_shift = ANCHOR_X * (1.0 - spring_scale)
    obj_anchor_after_xform = spring_origin_shift + spring_scale * ANCHOR_X
    obj_carriage_end_after_xform = spring_origin_shift + spring_scale * READY_X
    bolt_pulse = clamp((t - 1.03) / 0.14, 0.0, 1.0) - clamp((t - 1.34) / 0.14, 0.0, 1.0)
    bolt_x = ROD_START_X + 0.72 * bolt_pulse
    return {
        "load": load,
        "slider_x": slider_x,
        "spring_scale": spring_scale,
        "spring_end_x": spring_end_x,
        "spring_origin_shift": spring_origin_shift,
        "obj_anchor_after_xform": obj_anchor_after_xform,
        "obj_carriage_end_after_xform": obj_carriage_end_after_xform,
        "endpoint_error": slider_x - spring_end_x,
        "anchor_error": obj_anchor_after_xform - ANCHOR_X,
        "carriage_error": obj_carriage_end_after_xform - slider_x,
        "bolt_x": bolt_x,
    }


def main() -> None:
    samples = [0.0, 0.26, 0.52, 0.80, 1.20, 2.62, 2.88, 3.14, 3.20]
    print("t(s)  phase          sliderX  springX  scale   endpoint Δ  anchor Δ  boltX")
    for t in samples:
        s = state(t)
        label = "pull" if t < 0.52 else "locked" if t < 2.62 else "return" if t < 3.14 else "ready"
        print(f"{t:4.2f}  {label:8s}     {s['slider_x']:6.2f}   {s['spring_end_x']:6.2f}  "
              f"{s['spring_scale']:5.3f}    {s['endpoint_error']:+.3e}  "
              f"{s['anchor_error']:+.3e}  {s['bolt_x']:5.2f}")

    max_error = 0.0
    max_anchor_error = 0.0
    max_carriage_error = 0.0
    min_seen = 1.0
    max_seen = 0.0
    for i in range(3201):
        t = i * CYCLE / 3200
        s = state(t)
        max_error = max(max_error, abs(s["endpoint_error"]))
        max_anchor_error = max(max_anchor_error, abs(s["anchor_error"]))
        max_carriage_error = max(max_carriage_error, abs(s["carriage_error"]))
        min_seen = min(min_seen, s["spring_scale"])
        max_seen = max(max_seen, s["spring_scale"])
    locked_gap = ROD_START_X - (LOCK_X + PUSHER_HALF_LENGTH)
    hand_separation = LEFT_GRIP_X - RIGHT_GRIP_X

    assert abs(state(0)["slider_x"] - READY_X) < 1e-9
    assert abs(state(0.52)["slider_x"] - LOCK_X) < 1e-9
    assert abs(state(0.52)["spring_scale"] - MIN_SCALE) < 1e-9
    assert max_error < 1e-9, f"spring endpoint drift {max_error} HU"
    assert max_anchor_error < 1e-9, f"fixed spring anchor drift {max_anchor_error} HU"
    assert max_carriage_error < 1e-9, f"transformed spring end drift {max_carriage_error} HU"
    assert min_seen >= MIN_SCALE - 1e-9 and max_seen <= 1.0 + 1e-9
    assert abs(locked_gap - 0.12) < 1e-9
    assert abs(hand_separation - 10.35) < 1e-9

    print(f"\nPASS: 3,201 cycle samples; max spring endpoint error {max_error:.3e} HU; "
          f"anchor drift {max_anchor_error:.3e} HU; carriage-side transform error "
          f"{max_carriage_error:.3e} HU.")
    print(f"PASS: locked pusher/rod gap {locked_gap:.2f} HU; grip separation {hand_separation:.2f} HU; "
          f"spring scale range {min_seen:.3f}–{max_seen:.3f}.")
    print("Offline kinematics only — no PAC3/GMod runtime or playermodel hand-IK tested.")


if __name__ == "__main__":
    main()
