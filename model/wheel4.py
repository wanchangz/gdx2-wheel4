"""Local geometry of the inner-frame positioning turret. Units in metres, +Z faces the viewer."""

import math
from pathlib import Path
import numpy as np
from geometry import box, cylinder, tube, merge, rot_z, T
from glb import encode

ROOT = Path(__file__).resolve().parents[1]
COUNT = 8
PITCH = 360 / COUNT
START = 180
P = 0.280  # radial datum of the cassette
RIM = 0.380
HUB = RIM * 0.28
SHAFT = 0.045
SEG = 128
LOADED = (1,)


def angle(station):
    """Number the fixed positions clockwise, looking from positive Z."""
    return (START - (station - 1) * PITCH) % 360


def sector(ri, ro, first, last, thickness, z):
    """Solid annular segment with the same edge tessellation as the cheek rings."""
    steps = round((last - first) * SEG / 360)
    vertices = []

    def quad(a, b, c, d):
        vertices.extend((a, b, c, a, c, d))

    def point(r, deg, sign):
        rad = math.radians(deg)
        return [r * math.cos(rad), r * math.sin(rad), z + sign * thickness / 2]

    pairs = []
    for a in np.linspace(first, last, steps + 1):
        pairs.append([point(ri, a, 1), point(ro, a, 1), point(ro, a, -1), point(ri, a, -1)])
    quad(*reversed(pairs[0]))
    quad(*pairs[-1])
    for left, right in zip(pairs, pairs[1:]):
        for i in range(4):
            j = (i + 1) % 4
            quad(left[i], left[j], right[j], right[i])
    return np.asarray(vertices)


def cheek(side):
    z = side * 0.055
    inner = P - 0.018
    outer = RIM - 0.018
    spokes = []
    for i in range(COUNT):
        mid = (i + 0.5) * PITCH
        spokes.append(sector(inner, outer, mid - 5.625, mid + 5.625, 0.014, z))
    return merge(tube(RIM, outer, 0.014, SEG, z),
                 tube(inner, HUB, 0.014, SEG, z), *spokes)


def cassette():
    """Two side walls butt against one seat. Feet reach the inner cheek faces."""
    return merge(
        *[box(0.082, 0.008, 0.080, P + 0.019, s * 0.026, 0) for s in (1, -1)],
        box(0.012, 0.060, 0.080, P - 0.028, 0, 0),
        *[box(0.012, 0.042, 0.008, P - 0.028, 0, s * 0.044) for s in (1, -1)],
    )


def make_parts():
    parts = []

    def add(code, role, vertices, finish, **metadata):
        suffix = "".join("-" + str(metadata[k]) for k in ("station", "side", "index") if k in metadata)
        parts.append((f"{code}-{role}{suffix}", vertices, finish,
                      dict(partId=code, role=role, **metadata)))

    add("E09", "shaft", cylinder(SHAFT, 0.400, 64), "alloy")
    add("E09", "hub", tube(HUB, SHAFT, 0.220, SEG), "steel")
    for side in (-1, 1):
        add("E09", "collar", tube((HUB + SHAFT) / 2, SHAFT, 0.012, 64, side * 0.116),
            "brass", side=side)
        add("E09", "end", tube(0.039, 0.018, 0.005, 64, side * 0.2025),
            "graphite", side=side)
        add("E10", "plate", cheek(side), "enamel", side=side)
        add("E10", "trim", tube(RIM, RIM - 0.003, 0.002, SEG, side * 0.063),
            "divider", side=side)
        screws = []
        for i in range(8):
            x = HUB + 0.013
            fastener = merge(cylinder(0.008, 0.002, 20, x, 0, side * 0.063),
                             cylinder(0.006, 0.006, 6, x, 0, side * 0.067))
            screws.append(rot_z(fastener, (i + 0.5) * PITCH))
        add("E10", "studs", merge(*screws), "brass", side=side)

    for n in range(1, COUNT + 1):
        a = angle(n)
        add("E10", "divider", rot_z(box(RIM * 0.55, 0.008, 0.096, RIM * 0.68), a - PITCH / 2),
            "divider", index=n)
        add("E38", "pocket", rot_z(cassette(), a), "alloy", station=n, angle=a)
        rivets = merge(*[cylinder(0.0035, 0.003, 12, P + x, s * 0.026, 0.0415)
                         for s in (1, -1) for x in (-0.008, 0.048)])
        add("E38", "caps", rot_z(rivets, a), "steel", station=n, angle=a)

        if n in LOADED:
            add("DEMO", "sample", rot_z(box(0.088, 0.023, 0.055, P + 0.022), a),
                "steel", station=n, angle=a)

    # The liner rests on the sample in the static view. The motion view
    # presents it from the front at the top station.
    liner = merge(
        box(0.020, 0.027, 0.0014, P + 0.025, 0, 0.0282),
        *[box(0.019, 0.006, 0.0014, P + 0.0445, s * 0.0105, 0.0282) for s in (-1, 1)],
        *[box(0.039, 0.0014, 0.049, P + 0.0345, s * 0.0128, 0.003) for s in (-1, 1)],
    )
    add("E38", "liner", rot_z(liner, angle(1)), "paper", station=1, angle=angle(1))
    housing = merge(box(0.064, 0.063, 0.060, 0, RIM + 0.069, 0),
                    box(0.037, 0.016, 0.149, 0, RIM + 0.079, -0.1045),
                    box(0.044, 0.134, 0.022, 0, RIM + 0.020, -0.190))
    add("E88", "detector", housing, "tool")
    add("E88", "lens", merge(box(0.034, 0.021, 0.029, 0, RIM + 0.027, 0),
                              cylinder(0.011, 0.005, 24, 0, RIM + 0.069, 0.0325)), "graphite")

    return parts


if __name__ == "__main__":
    parts = make_parts()
    target = ROOT / "assets/wheel4.glb"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encode(parts))
    print(f"{target.name} · {len(parts)} meshes · {sum(len(v)//3 for _, v, _, _ in parts)} triangles")
