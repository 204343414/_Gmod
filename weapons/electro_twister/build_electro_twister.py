#!/usr/bin/env python3
"""Procedural blockout builder for a battery-powered PAC3 electro-twister launcher.

All geometry and animation here are game-only visual placeholders. The builder emits
simple OBJ meshes plus static and time-driven PAC3 outfits; it does not implement a
SWEP, real electrical design, projectile physics, damage, or collision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path


class Mesh:
    def __init__(self, name: str):
        self.name = name
        self.vertices: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.faces: list[tuple[int, int, int]] = []

    def v(self, p, uv=(0.5, 0.5)) -> int:
        self.vertices.append(tuple(float(x) for x in p))
        self.uvs.append(tuple(float(x) for x in uv))
        return len(self.vertices)

    def tri(self, a, b, c):
        self.faces.append((a, b, c))

    def quad(self, a, b, c, d):
        self.tri(a, b, c)
        self.tri(a, c, d)

    def box(self, center, size):
        """Add a box with face-local UVs so PAC3's base texture is visible on OBJ meshes."""
        cx, cy, cz = center
        sx, sy, sz = size
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        corners = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz),
        ]
        points = [(cx + x, cy + y, cz + z) for x, y, z in corners]
        b0, b1, b2, b3, t0, t1, t2, t3 = points
        uv_scale = 0.18  # about one 1K brushed-metal tile per 5.6 HU
        faces = [
            ((b0, b3, b2, b1), lambda p: ((p[0] - (cx - hx)) * uv_scale,
                                           (p[1] - (cy - hy)) * uv_scale)),
            ((t0, t1, t2, t3), lambda p: ((p[0] - (cx - hx)) * uv_scale,
                                           (p[1] - (cy - hy)) * uv_scale)),
            ((b0, b1, t1, t0), lambda p: ((p[0] - (cx - hx)) * uv_scale,
                                           (p[2] - (cz - hz)) * uv_scale)),
            ((b1, b2, t2, t1), lambda p: ((p[1] - (cy - hy)) * uv_scale,
                                           (p[2] - (cz - hz)) * uv_scale)),
            ((b2, b3, t3, t2), lambda p: ((p[0] - (cx - hx)) * uv_scale,
                                           (p[2] - (cz - hz)) * uv_scale)),
            ((b3, b0, t0, t3), lambda p: ((p[1] - (cy - hy)) * uv_scale,
                                           (p[2] - (cz - hz)) * uv_scale)),
        ]
        for face_points, project_uv in faces:
            idx = [self.v(point, project_uv(point)) for point in face_points]
            self.quad(*idx)

    def cyl_x(self, x0, x1, yc, zc, r0, r1=None, segs=16, cap=True):
        if r1 is None:
            r1 = r0
        ring0, ring1 = [], []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            ring0.append(self.v((x0, yc + r0 * ca, zc + r0 * sa), (i / segs, 0)))
            ring1.append(self.v((x1, yc + r1 * ca, zc + r1 * sa), (i / segs, 1)))
        for i in range(segs):
            j = (i + 1) % segs
            self.quad(ring0[i], ring0[j], ring1[j], ring1[i])
        if cap:
            c0 = self.v((x0, yc, zc))
            c1 = self.v((x1, yc, zc))
            for i in range(segs):
                j = (i + 1) % segs
                self.tri(c0, ring0[j], ring0[i])
                self.tri(c1, ring1[i], ring1[j])

    def cyl_z(self, z0, z1, xc, yc, r0, r1=None, segs=12, cap=True):
        if r1 is None:
            r1 = r0
        ring0, ring1 = [], []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            ring0.append(self.v((xc + r0 * ca, yc + r0 * sa, z0), (i / segs, 0)))
            ring1.append(self.v((xc + r1 * ca, yc + r1 * sa, z1), (i / segs, 1)))
        for i in range(segs):
            j = (i + 1) % segs
            self.quad(ring0[i], ring0[j], ring1[j], ring1[i])
        if cap:
            c0 = self.v((xc, yc, z0))
            c1 = self.v((xc, yc, z1))
            for i in range(segs):
                j = (i + 1) % segs
                self.tri(c0, ring0[i], ring0[j])
                self.tri(c1, ring1[j], ring1[i])

    def tube_path(self, points, radius, segs=8, cap=True):
        if len(points) < 2:
            return
        rings = []
        p_arr = [tuple(float(v) for v in p) for p in points]
        for i, p in enumerate(p_arr):
            p_prev = p_arr[max(0, i - 1)]
            p_next = p_arr[min(len(p_arr) - 1, i + 1)]
            tangent = [p_next[k] - p_prev[k] for k in range(3)]
            norm = math.sqrt(sum(v * v for v in tangent)) or 1.0
            tangent = [v / norm for v in tangent]
            ref = (1.0, 0.0, 0.0) if abs(tangent[0]) < 0.8 else (0.0, 1.0, 0.0)
            u = [tangent[1] * ref[2] - tangent[2] * ref[1],
                 tangent[2] * ref[0] - tangent[0] * ref[2],
                 tangent[0] * ref[1] - tangent[1] * ref[0]]
            un = math.sqrt(sum(v * v for v in u)) or 1.0
            u = [v / un for v in u]
            w = [tangent[1] * u[2] - tangent[2] * u[1],
                 tangent[2] * u[0] - tangent[0] * u[2],
                 tangent[0] * u[1] - tangent[1] * u[0]]
            wn = math.sqrt(sum(v * v for v in w)) or 1.0
            w = [v / wn for v in w]
            ring = []
            for j in range(segs):
                a = 2 * math.pi * j / segs
                q = tuple(p[k] + radius * (math.cos(a) * u[k] + math.sin(a) * w[k]) for k in range(3))
                ring.append(self.v(q, (j / segs, i / max(1, len(p_arr) - 1))))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for j in range(segs):
                j2 = (j + 1) % segs
                self.quad(rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j])
        if cap:
            c0 = self.v(p_arr[0])
            c1 = self.v(p_arr[-1])
            for j in range(segs):
                j2 = (j + 1) % segs
                self.tri(c0, rings[0][j2], rings[0][j])
                self.tri(c1, rings[-1][j], rings[-1][j2])

    def helix_x(self, x0, x1, yc, zc, orbit_r, tube_r, pitch, phase=0.0,
                steps_per_turn=14, tube_segs=7, direction=1.0):
        turns = max(0.1, (x1 - x0) / pitch)
        steps = max(8, int(math.ceil(turns * steps_per_turn)))
        omega = direction * 2 * math.pi / pitch
        rings = []
        centers = []
        for i in range(steps + 1):
            u = i / steps
            x = x0 + (x1 - x0) * u
            theta = phase + omega * (x - x0)
            c, s = math.cos(theta), math.sin(theta)
            p = (x, yc + orbit_r * c, zc + orbit_r * s)
            tangent = (1.0, -orbit_r * s * omega, orbit_r * c * omega)
            tn = math.sqrt(sum(v * v for v in tangent)) or 1.0
            t = tuple(v / tn for v in tangent)
            radial = (0.0, c, s)
            b = (t[1] * radial[2] - t[2] * radial[1],
                 t[2] * radial[0] - t[0] * radial[2],
                 t[0] * radial[1] - t[1] * radial[0])
            bn = math.sqrt(sum(v * v for v in b)) or 1.0
            b = tuple(v / bn for v in b)
            ring = []
            for j in range(tube_segs):
                a = 2 * math.pi * j / tube_segs
                q = tuple(p[k] + tube_r * (math.cos(a) * radial[k] + math.sin(a) * b[k]) for k in range(3))
                ring.append(self.v(q, (j / tube_segs, u)))
            rings.append(ring)
            centers.append(p)
        for i in range(len(rings) - 1):
            for j in range(tube_segs):
                j2 = (j + 1) % tube_segs
                self.quad(rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j])
        c0 = self.v(centers[0])
        c1 = self.v(centers[-1])
        for j in range(tube_segs):
            j2 = (j + 1) % tube_segs
            self.tri(c0, rings[0][j2], rings[0][j])
            self.tri(c1, rings[-1][j], rings[-1][j2])

    def u_channel_x(self, x0, x1, zc, inner_r, outer_r, slices=36, arc_steps=20):
        """Open-top half-tube guide: a U-channel cut away through the upper half."""
        angles = [math.pi + math.pi * j / arc_steps for j in range(arc_steps + 1)]
        inner, outer = [], []
        for i in range(slices + 1):
            u = i / slices
            x = x0 + (x1 - x0) * u
            inner_row, outer_row = [], []
            for j, a in enumerate(angles):
                cy, sz = math.cos(a), math.sin(a)
                inner_row.append(self.v((x, inner_r * cy, zc + inner_r * sz), (u, j / arc_steps)))
                outer_row.append(self.v((x, outer_r * cy, zc + outer_r * sz), (u, j / arc_steps)))
            inner.append(inner_row)
            outer.append(outer_row)
        for i in range(slices):
            for j in range(arc_steps):
                self.quad(outer[i][j], outer[i + 1][j], outer[i + 1][j + 1], outer[i][j + 1])
                self.quad(inner[i][j + 1], inner[i + 1][j + 1], inner[i + 1][j], inner[i][j])
        # End caps close the wall thickness, leaving the top open.
        for j in range(arc_steps):
            self.quad(inner[0][j], outer[0][j], outer[0][j + 1], inner[0][j + 1])
            self.quad(inner[-1][j + 1], outer[-1][j + 1], outer[-1][j], inner[-1][j])
        # Narrow lips on the two open edges.
        self.quad(inner[0][0], outer[0][0], outer[-1][0], inner[-1][0])
        self.quad(inner[-1][-1], outer[-1][-1], outer[0][-1], inner[0][-1])

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            f.write(f"# Procedural blockout mesh: {self.name}\n")
            f.write("# Local axes: +X = guide forward, +Y = lateral, +Z = up\n")
            f.write(f"o {self.name}\n")
            for x, y, z in self.vertices:
                f.write(f"v {x:.5f} {y:.5f} {z:.5f}\n")
            for u, v in self.uvs:
                f.write(f"vt {u:.5f} {v:.5f}\n")
            for a, b, c in self.faces:
                f.write(f"f {a}/{a} {b}/{b} {c}/{c}\n")
        return len(self.vertices), len(self.faces)


def build_meshes(asset_dir: Path):
    asset_dir.mkdir(parents=True, exist_ok=True)
    stats = {}

    # Fixed frame / stock / rails. PAC3 applies the CC0 brushed-metal base map via Material3D.
    m = Mesh("electro_twister_frame")
    m.box((13.0, 0.0, -1.28), (27.0, 3.35, 0.55))
    m.box((3.0, 0.0, 0.05), (6.2, 4.0, 2.25))
    m.box((7.7, 0.0, 0.18), (5.5, 2.6, 1.05))
    # Long outer side rails and lower guards.
    for sy in (-1.0, 1.0):
        y = 2.04 * sy
        m.box((15.5, y, 0.88), (21.0, 0.34, 0.46))
        m.box((15.5, y, -0.93), (21.0, 0.34, 0.42))
        m.box((15.5, y, -1.42), (21.0, 0.20, 0.18))
    # Cross braces for the four spring limbs.
    for x in (4.75, 19.35, 24.7):
        m.box((x, 0.0, 1.02), (0.55, 4.25, 0.34))
        m.box((x, 0.0, -1.06), (0.55, 4.25, 0.34))
    # Receiver side panels and battery cradle supports.
    m.box((3.8, -1.95, 0.3), (4.0, 0.24, 1.75))
    m.box((3.8, 1.95, 0.3), (4.0, 0.24, 1.75))
    m.box((2.25, 0.0, 1.27), (4.1, 2.35, 0.18))
    m.box((2.25, 0.0, 2.83), (4.1, 2.35, 0.14))
    # Front shroud frame, cut open around the guide rather than capped.
    m.box((26.5, 0.0, 0.92), (0.75, 2.8, 0.24))
    m.box((26.5, 0.0, -0.60), (0.75, 2.8, 0.24))
    m.box((26.5, -1.26, 0.16), (0.75, 0.24, 1.55))
    m.box((26.5, 1.26, 0.16), (0.75, 0.24, 1.55))
    # Rear grip and front foregrip (static visual handles).
    m.box((1.65, 0.0, -2.22), (2.15, 1.30, 1.95))
    m.box((1.65, 0.0, -3.12), (1.45, 1.12, 0.30))
    m.box((12.0, 0.0, -2.14), (1.65, 1.20, 1.75))
    m.box((12.0, 0.0, -2.96), (1.15, 1.02, 0.26))
    # Small upper bridge above the rail at rear, leaving the half-cut channel visible.
    m.box((5.3, 0.0, 1.47), (2.0, 1.25, 0.22))
    stats["frame.obj"] = m.save(asset_dir / "frame.obj")

    # Four visible spring limbs: two mirrored upper/lower coils on each side.
    # Their entire rest-pose envelope is x=5.25..19.35 HU. PAC3 scales this mesh
    # along local +X and offsets its origin by anchor*(1-scale), keeping x=5.25 fixed
    # while the moving collars compress onto the carriage at x=7.80 HU.
    springs = Mesh("four_spring_limbs")
    spring_centers = [(-1.42, 1.10), (1.42, 1.10), (-1.42, -0.95), (1.42, -0.95)]
    for y, z in spring_centers:
        springs.cyl_x(5.25, 19.35, y, z, 0.095, segs=10)
        springs.helix_x(5.55, 19.05, y, z, 0.215, 0.070, 0.95,
                        phase=0.0 if y < 0 else math.pi, steps_per_turn=12, tube_segs=7)
        springs.cyl_x(5.25, 5.65, y, z, 0.29, segs=12)
        springs.cyl_x(18.95, 19.35, y, z, 0.29, segs=12)
        # Thin bands read as fixed and carriage-side spring sockets.
        springs.cyl_x(5.40, 5.52, y, z, 0.32, segs=12)
        springs.cyl_x(19.08, 19.20, y, z, 0.32, segs=12)
    stats["spring_arms.obj"] = springs.save(asset_dir / "spring_arms.obj")

    # Half-cut rifled guide. The internal spiral has the same 1.35 HU pitch as the bolt rib.
    guide = Mesh("half_cut_rifled_guide")
    guide.u_channel_x(5.25, 26.4, 0.22, 0.40, 0.57, slices=42, arc_steps=18)
    guide.helix_x(5.65, 26.0, 0.0, 0.22, 0.365, 0.032, 1.35,
                  phase=0.0, steps_per_turn=16, tube_segs=7)
    # External top lips emphasize the open, half-sectioned rail.
    for y in (-0.55, 0.55):
        guide.cyl_x(5.25, 26.4, y, 0.22, 0.07, segs=10)
    stats["guide_rail.obj"] = guide.save(asset_dir / "guide_rail.obj")

    # Moving cross-yoke and pusher. Vertices are in the same full-device local
    # coordinate system as the fixed frame so every model2 can share one hand mount.
    sx, sz = 19.35, 0.22
    slider = Mesh("moving_carriage_yoke")
    slider.box((sx, 0.0, sz), (0.52, 5.35, 0.52))
    slider.box((sx + 0.20, 0.0, sz + 0.28), (0.72, 1.25, 0.42))
    slider.cyl_x(sx + 0.30, sx + 0.48, 0.0, sz, 0.48, segs=16)
    for sy in (-1.0, 1.0):
        for zsign in (-1.0, 1.0):
            slider.box((sx, 1.42 * sy, sz + 0.96 * zsign), (0.58, 0.48, 0.60))
        # Twin handle loops are simplified to sturdy grips, not hand-rigged.
        slider.box((sx, 2.28 * sy, sz - 1.02), (0.60, 0.44, 1.10))
        slider.box((sx, 2.28 * sy, sz - 1.56), (0.78, 0.58, 0.28))
    stats["slider.obj"] = slider.save(asset_dir / "slider.obj")

    # Visual tungsten slug: local origin is the rear center of the rod so its
    # axial spin proxy rotates the matching spiral without orbiting the weapon.
    rod = Mesh("tungsten_spiral_rod")
    rod.cyl_x(0.0, 4.95, 0.0, 0.0, 0.235, segs=18)
    rod.cyl_x(0.0, 0.22, 0.0, 0.0, 0.34, segs=16)
    rod.cyl_x(4.75, 5.28, 0.0, 0.0, 0.235, 0.045, segs=18)
    rod.helix_x(0.18, 4.72, 0.0, 0.0, 0.315, 0.055, 1.35,
                phase=0.0, steps_per_turn=20, tube_segs=8)
    stats["tungsten_rod.obj"] = rod.save(asset_dir / "tungsten_rod.obj")

    # 2S 18650 blockout from the CC0 reference envelope (41 x 21.5 x 65.4 mm).
    # 1 mm = 0.05249 GMod HU. The actual mesh below is newly generated and unbranded.
    HU_PER_MM = 0.05249
    pack_x = 65.4 * HU_PER_MM
    pack_y = 41.0 * HU_PER_MM
    pack_z = 21.5 * HU_PER_MM
    cell_d = 18.6 * HU_PER_MM
    cell_pitch = 19.5 * HU_PER_MM
    x0, x1 = 0.58, 0.58 + pack_x
    zc = 2.19
    yhalf = cell_pitch / 2.0

    case = Mesh("battery_pack_2s_18650_case")
    case.box(((x0 + x1) / 2, 0, zc - pack_z / 2 + 0.07), (pack_x, pack_y, 0.14))
    case.box(((x0 + x1) / 2, -pack_y / 2 + 0.07, zc), (pack_x, 0.14, pack_z))
    case.box(((x0 + x1) / 2, pack_y / 2 - 0.07, zc), (pack_x, 0.14, pack_z))
    case.box((x0 + 0.06, 0, zc), (0.12, pack_y, pack_z))
    case.box((x1 - 0.06, 0, zc), (0.12, pack_y, pack_z))
    for x in (x0 + 0.52, x0 + pack_x / 2, x1 - 0.52):
        case.box((x, 0, zc + pack_z / 2 - 0.055), (0.13, pack_y, 0.11))
    stats["battery_case.obj"] = case.save(asset_dir / "battery_case.obj")

    cells = Mesh("battery_cells_2s_18650")
    cell_r = cell_d / 2 * 0.94
    for y in (-yhalf, yhalf):
        cells.cyl_x(x0 + 0.10, x1 - 0.10, y, zc, cell_r, segs=18)
        # Simplified insulating end band and top cap, with no copied brand label.
        cells.cyl_x(x0 + 0.12, x0 + 0.23, y, zc, cell_r * 1.015, segs=18)
        cells.cyl_x(x1 - 0.23, x1 - 0.12, y, zc, cell_r * 1.015, segs=18)
    stats["battery_cells.obj"] = cells.save(asset_dir / "battery_cells.obj")

    contacts = Mesh("battery_contacts_2s_18650")
    for y in (-yhalf, yhalf):
        contacts.cyl_x(x0 + 0.02, x0 + 0.12, y, zc, cell_r * 0.35, segs=12)
        contacts.cyl_x(x1 - 0.12, x1 - 0.02, y, zc, cell_r * 0.35, segs=12)
    # A small visual connector block at the rear of the cartridge.
    contacts.box((x1 + 0.22, 0.0, zc), (0.38, 0.48, 0.40))
    contacts.box((x1 + 0.40, -0.12, zc + 0.23), (0.24, 0.10, 0.12))
    contacts.box((x1 + 0.40, 0.12, zc + 0.23), (0.24, 0.10, 0.12))
    stats["battery_contacts.obj"] = contacts.save(asset_dir / "battery_contacts.obj")

    # Small motor rotor centered on its own axis so it can spin in place.
    rotor = Mesh("visual_motor_rotor")
    rotor.cyl_x(-0.28, 0.28, 0, 0, 0.42, segs=16)
    rotor.cyl_x(-0.36, 0.36, 0, 0, 0.13, segs=12)
    for a in range(4):
        ang = math.pi * a / 2
        cy, sz = math.cos(ang), math.sin(ang)
        # Blades are small blockout paddles around the rotor hub.
        rotor.box((0.0, 0.27 * cy, 0.27 * sz), (0.16, 0.12, 0.42))
    stats["motor_rotor.obj"] = rotor.save(asset_dir / "motor_rotor.obj")

    # Fullbright status bar, three simple segments, positioned on the rear housing.
    led = Mesh("power_status_led")
    for i in range(3):
        led.box((4.10 + i * 0.30, 1.15, 2.78), (0.18, 0.12, 0.14))
    stats["status_led.obj"] = led.save(asset_dir / "status_led.obj")

    manifest = {
        "design": "Electro Twister / visual PAC3 launcher blockout",
        "version": "0.2-linked-springs-dual-grip",
        "axes": {"x": "guide forward", "y": "lateral", "z": "up"},
        "rifling_pitch_hu": 1.35,
        "visual_cycle_seconds": 3.2,
        "kinematics": {
            "spring_anchor_x_hu": 5.25,
            "carriage_ready_x_hu": 19.35,
            "carriage_lock_x_hu": 7.80,
            "spring_rest_length_hu": 14.10,
            "carriage_pullback_hu": 11.55,
            "spring_min_scale_x": round((7.80 - 5.25) / 14.10, 6),
            "spring_mesh_pivot_compensation": "anchor_x * (1 - spring_scale_x)",
            "endpoint_rule": "spring_end_x == moving_carriage_x, driven from the same load envelope",
            "pusher_to_rod_gap_at_lock_hu": 0.12,
            "rod_feed_travel_hu": 0.72,
        },
        "two_hand_grip": {
            "rear_grip_x_hu": 1.65,
            "forward_grip_x_hu": 12.00,
            "grip_separation_hu": 10.35,
            "pose_family": "AR2 / two-handed rifle holdtype sequence mapping",
        },
        "spine_recoil_degrees_peak": 1.2,
        "texture": {
            "asset": "ambientCG Metal 009 1K Color",
            "license": "CC0 1.0 Universal",
            "source": "https://ambientcg.com/view?id=Metal009",
            "pac3_use": "Color map plus Source phong/envmap; NormalGL and Roughness retained as source maps",
        },
        "battery_reference": {
            "type": "2S 18650 pack layout",
            "nominal_envelope_mm": [65.4, 41.0, 21.5],
            "license": "CC0 public domain reference; procedural blockout geometry generated here",
            "source": "https://www.innerscene.com/tools/library/3d-parts/2s-18650-pack-layout-33a77bb3",
        },
        "meshes": {name: {"vertices": v, "triangles": f} for name, (v, f) in stats.items()},
        "visual_only": True,
        "gameplay_logic": False,
    }
    (asset_dir.parent / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return stats, manifest


def sha_uid(outfit: str, name: str) -> str:
    return hashlib.sha256(f"{outfit}:{name}".encode("utf-8")).hexdigest()


def lua_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def vector(x, y, z) -> str:
    return f"Vector({x:.4f}, {y:.4f}, {z:.4f})"


def angle(p, y, r) -> str:
    return f"Angle({p:.3f}, {y:.3f}, {r:.3f})"


def add_vectors(a, b):
    return tuple(a[i] + b[i] for i in range(3))


def rotate_local_offset(angles, local):
    """Transform an OBJ-local offset into a PAC3 bone-local Position offset.

    Uses Source/GMod AngleVectors conventions; Angle(-90, 90, 0) preserves the
    mesh's +X guide axis as bone-local +Z for this first-pass hand mount.
    """
    p, y, r = (math.radians(v) for v in angles)
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    forward = (cp * cy, cp * sy, -sp)
    right = (-sr * sp * cy + cr * sy,
             -sr * sp * sy - cr * cy,
             -sr * cp)
    left = tuple(-v for v in right)
    up = (cr * sp * cy + sr * sy,
          cr * sp * sy - sr * cy,
          cr * cp)
    x, y_local, z = local
    return tuple(x * forward[i] + y_local * left[i] + z * up[i] for i in range(3))


def render_part(index: int, part: dict, depth: int = 0) -> str:
    tab = "\t" * depth
    out = [f"{tab}[{index}] = {{", f"{tab}\t[\"children\"] = {{"]
    for i, child in enumerate(part.get("children", []), start=1):
        out.append(render_part(i, child, depth + 2))
    out.append(f"{tab}\t}},")
    out.append(f"{tab}\t[\"self\"] = {{")
    props = part["self"]
    for key, raw in props.items():
        out.append(f"{tab}\t\t[{lua_quote(key)}] = {raw},")
    out.append(f"{tab}\t}},")
    out.append(f"{tab}}},")
    return "\n".join(out)


def material_part(outfit: str, name: str, texture_url: str, *,
                  phongboost: float = 1.5, phongexponent: float = 28.0,
                  envmaptint=(0.22, 0.25, 0.29)):
    """Create a PAC3 Material3D child for an OBJ model2 part."""
    props = {
        "ClassName": lua_quote("material_3d"),
        "Name": lua_quote(name),
        "UniqueID": lua_quote(sha_uid(outfit, name)),
        "MaterialOverride": lua_quote(""),
        "basetexture": lua_quote(texture_url),
        "bumpmap": lua_quote("null-bumpmap"),
        "color": "Vector(1, 1, 1)",
        "model": "true",
        "halflambert": "true",
        "phong": "true",
        "phongboost": f"{phongboost:.3f}",
        "phongexponent": f"{phongexponent:.3f}",
        "phongfresnelranges": "Vector(0.20, 0.55, 0.90)",
        "envmap": lua_quote("env_cubemap"),
        "envmaptint": vector(*envmaptint),
    }
    return {"self": props, "children": []}


def model_part(outfit: str, name: str, asset_url: str, *, color=(1, 1, 1),
               position=(0, 0, 0), angles=(0, 0, 0), scale=(1, 1, 1),
               bone="", root=False, no_lighting=False, proxy_children=None):
    uid = sha_uid(outfit, name)
    props = {
        "ClassName": lua_quote("model2"),
        "Name": lua_quote(name),
        "UniqueID": lua_quote(uid),
        "Model": lua_quote(asset_url),
        "ForceObjUrl": "true",
        "Position": vector(*position),
        "Angles": angle(*angles),
        "Scale": vector(*scale),
        "Color": vector(*color),
        "Alpha": "1",
        "NoCulling": "true",
        "NoLighting": "true" if no_lighting else "false",
    }
    if bone:
        props["Bone"] = lua_quote(bone)
    return {"self": props, "children": proxy_children or []}


def proxy_part(outfit: str, name: str, target_uid: str, variable: str, expression: str,
               expression_on_hide: str | None = None):
    props = {
        "ClassName": lua_quote("proxy"),
        "Name": lua_quote(name),
        "UniqueID": lua_quote(sha_uid(outfit, name)),
        "VariableName": lua_quote(variable),
        "Expression": lua_quote(expression),
        "OutputTargetPartUID": lua_quote(target_uid),
        "ResetVelocitiesOnHide": "true",
        "RootOwner": "true",
        "ZeroEyePitch": "true",
        "AffectChildren": "false",
        "Hide": "false",
        "IsDisturbing": "false",
    }
    if expression_on_hide is not None:
        props["ExpressionOnHide"] = lua_quote(expression_on_hide)
    return {"self": props, "children": []}


def make_outfit(out_dir: Path, url_prefix: str, demo: bool):
    mode = "auto_demo" if demo else "static"
    outfit_name = f"PAC3_Electro_Twister_v0_2_{mode}"
    prefix = url_prefix.rstrip("/")
    texture_url = f"{prefix}/textures/Metal009_Color.png"
    parts = []

    # The existing v0.1 right-hand transform is retained as the in-game baseline;
    # the web preflight solves the weapon-local layout but cannot replace a model-specific
    # GMod bone alignment check.
    root_position = (3.5, -0.8, -14.15)
    root_angles = (-90, 90, 0)
    root_bone = "right hand"
    frame = model_part(
        outfit_name, "ElectroTwister_Frame", f"{prefix}/frame.obj",
        position=root_position, angles=root_angles, bone=root_bone,
        color=(1.0, 1.0, 1.0),
        proxy_children=[material_part(outfit_name, "Mat_ElectroTwister_BrushedSteel",
                                      texture_url, phongboost=1.5, phongexponent=30)],
    )

    metal_specs = {
        "ElectroTwister_GuideRail": ("guide_rail.obj", 1.65, 38),
        "ElectroTwister_SpringArms_4x": ("spring_arms.obj", 1.15, 24),
        "ElectroTwister_MovingYoke": ("slider.obj", 1.45, 32),
        "ElectroTwister_TungstenSpiralRod": ("tungsten_rod.obj", 1.8, 44),
    }
    static_specs = [
        ("ElectroTwister_GuideRail", "guide_rail.obj", (1, 1, 1), False),
        ("ElectroTwister_SpringArms_4x", "spring_arms.obj", (1, 1, 1), False),
        ("ElectroTwister_BatteryCase_2S", "battery_case.obj", (0.13, 0.16, 0.19), False),
        ("ElectroTwister_BatteryCells_18650", "battery_cells.obj", (0.20, 0.39, 0.25), False),
        ("ElectroTwister_BatteryContacts", "battery_contacts.obj", (0.75, 0.45, 0.14), False),
    ]
    for name, asset, color, no_lighting in static_specs:
        children = []
        if name in metal_specs:
            _, phongboost, phongexponent = metal_specs[name]
            children.append(material_part(
                outfit_name, f"Mat_{name}", texture_url,
                phongboost=phongboost, phongexponent=phongexponent,
            ))
        parts.append(model_part(outfit_name, name, f"{prefix}/{asset}", color=color,
                                position=root_position, angles=root_angles, bone=root_bone,
                                no_lighting=no_lighting, proxy_children=children))

    rod_local_anchor = (8.40, 0.0, 0.22)
    rotor_local_anchor = (4.55, 0.0, 2.06)
    rod_position = add_vectors(root_position, rotate_local_offset(root_angles, rod_local_anchor))
    rotor_position = add_vectors(root_position, rotate_local_offset(root_angles, rotor_local_anchor))
    slider = model_part(
        outfit_name, "ElectroTwister_MovingYoke", f"{prefix}/slider.obj",
        color=(1, 1, 1), position=root_position, angles=root_angles, bone=root_bone,
        proxy_children=[material_part(outfit_name, "Mat_ElectroTwister_MovingYoke",
                                      texture_url, phongboost=1.45, phongexponent=32)],
    )
    rod = model_part(
        outfit_name, "ElectroTwister_TungstenSpiralRod", f"{prefix}/tungsten_rod.obj",
        color=(1, 1, 1), position=rod_position, angles=root_angles, bone=root_bone,
        proxy_children=[material_part(outfit_name, "Mat_ElectroTwister_TungstenRod",
                                      texture_url, phongboost=1.8, phongexponent=44)],
    )
    rotor = model_part(outfit_name, "ElectroTwister_MotorRotor", f"{prefix}/motor_rotor.obj",
                       color=(0.35, 0.52, 0.62), position=rotor_position,
                       angles=root_angles, bone=root_bone)
    led = model_part(outfit_name, "ElectroTwister_PowerStatus", f"{prefix}/status_led.obj",
                     color=(0.10, 0.78, 1.15), position=root_position,
                     angles=root_angles, bone=root_bone, no_lighting=True)
    parts.extend((slider, rod, rotor, led))

    # Use the common two-handed AR2 pose family so the right hand stays on the rear
    # grip and the left arm reaches toward the forward support. Sequence availability
    # varies by playermodel; the static PAC remains wearable if a custom model lacks one.
    holdtype_name = "HoldType_ElectroTwister_TwoHanded"
    holdtype = {
        "self": {
            "ClassName": lua_quote("holdtype"),
            "Name": lua_quote(holdtype_name),
            "UniqueID": lua_quote(sha_uid(outfit_name, holdtype_name)),
            "StandIdle": lua_quote("idle_ar2"),
            "Walk": lua_quote("walk_ar2"),
            "Run": lua_quote("run_ar2"),
            "CrouchIdle": lua_quote("crouch_idle_ar2"),
            "CrouchWalk": lua_quote("crouch_walk_ar2"),
            "AttackStandPrimaryfire": lua_quote("range_attack_ar2"),
            "AttackCrouchPrimaryfire": lua_quote("range_attack_ar2"),
            "ReloadStand": lua_quote("reload_ar2"),
            "ReloadCrouch": lua_quote("reload_ar2"),
            "Jump": lua_quote("jump_ar2"),
            "ActRangeAttack1": lua_quote("range_attack_ar2"),
            "Fallback": lua_quote("idle_all_01"),
            "Noclip": lua_quote("swimming_all"),
            "Air": lua_quote("jump_fall"),
            "Sitting": lua_quote("sit_rollercoaster"),
            "Override": "true",
            "IsDisturbing": "false",
        },
        "children": [],
    }
    parts.append(holdtype)

    if demo:
        p = "(timeex()%3.2)"
        draw_hu = 11.55
        anchor_x = 5.25
        ready_x = 19.35
        rest_hu = ready_x - anchor_x
        min_scale = (ready_x - draw_hu - anchor_x) / rest_hu
        slider_load = f"(clamp({p}/0.52,0,1)-clamp(({p}-2.62)/0.52,0,1))"
        slider_move = f"-{draw_hu:.2f}*{slider_load}"
        bolt_move = f"0.72*(clamp(({p}-1.03)/0.14,0,1)-clamp(({p}-1.34)/0.14,0,1))"
        spring_scale = (f"clamp(({ready_x:.2f}-{draw_hu:.2f}*{slider_load}-{anchor_x:.2f})/"
                        f"{rest_hu:.2f},{min_scale:.6f},1)")
        spring_shift = f"{anchor_x:.2f}*(1-({spring_scale}))"
        recoil_envelope = f"(clamp(({p}-1.02)/0.04,0,1)-clamp(({p}-1.16)/0.22,0,1))"
        recoil = f"-0.12*{recoil_envelope}"

        def position_expression(base, motion="0", recoil_expression=recoil):
            return (f"{base[0]:.4f},{base[1]:.4f},"
                    f"{base[2]:.4f}+({motion})+({recoil_expression})")

        def position_reset(base):
            return ",".join(f"{v:.4f}" for v in base)

        part_anchors = [
            ("ElectroTwister_Frame", root_position, "0"),
            ("ElectroTwister_GuideRail", root_position, "0"),
            ("ElectroTwister_SpringArms_4x", root_position, spring_shift),
            ("ElectroTwister_BatteryCase_2S", root_position, "0"),
            ("ElectroTwister_BatteryCells_18650", root_position, "0"),
            ("ElectroTwister_BatteryContacts", root_position, "0"),
            ("ElectroTwister_MovingYoke", root_position, slider_move),
            ("ElectroTwister_TungstenSpiralRod", rod_position, bolt_move),
            ("ElectroTwister_MotorRotor", rotor_position, "0"),
            ("ElectroTwister_PowerStatus", root_position, "0"),
        ]
        controls = []
        for part_name, anchor, travel in part_anchors:
            control_name = {
                "ElectroTwister_MovingYoke": "Proxy_AutoYoke_Position",
                "ElectroTwister_SpringArms_4x": "Proxy_SpringAnchorCompensation_Position",
                "ElectroTwister_TungstenSpiralRod": "Proxy_RodFeed_Position",
            }.get(part_name, f"Proxy_Recoil_{part_name}")
            controls.append(proxy_part(
                outfit_name, control_name, sha_uid(outfit_name, part_name),
                "Position", position_expression(anchor, travel), position_reset(anchor),
            ))
        controls.extend([
            proxy_part(outfit_name, "Proxy_SpringCompression_Scale",
                       sha_uid(outfit_name, "ElectroTwister_SpringArms_4x"),
                       "Scale", f"({spring_scale}),1,1", "1,1,1"),
            proxy_part(outfit_name, "Proxy_RodSpin_Angles",
                       sha_uid(outfit_name, "ElectroTwister_TungstenSpiralRod"),
                       "Angles", f"-90,90,360*({bolt_move})/1.35", "-90,90,0"),
            proxy_part(outfit_name, "Proxy_MotorRotor_Angles",
                       sha_uid(outfit_name, "ElectroTwister_MotorRotor"),
                       "Angles", "-90,90,(720*timeex()/3.2)%360", "-90,90,0"),
            proxy_part(outfit_name, "Proxy_StatusPulse_Alpha",
                       sha_uid(outfit_name, "ElectroTwister_PowerStatus"),
                       "Alpha", "0.30+0.70*(0.5+0.5*sin(2*3.14159*timeex()/1.6))", "0.30"),
        ])
        recoil_bone_uid = sha_uid(outfit_name, "Visual_Recoil_Spine1")
        controls.append({
            "self": {
                "ClassName": lua_quote("bone"),
                "Name": lua_quote("Visual_Recoil_Spine1"),
                "UniqueID": lua_quote(recoil_bone_uid),
                "Bone": lua_quote("spine 1"),
                "Position": "Vector(0, 0, 0)",
                "Angles": "Angle(0, 0, 0)",
                "Scale": "Vector(1, 1, 1)",
                "Hide": "false",
                "IsDisturbing": "false",
            },
            "children": [],
        })
        controls.append(proxy_part(
            outfit_name, "Proxy_Recoil_Spine1_Angles", recoil_bone_uid,
            "Angles", f"1.2*{recoil_envelope},0,0", "0,0,0",
        ))
        controls_group = {
            "self": {
                "ClassName": lua_quote("group"),
                "Name": lua_quote("Visual_AutoCycle_Controllers"),
                "UniqueID": lua_quote(sha_uid(outfit_name, "Visual_AutoCycle_Controllers")),
                "OwnerName": lua_quote("self"),
                "Hide": "false",
                "IsDisturbing": "false",
            },
            "children": controls,
        }
        parts.append(controls_group)

    root = {
        "self": {
            "ClassName": lua_quote("group"),
            "Name": lua_quote(outfit_name),
            "UniqueID": lua_quote(sha_uid(outfit_name, "root")),
            "OwnerName": lua_quote("self"),
            "Description": lua_quote(
                "Visual-only blockout | dual-hand AR2 pose | ambientCG CC0 brushed steel | linked spring/rail | no SWEP/damage"
            ),
            "Hide": "false",
            "IsDisturbing": "false",
        },
        "children": [frame] + parts,
    }
    text = "[1] = {\n\t[\"children\"] = {\n"
    for i, part in enumerate(root["children"], start=1):
        text += render_part(i, part, 2) + "\n"
    text += "\t},\n\t[\"self\"] = {\n"
    for key, raw in root["self"].items():
        text += f"\t\t[{lua_quote(key)}] = {raw},\n"
    text += "\t},\n}\n"
    fname = f"pac3_electro_twister_v0_2_{mode}.txt"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / fname).write_text(text, encoding="utf-8")
    return fname, len(text.encode("utf-8"))

def make_preview(path: Path):
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 520" role="img" aria-label="Electro Twister PAC3 blockout diagram">
<defs>
  <linearGradient id="metal" x1="0" x2="1"><stop stop-color="#253347"/><stop offset=".5" stop-color="#536b7d"/><stop offset="1" stop-color="#1c2838"/></linearGradient>
  <linearGradient id="cell" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#4e8d66"/><stop offset="1" stop-color="#173b2b"/></linearGradient>
  <filter id="glow"><feGaussianBlur stdDeviation="3" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#f2b36d"/></marker>
</defs>
<rect width="1100" height="520" fill="#0b1220"/>
<text x="48" y="46" fill="#dbeafe" font-family="Arial,sans-serif" font-size="25" font-weight="700">ELECTRO TWISTER · PAC3 BLOCKOUT v0.2</text>
<text x="48" y="72" fill="#8ea3ba" font-family="Arial,sans-serif" font-size="14">Two-hand holdtype · CC0 brushed steel · carriage-linked four-spring assembly</text>
<!-- frame -->
<path d="M116 276 L940 276 L970 293 L934 313 L136 313 L98 296 Z" fill="url(#metal)" stroke="#8ea3ba" stroke-width="2"/>
<path d="M140 251 L894 251 L936 269 L144 269 Z" fill="#26364a" stroke="#6d8192" stroke-width="2"/>
<!-- rear grip and foregrip -->
<path d="M148 309 L213 309 L227 376 L163 376 Z" fill="#182433" stroke="#7c8fa3" stroke-width="2"/>
<path d="M503 309 L566 309 L579 370 L516 370 Z" fill="#182433" stroke="#7c8fa3" stroke-width="2"/>
<!-- battery pack, two cells -->
<rect x="156" y="139" width="178" height="80" rx="14" fill="#17212c" stroke="#b38a4c" stroke-width="3"/>
<rect x="166" y="150" width="160" height="27" rx="13" fill="url(#cell)" stroke="#90c79e"/>
<rect x="166" y="181" width="160" height="27" rx="13" fill="url(#cell)" stroke="#90c79e"/>
<circle cx="320" cy="163" r="5" fill="#cf9c45"/><circle cx="320" cy="194" r="5" fill="#cf9c45"/>
<text x="161" y="126" fill="#d9c18d" font-family="Arial,sans-serif" font-size="13">2S 18650 power cartridge (visual)</text>
<!-- four spring arms -->
<g fill="none" stroke="#d27a3f" stroke-width="5" stroke-linecap="round">
 <path d="M337 183 C350 168 363 168 376 183 S402 198 415 183 S441 168 454 183 S480 198 493 183 S519 168 532 183 S558 198 571 183 S597 168 610 183 S636 198 649 183 S675 168 688 183 S714 198 727 183 S753 168 766 183 S792 198 805 183 S831 168 844 183"/>
 <path d="M337 201 C350 216 363 216 376 201 S402 186 415 201 S441 216 454 201 S480 186 493 201 S519 216 532 201 S558 186 571 201 S597 216 610 201 S636 186 649 201 S675 216 688 201 S714 186 727 201 S753 216 766 201 S792 186 805 201 S831 216 844 201"/>
</g>
<g fill="none" stroke="#b65d35" stroke-width="3" stroke-linecap="round">
 <path d="M337 221 C350 206 363 206 376 221 S402 236 415 221 S441 206 454 221 S480 236 493 221 S519 206 532 221 S558 236 571 221 S597 206 610 221 S636 236 649 221 S675 206 688 221 S714 236 727 221 S753 206 766 221 S792 236 805 221 S831 206 844 221"/>
 <path d="M337 164 C350 149 363 149 376 164 S402 179 415 164 S441 149 454 164 S480 179 493 164 S519 149 532 164 S558 179 571 164 S597 149 610 164 S636 179 649 164 S675 149 688 164 S714 179 727 164 S753 149 766 164 S792 179 805 164 S831 149 844 164"/>
</g>
<!-- four limb sockets -->
<g fill="#c3d2df" stroke="#182433" stroke-width="2"><rect x="320" y="153" width="20" height="80" rx="5"/><rect x="840" y="153" width="20" height="80" rx="5"/></g>
<!-- open-top rifled rail and projectile -->
<path d="M290 276 L913 276 L894 290 L312 290 Z" fill="#101a26" stroke="#9ab0c2" stroke-width="3"/>
<path d="M312 287 C360 275 405 299 452 287 S545 275 592 287 S685 299 732 287 S825 275 870 287" fill="none" stroke="#93c5fd" stroke-width="4"/>
<rect x="456" y="277" width="205" height="12" rx="6" fill="#aebac6" stroke="#e2e8f0" stroke-width="2"/>
<path d="M473 278 C487 268 501 268 515 278 S543 288 557 278 S585 268 599 278 S627 288 641 278" fill="none" stroke="#6ec6d9" stroke-width="3"/>
<!-- slider: solid is drawn/locked; ghost is forward ready pose -->
<g opacity=".34" fill="none" stroke="#d6e0e8" stroke-width="2" stroke-dasharray="5 4"><rect x="840" y="245" width="27" height="87" rx="6"/><path d="M831 331 L876 331 L881 352 L826 352 Z"/></g>
<rect x="350" y="245" width="27" height="87" rx="6" fill="#aebbc6" stroke="#e2e8f0" stroke-width="2"/>
<path d="M341 331 L386 331 L391 352 L336 352 Z" fill="#374a5a" stroke="#aab7c4" stroke-width="2"/>
<path d="M821 239 L395 239" fill="none" stroke="#f2b36d" stroke-width="2.5" marker-end="url(#arrow)"/>
<text x="531" y="233" fill="#f2b36d" font-family="Arial,sans-serif" font-size="13">auto pull-back / lock</text>
<!-- motor and status -->
<circle cx="339" cy="238" r="19" fill="#253f55" stroke="#94a3b8" stroke-width="3"/>
<circle cx="339" cy="238" r="7" fill="#67e8f9" filter="url(#glow)"/>
<circle cx="272" cy="239" r="5" fill="#67e8f9" filter="url(#glow)"/>
<text x="692" y="129" fill="#f2b36d" font-family="Arial,sans-serif" font-size="14">4 spring limbs</text>
<path d="M745 136 L710 165" stroke="#f2b36d" stroke-width="1.5"/>
<text x="710" y="378" fill="#a5d8f3" font-family="Arial,sans-serif" font-size="14">half-cut rifled guide; matching 1.35 HU helix pitch</text>
<path d="M736 366 L705 300" stroke="#76b8d8" stroke-width="1.5"/>
<text x="710" y="401" fill="#9aaec2" font-family="Arial,sans-serif" font-size="12">ghost = ready; solid = drawn / locked</text>
<text x="64" y="438" fill="#8ea3ba" font-family="Arial,sans-serif" font-size="14">Proxy demo: carriage auto-cycles; rod advances and twists. Tiny spine recoil only; no manual reload or firing logic.</text>
<text x="64" y="464" fill="#60748b" font-family="Arial,sans-serif" font-size="12">Illustrative layout only · geometry is a low-poly procedural placeholder · PAC3 hand mount needs in-game alignment check.</text>
</svg>'''
    path.write_text(svg, encoding="utf-8")


def write_readme(out_dir: Path, url_prefix: str, commit_hint: str = "main"):
    url = f"https://cdn.jsdelivr.net/gh/204343414/_Gmod@{commit_hint}/weapons/electro_twister/pac3_electro_twister_v0_2_auto_demo.txt"
    readme = f'''# Electro Twister PAC3 blockout v0.2

A visual-only PAC3 update of the published v0.1 blockout. This pass adds a two-handed rifle holdtype mapping, a free brushed-steel texture, a kinematic preflight page, and a spring assembly whose compressed end is mathematically tied to the moving carriage.

## PAC3 outfits

- `pac3_electro_twister_v0_2_static.txt` — static assembly and two-hand holdtype.
- `pac3_electro_twister_v0_2_auto_demo.txt` — same assembly plus the repeating visual carriage, spring, bolt-feed, rotor, status-light and small spine-recoil proxies.
- Load the auto demo:

```text
pac_load_url "{url}"
pac_wear_parts
```

The OBJ URLs inside both outfits are pinned to the asset commit shown by `--url-prefix`; `ForceObjUrl = true` is set on every `model2`. PAC3 file links are pinned to the separate outfit commit above. Don't replace these refs with `@main`.

## Two-hand grip

The weapon remains attached at the existing `right hand` PAC3 mount so v0.1 placement is not reset without an in-game reference. The rear grip target is at local X 1.65 HU; the front support is at X 12.00 HU (10.35 HU separation). A PAC3 `holdtype` maps the usual AR2 two-handed sequences (`idle_ar2`, `walk_ar2`, `run_ar2`, crouch / attack / reload family) so a compatible playermodel uses a two-hand pose. Custom playermodels may name or omit these sequences differently; validate on the target model and tune the mount/pose if needed. PAC3 does not provide reliable cross-model hand IK for these OBJ parts, so the web page visualizes targets but does not claim a game-tested hand lock.

## Spring / carriage linkage

Weapon-local +X points down the guide toward the nose. The four spring paths share one rail datum:

- Fixed spring anchor: **X = 5.25 HU**.
- Ready carriage center: **X = 19.35 HU**.
- Drawn/locked carriage center: **X = 7.80 HU** (11.55 HU pullback).
- Spring rest length: **14.10 HU**; minimum visual X scale: **0.180851**.
- PAC3 drives carriage Position and spring Scale from the same `timeex()` load envelope. Because model scaling is around the OBJ origin, the spring part's Position also shifts by `anchor_x * (1 - scale_x)`. That keeps the rear spring anchor fixed while the front collars arrive exactly at the carriage endpoint.
- At the drawn pose, the pusher face to rod-base gap is 0.12 HU. The 0.72 HU rod feed and 1.35 HU decorative helix spin remain visual proxies only; no collision, firing or damage is implemented.

`studio/index.html` is an interactive, local web preflight: adjust pullback, bolt feed, front grip and cycle time; inspect side/top views and live values. Run it with:

```bash
python3 -m http.server 4173 --bind 0.0.0.0 --directory .
```

Then open `/studio/`. `studio/verify_kinematics.py` samples the entire 3.2-second cycle and asserts spring-anchor/carriage endpoint alignment, locked pusher gap and grip separation. These are geometric/offline checks, not GMod runtime checks.

## Metal texture and licensing

`assets/textures/` contains the ambientCG Metal 009 1K Color, NormalGL and Roughness maps, plus a PNG conversion of the Color map used by PAC3. The PAC3 `material_3d` children apply the Color map and Source phong/environment reflection. The normal and roughness maps are included as source PBR data; their channels are not wired as PAC3 bump/roughness because compatibility depends on the Source material path. ambientCG assets are CC0 1.0 Universal: <https://ambientcg.com/view?id=Metal009> and <https://docs.ambientcg.com/license/>.

## Regenerate and validate

```bash
python3 build_electro_twister.py --out-dir . --url-prefix "{url_prefix}" --readme-commit "{commit_hint}"
python3 studio/verify_kinematics.py
python3 validate_electro_twister.py
```

The battery shell remains an unbranded visual approximation using the published CC0 envelope from [Innerscene 2S 18650 pack layout](https://www.innerscene.com/tools/library/3d-parts/2s-18650-pack-layout-33a77bb3). All other geometry is procedurally generated. No source battery mesh or real wiring is included.

## Scope and limitations

- PAC3 visual asset only: no SWEP, projectile spawning, hit/damage, real electrical design or real-world weapon construction guidance.
- The auto-demo repeats on `timeex()` and is not tied to an attack input or gameplay state.
- No GMod runtime test has been performed here. Offline checks do not verify PAC3 parsing, jsDelivr fetch in-game, target playermodel sequence names, hand alignment, proxy evaluation or rendered material appearance. Please test the outfit in GMod/PAC3 before treating it as game-validated.
'''
    (out_dir / "README.md").write_text(readme, encoding="utf-8")
    make_preview(out_dir / "concept.svg")

def main():
    parser = argparse.ArgumentParser(description="Build the Electro Twister PAC3 visual blockout v0.2")
    parser.add_argument("--out-dir", default=None, help="output directory (defaults to the script's directory)")
    parser.add_argument("--url-prefix", default="https://cdn.jsdelivr.net/gh/204343414/_Gmod@cbf276588ad148e9e2a0a1cd851cb022aa680368/weapons/electro_twister/assets")
    parser.add_argument("--readme-commit", default="cca615a0c2099fda108bf8dca9548a1dd4806535", help="Commit/ref used in the README import URL")
    args = parser.parse_args()
    out_dir = Path(args.out_dir).expanduser() if args.out_dir else Path(__file__).resolve().parent
    stats, manifest = build_meshes(out_dir / "assets")
    static_name, static_bytes = make_outfit(out_dir, args.url_prefix, demo=False)
    demo_name, demo_bytes = make_outfit(out_dir, args.url_prefix, demo=True)
    write_readme(out_dir, args.url_prefix, args.readme_commit)
    credits = """Metal texture: ambientCG, 'Metal 009' (CC0 1.0 Universal):\nhttps://ambientcg.com/view?id=Metal009\nhttps://docs.ambientcg.com/license/\nThe Color JPEG was decoded and re-encoded as PNG for PAC3; no further lossy compression was applied. The original 1K Color, NormalGL and Roughness maps are included.\nSuggested credit: Created using Metal 009 from ambientCG.com, licensed under CC0 1.0 Universal.\n\nBattery reference: Innerscene, '2S 18650 pack layout' (CC0 public domain):\nhttps://www.innerscene.com/tools/library/3d-parts/2s-18650-pack-layout-33a77bb3\nThe game mesh is a new procedural low-poly approximation using only published nominal dimensions; it does not contain the source STEP mesh.\n\nAll other meshes, PAC3 files and preview code were generated specifically for this project.\n"""
    (out_dir / "CREDITS.txt").write_text(credits, encoding="utf-8")
    print("[Generated]")
    for name, (verts, faces) in stats.items():
        print(f"  {name:30s} {verts:6d} vertices | {faces:6d} triangles")
    print(f"  {static_name:42s} {static_bytes:7d} bytes")
    print(f"  {demo_name:42s} {demo_bytes:7d} bytes")
    print(f"  battery envelope HU: {65.4*0.05249:.3f} x {41.0*0.05249:.3f} x {21.5*0.05249:.3f}")
    print("  carriage draw stroke: 11.55 HU; spring rest/compressed length: 14.10 / 2.55 HU")
    print("  dual-hand grip separation: 10.35 HU; bolt feed: 0.72 HU; helix pitch: 1.35 HU")


if __name__ == "__main__":
    main()
