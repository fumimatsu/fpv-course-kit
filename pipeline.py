"""Local Spirula adapter. All outputs, including logs, are private."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

VERSION = "2026.11.27"
ASSET = f"spirula-{VERSION}-windows-vulkan-x86_64.zip"
URL = f"https://github.com/harry7557558/spirula-studio/releases/download/v{VERSION}/{ASSET}"
SHA = "0b728d3dcb50a1f1569dd2b64d5de18ffcf3905932908d52a4b723cdd5b54236"
EXE_SHA = "48e3446c1b239bb7e7b7337e43e0a88a7332470d83a072af1dc1b95c2695638c"
LOCAL = Path(__file__).resolve().parent / ".tools" / VERSION / "spirula.exe"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")


def unpack(data, target):
    require(hashlib.sha256(data).hexdigest() == SHA, "Archive hash mismatch")
    import io

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members = [m for m in z.infolist() if Path(m.filename).name == "spirula.exe"]
        require(
            len(members) == 1 and members[0].file_size < 400_000_000,
            "Unexpected ZIP layout",
        )
        binary = z.read(members[0])
    require(hashlib.sha256(binary).hexdigest() == EXE_SHA, "Executable hash mismatch")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        item = Path(tmp) / "spirula.exe"
        item.write_bytes(binary)
        os.link(item, target)


def install(archive):
    require(
        sys.platform == "win32" and platform.machine().lower() in ("x86_64", "amd64"),
        "Use a local --spirula executable on this OS",
    )
    if not LOCAL.exists():
        with (
            archive.open("rb") if archive else urllib.request.urlopen(URL, timeout=90)
        ) as src:
            unpack(src.read(88478342), LOCAL)
    require(
        hashlib.sha256(LOCAL.read_bytes()).hexdigest() == EXE_SHA,
        "Unexpected local executable",
    )
    return {"installed": str(LOCAL), "version": VERSION, "sha256": EXE_SHA}


def executable(path):
    path = (
        path
        or os.environ.get("SPIRULA")
        or (LOCAL if LOCAL.exists() else shutil.which("spirula"))
    )
    if not path:
        return None
    path = Path(path).resolve()
    require(path.is_file(), "Spirula executable missing")
    if path == LOCAL:
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == EXE_SHA,
            "Unexpected local executable",
        )
    return str(path)


def probe(args):
    result = subprocess.run(
        args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30
    )
    text = result.stdout.decode("utf8", "replace").strip()
    require(result.returncode == 0, text[-500:] or "Probe failed")
    return text


def doctor(exe):
    deps = {}
    for name in ("numpy", "Pillow"):
        try:
            deps[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            deps[name] = None
    optional_packages = {}
    for name in ("scipy", "opencv-python-headless"):
        try:
            optional_packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            optional_packages[name] = None
    profile_dir = Path.home() / "AppData/LocalLow/velocidrone/velocidrone"
    profile_ready = (
        sys.platform == "win32"
        and (profile_dir / "settings.db").is_file()
        and len(
            [
                f
                for f in profile_dir.glob("user*.db")
                if re.fullmatch(r"user\d+\.db", f.name)
            ]
        )
        == 1
    )
    info = {
        "python": platform.python_version(),
        "packages": deps,
        "optional_packages": optional_packages,
        "spirula": exe,
        "version": probe([exe, "--version"]) if exe else None,
        "free_GiB_here": round(shutil.disk_usage(".").free / 2**30, 1),
        "capabilities": {
            "core_survey_and_course": all(deps.values()),
            "gate_detection": all(deps.values())
            and bool(optional_packages["scipy"]),
            "raw_dvr": all(deps.values())
            and bool(optional_packages["scipy"])
            and bool(optional_packages["opencv-python-headless"])
            and bool(exe),
            "video_training": all(deps.values()) and bool(exe),
            "velocidrone_default_profile": profile_ready,
        },
        "optional": {
            n: shutil.which(n)
            for n in ("ffmpeg", "ffprobe", "nvidia-smi", "vulkaninfo")
        },
    }
    if info["optional"]["nvidia-smi"]:
        try:
            info["gpu"] = probe(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.free,memory.total",
                    "--format=csv",
                ]
            )
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            info["gpu_error"] = str(e)
    return info


def execute(out, name, exe, *args):
    cmd = [exe, "--lang", "en", *map(str, args)]
    with (out / "commands.jsonl").open("a", encoding="utf8") as log:
        print(json.dumps(cmd), file=log)
    print(name, file=sys.stderr, flush=True)
    with (out / (name + ".log")).open("xb") as log:
        result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    require(
        result.returncode == 0, f"{name} exited {result.returncode}, inspect {log.name}"
    )


def registration(dataset):
    images = dataset / "images"
    expected = {p.relative_to(images).as_posix() for p in images.rglob("*.jpg")}
    require(expected, "No extracted JPEGs")
    sparse = dataset / "sparse" / "0"
    require(
        set(sparse.parent.glob("*/images.bin")) == {sparse / "images.bin"},
        "Missing or split reconstruction",
    )
    found = set()
    with (sparse / "images.bin").open("rb") as f:
        count = struct.unpack("<Q", f.read(8))[0]
        require(0 < count <= len(expected), "Invalid registered image count")
        for _ in range(count):
            f.seek(64, 1)
            name = bytearray()
            while True:
                b = f.read(1)
                require(b and len(name) < 4096, "Broken image record")
                if b == b"\0":
                    break
                name.extend(b)
            found.add(name.decode().replace("\\", "/"))
            f.seek(struct.unpack("<Q", f.read(8))[0] * 24, 1)
            require(
                f.tell() <= os.fstat(f.fileno()).st_size, "Truncated image observations"
            )
    require(len(found) == count and found <= expected, "Unmatched image names")
    stats = {}
    for folder in sorted({str(Path(p).parent.as_posix()) for p in expected}):
        group = {p for p in expected if Path(p).parent.as_posix() == folder}
        stats[folder] = {
            "registered": len(group & found),
            "total": len(group),
            "fraction": len(group & found) / len(group),
        }
    gauge = sparse / "gauge.txt"
    result = {
        "views": stats,
        "gauge": gauge.read_text().splitlines()[:7] if gauge.exists() else [],
        "missing": sorted(expected - found),
    }
    log = dataset.parent / "sfm.log"
    if log.exists():
        with log.open(encoding="utf8", errors="replace") as lines:
            for line in lines:
                match = re.search(
                    r"Reprojection error: mean ([0-9.]+) px, median ([0-9.]+) px", line
                )
                if match:
                    result["reprojection_px"] = {
                        "mean": float(match[1]),
                        "median": float(match[2]),
                    }
    return result


def inspect(exe, files):
    require(exe, "Run install or specify --spirula")
    videos = []
    for src in files:
        info = probe(
            [
                exe,
                "--lang",
                "en",
                "sam",
                "video",
                "--info",
                str(src.resolve(strict=True)),
            ]
        )
        values = dict(line.split("\t", 1) for line in info.splitlines() if "\t" in line)
        require(
            {"width", "height", "fps", "frames"} <= values.keys(),
            "No video metadata: " + info,
        )
        values["skip_for_3fps"] = max(1, round(float(values["fps"]) / 3))
        videos.append(values)
    return videos


def extract(a, out, exe):
    ds = out / "data"
    takes = getattr(a, "takes", None)
    sources = [p.resolve(strict=True) for p in (takes or a.video)]
    require(
        (len(sources) >= 2 if takes else 1 <= len(sources) <= 2)
        and len(set(sources)) == len(sources),
        "Supply distinct files: --takes needs at least two, --video accepts one or a synchronized pair",
    )
    if takes:
        require(
            a.projection in (None, "normal"), "--takes expects conventional phone video"
        )
    projection = a.projection or (
        "dual" if len(sources) == 2 and not takes else "normal"
    )
    dual = projection == "dual"
    require(
        dual == (len(sources) == 2 and not takes),
        "Dual requires exactly two lens files, all other modes one",
    )
    if any(p.suffix.lower() in (".360", ".insv", ".osv") for p in sources) and not dual:
        require(
            projection == "gopro360" and sources[0].suffix.lower() == ".360",
            "Export a stitched equirectangular MP4 or supply a synchronized pair",
        )
    if projection == "gopro360":
        require(sources[0].suffix.lower() == ".360", "Expected a GoPro MAX .360 file")
    pano = projection in ("equirect", "gopro360")
    if pano:
        require(a.rotate == 0, "Do not rotate a stitched panorama")
    if dual:
        info = inspect(exe, sources)
        save(out / "lenses.json", info)
        require(
            all(info[0][k] == info[1][k] for k in ("width", "height", "fps")),
            "Lens dimensions or frame rates differ",
        )
        lengths = [int(item["frames"]) for item in info]
        require(
            abs(lengths[0] - lengths[1]) <= 1,
            "Lens lengths differ by more than one frame. Check synchronization.",
        )
    require(not a.imu or dual, "IMU option requires a paired capture")
    require(a.skip > 0 and math.isfinite(a.start) and a.start >= 0, "Invalid sampling")
    end = a.end if a.end is not None else (a.start + 25 if a.stage == "smoke" else None)
    if dual and lengths[0] != lengths[1]:
        common = (min(lengths) - 1) / float(info[0]["fps"])
        end = min(end, common) if end is not None else common
    require(end is None or (math.isfinite(end) and end > a.start), "Invalid time range")
    require(a.stage != "smoke" or end - a.start <= 30, "Smoke clips must be <=30 s")
    cams = ["cam0", "cam1"]
    folders = [c + "/clip" for c in cams] if dual else ["."]
    if takes:
        folders = [f"take{i:03}" for i in range(len(sources))]
        save(out / "takes.json", dict(zip(folders, map(str, sources))))
    sets = []
    for i, (src, folder) in enumerate(zip(sources, folders)):
        dest = ds / "images" / folder
        dest.mkdir(parents=True)
        execute(
            out,
            f"extract{i}",
            exe,
            "sam",
            "extract",
            src,
            "-o",
            dest,
            "--skip",
            a.skip,
            "--keep",
            0,
            "--rotate",
            a.rotate,
            "-q",
            94,
            "--start",
            f"{a.start:g}",
            *(["--end", f"{end:g}"] if end is not None else []),
            *(["--360", "equirect"] if projection == "gopro360" else []),
            *(["--ffmpeg", a.ffmpeg.resolve(strict=True)] if a.ffmpeg else []),
        )
        frames = {p.stem for p in dest.glob("*.jpg")}
        require(len(frames) >= 12, "Too few frames, check clip and sampling")
        sets.append(frames)
        from PIL import Image

        with Image.open(dest / (min(frames) + ".jpg")) as im:
            if pano:
                require(im.width == 2 * im.height, "Expected a 2:1 stitched panorama")
            if (
                projection == "normal"
                and im.width == 2 * im.height
                and not a.projection
            ):
                raise ValueError("2:1 frame: specify --projection normal or equirect")
        if a.masks:
            for stem in frames:
                srcmask = a.masks / folder / (stem + ".png")
                with (
                    Image.open(srcmask) as mask,
                    Image.open(dest / (stem + ".jpg")) as photo,
                ):
                    require(
                        mask.size == photo.size
                        and mask.mode == "L"
                        and mask.getextrema()[1] > 0,
                        "Invalid mask",
                    )
                target = ds / "masks" / folder / srcmask.name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(srcmask, target)
    if dual:
        require(sets[0] == sets[-1], "Lens frame IDs differ")
    from PIL import ImageDraw

    sheet = Image.new("RGB", (1200, 200 * len(folders)), "#172036")
    for row, folder in enumerate(folders):
        ordered = sorted(sets[row])
        for col in range(4):
            stem = ordered[round((len(ordered) - 1) * col / 3)]
            with Image.open(ds / "images" / folder / (stem + ".jpg")) as image:
                image.thumbnail((298, 176))
                sheet.paste(
                    image, (col * 300 + (300 - image.width) // 2, row * 200 + 20)
                )
            ImageDraw.Draw(sheet).text(
                (col * 300 + 4, row * 200 + 2), f"{folder} / {stem}", fill="white"
            )
    sheet.save(out / "capture.jpg", quality=91)
    if dual:
        manifest = {
            "image_dir": "images",
            "camera_mode": "folder",
            "cameras": [{"prefix": c, "model": "thin-prism-fisheye"} for c in cams],
            "rigs": [
                {
                    "name": "paired",
                    "kind": "dual-fisheye",
                    "members": [{"prefix": c} for c in cams],
                }
            ],
            "sequences": [{"members": folders}],
        }
        if a.masks:
            manifest["mask_dir"] = "masks"
        if a.imu:
            manifest["captures"] = [
                {
                    "prefix": f,
                    "telemetry": p.as_posix(),
                    "imu": True,
                    "gps": False,
                    "lens": False,
                }
                for f, p in zip(folders, sources)
            ]
        save(ds / "manifest.json", manifest)
        mode = ["--manifest", ds / "manifest.json"]
    elif takes:
        mode = [x for folder in folders for x in ("--sequence", folder)]
        mode.extend(["--camera-mode", "folder", "--camera-model", "opencv"])
    else:
        mode = [
            "--sequence",
            ".",
            "--camera-model",
            "equirectangular"
            if pano
            else "opencv-fisheye"
            if projection == "fisheye"
            else "opencv",
        ]
    save(
        ds / "capture.json",
        {"projection": projection, "takes": folders if takes else []},
    )
    execute(
        out,
        "sfm",
        exe,
        "sfm",
        "auto",
        ds / "images",
        "-o",
        ds,
        *mode,
        "--quality",
        "high",
        "--max-image-size",
        2304,
        "--max-features",
        6144,
        "--init-min-tri-angle",
        8,
        "--overlap",
        12,
    )
    return ds


def train(a, out, exe, ds):
    stats = registration(ds)
    save(out / "registration.json", stats)
    require(
        all(s["fraction"] >= 0.95 for s in stats["views"].values()),
        "Registration <95%, inspect registration.json",
    )
    steps, res, cap, interval = {
        "smoke": (420, 768, 150000, 11),
        "pilot": (5700, 1536, 1700000, 31),
        "full": (36000, 2048, 3300000, 71),
    }[a.stage]
    wide = json.loads((ds / "capture.json").read_text())["projection"] != "normal"
    interval = min(
        interval, max(2, min(s["registered"] for s in stats["views"].values()) // 3)
    )
    execute(
        out,
        "train",
        exe,
        "train",
        "360-camera" if wide else "3dgs",
        "--data",
        ds,
        "--output-dir-prefix",
        out,
        "--output-dir-name",
        "model",
        "--quantization-level",
        1,
        "--distraction-robustness",
        "strong",
        "--sampling-seed",
        20261219,
        "--background-mode",
        "skybox",
        "--export-y-up",
        1,
        "--scene-center",
        "none",
        "--eval-mode",
        "interval",
        "--eval-interval",
        interval,
        "--save-eval-images",
        1,
        "--eval-lpips",
        0,
        "--keep-viewer-alive",
        0,
        "--disable-viewer",
        1,
        "--save-full-checkpoint",
        1,
        "--save-only-latest-checkpoint",
        1,
        "--num-iterations",
        steps,
        "--max-resolution",
        res,
        "--cap-max",
        cap,
        "--steps-per-save",
        min(steps, 2000),
        *(["--mask-mode", "ignore"] if (ds / "masks").exists() else []),
    )
    return out / "model"


def assess(model, out, min_psnr=None, min_ssim=None):
    import numpy as np
    from PIL import Image, ImageDraw

    from plan import vertices

    run = json.loads((model / "run.json").read_text(encoding="utf8"))
    require(
        run["status"] == "completed" and run["final_step"] == run["num_iterations"] > 0,
        "Incomplete training",
    )
    pts = vertices(model / (model.name + ".ply"))
    require(run["num_splats"] > 0, "Invalid training count")
    bounds = []
    for k in "xyz":
        require(np.isfinite(pts[k]).all(), "Non-finite XYZ")
        bounds.extend(np.percentile(pts[k], [1, 99]).tolist())
    metrics = json.loads((model / "metrics.json").read_text(encoding="utf8"))
    n = metrics["num_eval_images"]
    require(isinstance(n, int) and n > 0, "No evaluation views")
    scores = {}
    flags = []
    if len(pts) != run["num_splats"]:
        flags.append(
            f"PLY has {len(pts)} vertices vs {run['num_splats']} training splats. Check export filtering."
        )
    for key, limit in (
        ("psnr", min_psnr),
        ("ssim", min_ssim),
        ("masked_psnr", None),
        ("masked_ssim", None),
    ):
        if key.startswith("masked") and key not in metrics:
            continue
        values = metrics[key]
        mean = metrics["avg_" + key]
        require(
            len(values) == n
            and all(math.isfinite(v) for v in values)
            and math.isfinite(mean),
            "Invalid " + key,
        )
        scores[key] = {
            "avg": mean,
            "min": min(values),
            "median": float(np.median(values)),
        }
        if limit is not None:
            require(math.isfinite(limit), "Invalid threshold")
            if mean < limit:
                flags.append(f"{key} below {limit}")
    ranked = sorted(range(n), key=metrics["ssim"].__getitem__)
    chosen = list(dict.fromkeys(ranked[:4] + [ranked[n // 2], ranked[-1]]))
    sheet = Image.new("RGB", (800, 240 * len(chosen)), "#172036")
    draw = ImageDraw.Draw(sheet)
    for row, i in enumerate(chosen):
        draw.text(
            (10, row * 240 + 4),
            f"#{i}  Reference    SSIM {metrics['ssim'][i]:.3f}    PSNR {metrics['psnr'][i]:.2f} dB",
            fill="white",
        )
        draw.text((410, row * 240 + 4), "Render", fill="white")
        for col, kind in enumerate(("gt", "render")):
            path = model / f"eval-{kind}-{i:05}.png"
            if not path.exists():
                flags.append("Missing " + path.name)
                continue
            with Image.open(path) as image:
                image.thumbnail((395, 212))
                sheet.paste(
                    image, (col * 400 + (400 - image.width) // 2, row * 240 + 22)
                )
    sheet.save(out / "review.jpg", quality=92)
    report = {
        "status": "hold" if flags else "visual_review_required",
        "flags": flags,
        "steps": run["final_step"],
        "splats": len(pts),
        "training_splats": run["num_splats"],
        "bounds_xyz_p01_p99": bounds,
        "evaluation_views": n,
        "scores": scores,
        "lowest_ssim_indices": ranked[:4],
        "review_indices": chosen,
        "metric_geometry_verified": False,
    }
    save(out / "quality.json", report)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("install").add_argument("--archive", type=Path)
    doctor_cmd = commands.add_parser("doctor")
    info = commands.add_parser("inspect")
    info.add_argument("files", nargs="+", type=Path)
    run = commands.add_parser("run")
    for parser in (doctor_cmd, run, info):
        parser.add_argument("--spirula", type=Path)
    check = commands.add_parser("assess")
    check.add_argument("--model", type=Path, required=True)
    for parser in (run, check):
        parser.add_argument("--out", type=Path, required=True)
        parser.add_argument("--min-psnr", type=float)
        parser.add_argument("--min-ssim", type=float)
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("--video", type=Path, nargs="+")
    source.add_argument(
        "--takes",
        type=Path,
        nargs="+",
        help="Two or more overlapping normal videos with independent camera calibration",
    )
    source.add_argument(
        "--dataset",
        type=Path,
        help="Reuse a complete data directory from a previous Kit run",
    )
    run.add_argument("--stage", choices=["smoke", "pilot", "full"], default="smoke")
    run.add_argument("--start", type=float, default=0)
    run.add_argument("--end", type=float)
    run.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=0)
    run.add_argument("--skip", type=int, default=15)
    run.add_argument("--imu", action="store_true")
    run.add_argument(
        "--projection", choices=["normal", "dual", "equirect", "gopro360", "fisheye"]
    )
    run.add_argument("--ffmpeg", type=Path)
    run.add_argument("--masks", type=Path)
    a = cli.parse_args()
    if a.command == "install":
        return install(a.archive)
    if a.command == "doctor":
        return doctor(executable(a.spirula))
    if a.command == "inspect":
        return {"videos": inspect(executable(a.spirula), a.files)}
    out = a.out.resolve()
    if a.command == "run":
        exe = executable(a.spirula)
        require(exe, "Run install or specify --spirula")
        if a.dataset:
            require(
                a.stage != "smoke"
                and not (
                    a.imu
                    or a.projection
                    or a.ffmpeg
                    or a.masks
                    or a.start
                    or a.end is not None
                    or a.rotate
                    or a.skip != 15
                ),
                "Use --dataset only for pilot/full without extraction options",
            )
            require(
                (a.dataset.parent / "registration.json").is_file(),
                "Expected a Kit data directory",
            )
        out.mkdir(parents=True)
        env = doctor(exe)
        save(out / "environment.json", env)
        require(all(env["packages"].values()), "Install requirements.txt first")
        save(out / "options.json", {k: str(v) for k, v in vars(a).items()})
        ds = a.dataset.resolve() if a.dataset else extract(a, out, exe)
        model = train(a, out, exe, ds)
    else:
        model = a.model.resolve(strict=True)
        out.mkdir(parents=True)
    return assess(model, out, a.min_psnr, a.min_ssim)


if __name__ == "__main__":
    try:
        report = main()
        print(json.dumps(report, indent=2, allow_nan=False))
        if report.get("status") == "hold":
            sys.exit(2)
    except FileExistsError as error:
        target = getattr(error, "filename", None) or str(error)
        print(
            json.dumps(
                {
                    "error": (
                        f"Output already exists ({target}). "
                        "Use a new --out path so previous results are not overwritten."
                    )
                }
            ),
            file=sys.stderr,
        )
        sys.exit(1)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ImportError,
        struct.error,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        sys.exit(1)
