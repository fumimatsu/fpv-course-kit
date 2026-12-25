"""Optional BlankCanvas adapter. Read-only by default, insert-only on explicit install."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import numpy as np

from course import generate, read_flight, resolve
from layout import COLORS, POLY, UP
from micro import MICRO, apply_micro
from survey import axes, friendly_error, require, vec

PROFILE = Path.home() / "AppData/LocalLow/velocidrone/velocidrone"
SCENE = 16
# BlankCanvas free flight placement. Preserve measured height.
START = np.array([-81.88, 0, 64.82])
CATALOG = {
    88: "DefaultSquare",
    90: "DefaultStartGrid",
    **{v: "Block" + k for k, v in COLORS.items()},
    **{v: "PolyCube" + str(11 if v == 3403 else v - 3402) for v in POLY.values()},
}


def digest(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def unique_fields(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "Duplicate field in saved track")
    return fields


def verify_saved(value, track):
    """Compare the complete local track, allowing only equivalent rotations and JSON formatting."""
    saved = json.loads(value, object_pairs_hook=unique_fields)
    require(isinstance(saved, dict), "Invalid saved track")
    flips = 0
    for group, parts in track.items():
        actual = saved.get(group)
        require(isinstance(actual, list) and len(actual) == len(parts), f"Different {group}")
        for i, (part, ref) in enumerate(zip(actual, parts)):
            label = f"Different {group}[{i}]"
            require(isinstance(part, dict) and isinstance(part.get("trans"), dict), label)
            transform = part["trans"]
            q = transform.get("rot")
            expected = ref["trans"]["rot"]
            if isinstance(q, list) and all(type(x) is int for x in q) and q == [-x for x in expected]:
                transform["rot"] = expected
                flips += 1
            require(json.dumps(part, sort_keys=True) == json.dumps(ref, sort_keys=True), label)
    require(saved.keys() == track.keys(), "Different saved track fields")
    return flips


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def placement(data, path):
    """Rigid placement before encoding, including flags, beams and the audit path."""
    start = data["start"]
    rot = axes(vec(start["forward"]) * [1, 0, 1], UP).T
    shift = START - rot @ (vec(start["position"]) * [1, 0, 1])
    for field, positions, directions in [
        ("gates", ["center"], ["normal", "up"]),
        ("blocks", ["center"], ["normal", "up"]),
        ("flags", ["base"], ["toward"]),
        ("beams", ["a", "b"], ["front"]),
        ("start", ["position"], ["forward"]),
    ]:
        for item in [start] if field == "start" else data.get(field, []):
            for key in positions:
                if field == "gates" and item["kind"] == "flag":
                    continue  # Its centre is derived from the transformed pole in build().
                item[key] = (rot @ vec(item[key]) + shift).tolist()
            for key in directions:
                if key in item:
                    item[key] = (rot @ vec(item[key])).tolist()
    if path is not None:
        path = np.column_stack((path[:, 0], path[:, 1:] @ rot.T + shift))
    return data, path


def native_poles(track, scene, spec, path, radius):
    """Encode selected upright timing proxies as experimental stock pole gates."""
    from layout import part
    from venue_review import extent, review

    require(isinstance(spec, dict) and isinstance(spec.get("passes"), dict),
            "native poles need a passes object")
    rules = spec["passes"]
    require(all(isinstance(r, dict) for r in rules.values()), "invalid pass rule")
    poles = {k: r for k, r in rules.items() if "pole" in r}
    require(poles, "no pole rules selected")
    review(scene, {"passes": poles}, path, radius)
    result = []
    for gate, face, row in zip(track["gates"], scene["faces"],
                               scene["report"]["timing_checks"], strict=True):
        name = face["id"]
        if name not in poles:
            continue
        require(not gate["start"] and not gate["finish"], "cannot replace lap timing")
        require(row["status"] == "covered", f"{name}: check pole proxy {row['issues']}")
        rule = poles[name]
        box = next(b for b in scene["boxes"] if b["id"] == rule["pole"])
        base = np.array(box["center"]) - UP * extent(box, UP)
        # Inferred from stock tracks: local -X points from the pole to the pass side.
        towards = vec(face["right"]) * (1 if rule["side"] == "right" else -1)
        x, y, z = axes(towards, UP).T
        gate.update(part(2231, base, np.column_stack((-z, -x, y)), [100]*3))
        result.append(dict(id=name, gate=gate["gate"], pole=rule["pole"],
                           side=rule["side"], transform=gate["trans"]))
    return result


def placed(data, path, laps=None, pole_spec=None, micro_spec=None):
    data, path = placement(data, path)
    track, scene = generate(data, path, laps)
    require(
        len(scene["boxes"]) > 0,
        "No visible objects: every gate is a timing plane. Set kind to arch or frame "
        "(or use course.py draft --kind arch), or add blocks, flags or beams.",
    )
    require(scene["report"]["status"] != "review", str(scene["report"]["warnings"][:5]))
    if pole_spec is not None:
        scene["report"]["native_poles"] = native_poles(
            track, scene, pole_spec, path, data.get("radius_m", 0.15)
        )
    if micro_spec is not None:
        scene["report"]["micro"] = apply_micro(track, scene, data, micro_spec)
    return track, scene["report"]


def database(file, mode="ro"):
    require(file.is_file(), f"Missing {file}")
    return sqlite3.connect(
        file.resolve().as_uri() + "?mode=" + mode, uri=True, timeout=3
    )


def user_db(folder):
    files = [f for f in folder.glob("user*.db") if re.fullmatch(r"user\d+\.db", f.name)]
    require(
        len(files) == 1, "Expected exactly one user database. Check the profile folder."
    )
    return files[0]


def catalog(folder, ids):
    with closing(database(folder / "settings.db")) as db:
        require(
            db.execute("SELECT name FROM sceneries WHERE id=?", (SCENE,)).fetchall()
            == [("BlankCanvas",)],
            "BlankCanvas scene mismatch",
        )
        parts = {
            i: (name, str(gate).lower())
            for i, name, gate in db.execute("SELECT id,name,gate FROM trackprefabs")
        }
        expected = {**CATALOG, **MICRO, 2231: "DefaultInvisibleFlagPole"}
        for i in ids:
            name, g = parts.get(i, ("", ""))
            require(
                i in expected
                and name.lower() == expected[i].lower()
                and g in (("true", "1") if i in (88, 2231, 771, 773, 3413) else ("false", "0")),
                f"Incompatible part {i}: {name}",
            )
    return {i: parts[i][0] for i in sorted(ids)}


def check_schema(db):
    fields = {r[1]: r for r in db.execute("PRAGMA table_info(tracks)")}
    require(
        set(fields)
        == set(
            "id scene_id name value protected_track online_id rating favourite date type".split()
        )
        and fields["id"][5] == 1,
        "Unrecognized tracks schema",
    )
    require(
        not db.execute(
            "SELECT 1 FROM sqlite_master WHERE tbl_name='tracks' AND type='trigger'"
        ).fetchone(),
        "Unexpected track triggers",
    )


def row(db, name):
    rows = db.execute(
        "SELECT id,scene_id,value,protected_track,online_id FROM tracks WHERE name=? COLLATE NOCASE",
        (name,),
    ).fetchall()
    require(len(rows) <= 1, "Duplicate names")
    return rows[0] if rows else None


def game_closed():
    require(os.name == "nt", "Local install requires Windows")
    tasklist = Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"
    p = subprocess.run(
        [str(tasklist), "/FO", "CSV", "/NH"], capture_output=True, check=True
    )
    require(b'"' in p.stdout, "Unable to check running applications")
    require(b"velocidrone.exe" not in p.stdout.lower(), "Close VelociDrone first")


def snapshot(file, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb"):
        pass
    with closing(database(file)) as src, closing(database(dest, "rw")) as dst:
        src.backup(dst, pages=4096)
        require(
            dst.execute("PRAGMA quick_check").fetchall() == [("ok",)],
            "Backup failed integrity check",
        )
        check_schema(dst)


def insert(file, name, blob, backup):
    game_closed()
    with closing(database(file, "rw")) as db:
        check_schema(db)
        ver = db.execute("pragma data_version").fetchone()
        require(row(db, name) is None, "Name already exists")
        snapshot(file, backup)
        game_closed()
        db.execute("BEGIN IMMEDIATE")
        try:
            require(
                ver == db.execute("pragma data_version").fetchone()
                and row(db, name) is None,
                "Database changed during backup",
            )
            stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            key = db.execute(
                "INSERT INTO tracks (scene_id,name,value,protected_track,online_id,rating,favourite,date,type) VALUES (?,?,?,0,0,0,1,?,0)",
                (SCENE, name, blob, stamp),
            ).lastrowid
            require(
                row(db, name) == (key, SCENE, blob, 0, 0) and db.total_changes == 1,
                "Unexpected write",
            )
            db.commit()
        except BaseException:
            db.rollback()
            raise
    with closing(database(file)) as db:
        require(row(db, name) == (key, SCENE, blob, 0, 0), "Committed row mismatch")
    return key


def execute(a):
    folder = a.profile.resolve()
    spec = read(a.native_poles) if a.native_poles else None
    require(not a.native_poles or isinstance(spec, dict), "invalid pole JSON")
    micro = read(a.micro_parts) if getattr(a, "micro_parts", None) else None
    require(not getattr(a, "micro_parts", None) or isinstance(micro, dict), "invalid Micro JSON")
    if a.action == "catalog":
        require(micro is None, "--micro-parts needs check, install or verify")
        require(spec is None, "--native-poles needs check, install or verify")
        return catalog(folder, CATALOG)
    require(
        a.project
        and a.name
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,30}", a.name),
        "Supply project and a short ASCII track name",
    )
    path, synthetic = read_flight(a.path) if a.path else (None, False)
    require(a.laps is None or a.path, "--laps needs --path")
    track, report = placed(
        resolve(read(a.project), read(a.points) if a.points else None), path, a.laps, spec, micro
    )
    blob = json.dumps(track, separators=(",", ":"), allow_nan=False)
    used = {p["prefab"] for group in track.values() for p in group}
    catalog(folder, used)
    file = user_db(folder)
    with closing(database(file)) as db:
        check_schema(db)
        old = row(db, a.name)
    summary = dict(
        name=a.name,
        scene="BlankCanvas",
        parts=len(track["barriers"]),
        gates=len(track["gates"]),
        launch=report["launch"],
        screening=report["status"],
        synthetic=synthetic,
        sha256=digest(blob),
    )
    if spec is not None:
        summary.update(native_poles=report["native_poles"],
                       screening_scope="rectangular proxies only; test stock poles in game")
    if micro is not None:
        summary.update(micro=report["micro"], screening_scope="proxy geometry only; test stock parts in game")
    if a.action == "verify":
        require(
            old and old[1] == SCENE and old[3:] == (0, 0) and isinstance(old[2], str),
            "Missing or different local track",
        )
        flips = verify_saved(old[2], track)
        return dict(
            summary, verified_id=old[0], saved_sha256=digest(old[2]),
            byte_identical=old[2] == blob, rotation_sign_flips=flips,
        )
    require(old is None, "Name already exists, choose a new one")
    if a.action == "check":
        return dict(summary, profile=str(file), available=True)
    require(a.confirm == a.name, "Repeat the name with --confirm NAME to install")
    require(
        not synthetic or a.allow_unverified,
        "This path is synthetic and does not confirm the real route. "
        "Provide a recorded path, or add --allow-unverified for an editor test.",
    )
    require(
        report["status"] == "pass" or (not a.path and a.allow_unverified),
        "Provide a passing path or explicitly allow an editor test without a path.",
    )
    require(a.out is not None, "Specify a new private backup folder with --out")
    backup = a.out.resolve()
    require(not backup.is_relative_to(folder), "Keep backups outside the profile")
    backup.mkdir(parents=True, exist_ok=False)
    dest = backup / file.name
    receipt = dict(summary, backup=str(dest), database=str(file))
    (backup / "request.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    key = insert(file, a.name, blob, dest)
    receipt["verified_id"] = key
    (backup / "receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["catalog", "check", "install", "verify"])
    p.add_argument("project", nargs="?", type=Path)
    p.add_argument("--profile", type=Path, default=PROFILE)
    p.add_argument("--points", type=Path)
    p.add_argument("--path", type=Path)
    p.add_argument("--name")
    p.add_argument("--micro-parts", type=Path, metavar="JSON",
                   help="replace selected visual proxies and grid with stock Micro parts")
    p.add_argument("--native-poles", type=Path, metavar="REVIEW_JSON",
                   help="experimental: replace reviewed pole passes with stock 2231")
    p.add_argument("--confirm")
    p.add_argument("--out", type=Path)
    p.add_argument(
        "--laps",
        type=int,
        help="complete laps in --path, replaces the project's expected list",
    )
    p.add_argument(
        "--allow-unverified",
        action="store_true",
        help="install for an editor test without a recorded path",
    )
    a = p.parse_args()
    try:
        print(json.dumps(execute(a), indent=2))
    except (
        OSError,
        sqlite3.Error,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as e:
        print(friendly_error(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
