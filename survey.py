"""Landmark triangulation and two-anchor metric alignment. Columns are XYZ, Y up."""

import math

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def friendly_error(exc):
    if isinstance(exc, FileExistsError):
        target = getattr(exc, "filename", None) or str(exc)
        return (
            f"Output already exists ({target}). "
            "Use a new --out path so previous results are not overwritten."
        )
    return str(exc)


def number(x):
    require(type(x) in (float, int) and math.isfinite(x), "expected finite number")
    return float(x)


def vec(a):
    require(isinstance(a, list) and len(a) == 3, "expected [x,y,z]")
    return np.array([number(n) for n in a])


def unit(v):
    length = np.linalg.norm(v)
    require(length > 1e-8 and np.isfinite(length), "zero or invalid direction")
    return v / length


def axes(forward, up):
    z = unit(forward)
    x = unit(np.cross(up, z))
    return np.column_stack((x, np.cross(z, x), z))


def ray(camera, uv):
    u, v = map(number, uv)
    require(
        0 <= u <= 1 and 0 <= v <= 1, "uv must be fractions of image width and height"
    )
    basis = axes(vec(camera["forward"]), vec(camera["up"]))
    if camera["projection"] == "360":
        yaw, pitch = (u - 0.5) * math.tau, (0.5 - v) * math.pi
        d = [
            math.sin(yaw) * math.cos(pitch),
            math.sin(pitch),
            math.cos(yaw) * math.cos(pitch),
        ]
    else:
        require(
            camera["projection"] == "pinhole", "undistort raw fisheye before measuring"
        )
        fov, aspect = number(camera["hfov"]), number(camera["aspect"])
        require(0 < fov < 180 and aspect > 0, "invalid hfov or aspect")
        t = math.tan(math.radians(fov) / 2)
        d = [(2 * u - 1) * t, (1 - 2 * v) * t / aspect, 1]
    return vec(camera["position"]), unit(basis @ d)


def triangulate(cameras, observations):
    require(len(observations) >= 2, "need at least two camera positions")
    origins, dirs = map(
        np.array, zip(*(ray(cameras[k], uv) for k, uv in observations.items()))
    )
    require(np.max(np.linalg.norm(origins - origins[0], axis=1)) > 1e-6, "no baseline")
    planes = np.eye(3) - dirs[:, :, None] * dirs[:, None, :]
    a = planes.sum(axis=0)
    require(np.linalg.cond(a) < 1e4, "poor parallax: use wider baselines")
    point = np.linalg.solve(a, (planes @ origins[:, :, None]).sum(axis=0).ravel())
    require(np.all(((point - origins) * dirs).sum(axis=1) > 0), "point behind camera")
    errors = np.linalg.norm(np.cross(point - origins, dirs), axis=1)
    return point, float(max(errors))


def measure(data):
    points, residuals = {}, {}
    for key, obs in data["points"].items():
        if isinstance(obs, list):
            points[key] = vec(obs)
        else:
            points[key], residuals[key] = triangulate(data["cameras"], obs)
    a, b = (points[k] for k in data["baseline"])
    forward = b - a
    forward[1] = 0
    scale = (
        number(data["distance_m"]) / float(np.linalg.norm(forward))
        if np.any(forward)
        else 0
    )
    require(scale > 0, "need a positive horizontal baseline")
    rotation = axes(forward, [0, 1, 0]).T
    aligned = {k: ((p - a) @ rotation.T * scale).tolist() for k, p in points.items()}
    return dict(
        points=aligned,
        origin=a.tolist(),
        rotation=rotation.tolist(),
        scale=scale,
        max_ray_error_m={k: v * scale for k, v in residuals.items()},
    )
