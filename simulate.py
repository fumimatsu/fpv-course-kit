"""Generate a synthetic preview from ordered timing planes without a flight log."""

import argparse
import io
import json
import math
import sys
from pathlib import Path

import numpy as np

from course import generate, preview_files, resolve, write_output
from survey import friendly_error, number, require, unit, vec


def trajectory(start, route, speed):
    """Sample cubic Bézier legs with tangents along the encoded plane normals."""
    require(number(speed) > 0, "speed must be positive")
    position = vec(start["position"])
    heading = unit(vec(start["forward"]) * [1, 0, 1])
    chunks = []
    samples = 0

    def leg(a, b, forward, incoming):
        nonlocal samples
        distance = np.linalg.norm(b - a)
        require(distance > 1e-6, "consecutive waypoints coincide")
        reach = min(4.0, distance * 0.5)
        c = a + reach * forward
        d = b - reach * incoming

        # Estimate arc length to set the duration. Keep both sides of each
        # crossing even for short legs, with just one sample on the plane.
        def curve(t):
            u = 1 - t
            return u**3 * a + 3 * u**2 * t * c + 3 * u * t**2 * d + t**3 * b

        probe = curve(np.linspace(0, 1, 33)[:, None])
        length = np.linalg.norm(np.diff(probe, axis=0), axis=1).sum()
        count = max(12, math.ceil(length / speed * 60))
        require(
            samples + count <= 120000,
            "preview too long, use fewer laps or higher speed",
        )
        t = np.arange(count)
        chunks.append(np.column_stack(((samples + t) / 60, curve(t[:, None] / count))))
        samples += count

    previous = None
    for gate in route:
        center, normal = vec(gate["center"]), vec(gate["normal"])
        # A direct return down a straight would cross the same frames backwards.
        # Bend out past their sides and let the regular audit check clearance.
        delta = center - position
        if (
            previous
            and heading @ normal > 0.95
            and delta @ heading < 0
            and abs(delta @ vec(gate["right"])) < gate["half"][0]
        ):
            side = vec(previous["right"])
            width = max(previous["half"][0], gate["half"][0])
            turn = (position + center) / 2 + side * (2 * width + 2)
            leg(position, turn, heading, -heading)
            position, heading = turn, -heading
        leg(position, center, heading, normal)
        position, heading, previous = center, normal, gate
    # Cross the finish instead of stopping exactly on it.
    chunks.append(
        np.array(
            [
                [samples / 60, *position],
                [(samples + 1) / 60, *(position + heading * min(speed / 60, 0.1))],
            ]
        )
    )
    return np.vstack(chunks)


def simulate(data, laps=1, speed=5.0):
    require(type(laps) is int and laps > 0, "laps must be a positive integer")
    _, scene = generate(data)
    faces = scene["faces"]
    entry = data.get("entry_count", 0)
    loop = faces[entry:]
    require(laps * len(loop) <= 10000, "too many crossings")
    route = faces[:entry] + loop * laps + loop[:1]
    path = trajectory(data["start"], route, speed)
    # A recorded clip's expected sequence is independent of this new flight.
    project = dict(data, expected=[gate["id"] for gate in route])
    track, scene = generate(project, path)
    scene["report"]["synthetic"] = True
    return track, scene, path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--laps", type=int, default=1)
    parser.add_argument(
        "--speed", type=float, default=5.0, help="nominal metres/second"
    )
    parser.add_argument(
        "--points", type=Path, help="aligned points.json for gate corners"
    )
    parser.add_argument("--out", type=Path, required=True, help="new directory")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.project.read_text(encoding="utf-8-sig"))
        points = (
            json.loads(args.points.read_text(encoding="utf-8-sig"))
            if args.points
            else None
        )
        track, scene, path = simulate(resolve(data, points), args.laps, args.speed)
        files = preview_files(track, scene)
        stream = io.StringIO()
        np.savetxt(
            stream,
            path,
            fmt="%.17g,%.17g,%.17g,%.17g,synthetic",
            header="t,x,y,z,source",
            comments="",
        )
        files["synthetic-flight.csv"] = stream.getvalue().rstrip()
        return write_output(args.out, files, scene["report"]["status"])
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
    ) as exc:
        print("error:", friendly_error(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
