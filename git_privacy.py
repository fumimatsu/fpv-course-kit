"""Check Git identities offline. Never echo an email address or commit message."""

import argparse
import re
import shlex
import subprocess
import sys
from pathlib import Path

MARK = "# FPV Course Kit email check v1"
ALLOWED = re.compile(
    r"[^<>\s@]+@(?:users\.noreply\.github\.com|localhost)|noreply@github\.com",
    re.I,
)
ADDRESS = re.compile(r"[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}")


def git(*args):
    return (
        subprocess.check_output(
            ["git", "--no-replace-objects", *args], stderr=subprocess.DEVNULL
        )
        .decode("utf-8", "replace")
        .strip()
    )


def check_text(message):
    for addr in ADDRESS.findall(message):
        if not ALLOWED.fullmatch(addr) and addr.lower() != "noreply@anthropic.com":
            raise ValueError("Email in message. Use a noreply address.")


def check_identity(line):
    match = re.search(r"<([^<>]+)> \d+ [+-]\d{4}$", line)
    if not match or not ALLOWED.fullmatch(match[1]):
        raise ValueError("Private or unknown identity. Check your local Git email.")
    check_text(line)


def inspect_object(oid, kind):
    raw = git("cat-file", kind, oid)
    header, _, body = raw.partition("\n\n")
    for field in ["tagger"] if kind == "tag" else ["author", "committer"]:
        check_identity(
            next((s for s in header.splitlines() if s.startswith(field + " ")), "")
        )
    check_text(body)
    return header.splitlines()[0].split()[1]


def audit(refs):
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Full history required. Fetch the complete repository.")
    tips = set()
    for ref in refs:
        oid = git("rev-parse", "--verify", "--end-of-options", ref)
        kind = git("cat-file", "-t", oid)
        while kind == "tag":
            oid = inspect_object(oid, kind)
            kind = git("cat-file", "-t", oid)
        if kind != "commit":
            raise ValueError("Expected a commit or annotated course release tag.")
        tips.add(oid)
    if tips:
        for oid in git("rev-list", *sorted(tips)).splitlines():
            try:
                inspect_object(oid, "commit")
            except ValueError as exc:
                raise ValueError(f"{oid[:10]}: {exc}") from None


def install(email):
    if not ALLOWED.fullmatch(email):
        raise ValueError("Supply your own GitHub noreply email.")
    if (
        subprocess.run(
            ["git", "config", "--get", "core.hooksPath"], stdout=subprocess.DEVNULL
        ).returncode
        != 1
    ):
        raise ValueError("Custom hooksPath detected. Integrate manually.")
    hooks = Path(git("rev-parse", "--git-path", "hooks"))
    hooks.mkdir(parents=True, exist_ok=True)
    script = hooks / "fpv-email.py"
    targets = [hooks / n for n in ("pre-commit", "commit-msg", "pre-push")]
    for path in [script, *targets]:
        if path.is_symlink() or (
            path.exists() and MARK not in path.read_text(encoding="utf8")
        ):
            raise ValueError("Existing hooks detected. Integrate manually.")
    script.write_text(
        MARK + "\n" + Path(__file__).read_text(encoding="utf8"), encoding="utf8"
    )
    python = shlex.quote(Path(sys.executable).as_posix())
    for path in targets:
        text = f'#!/bin/sh\n{MARK}\nexec {python} -I "$(dirname "$0")/fpv-email.py" {path.name} "$@"\n'
        path.write_bytes(text.encode("utf8"))
        path.chmod(0o755)
    git("config", "--local", "user.email", email)
    print("Local identity and commit/push guards installed.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "action", choices=["install", "check", "pre-commit", "commit-msg", "pre-push"]
    )
    cli.add_argument("args", nargs="*")
    a = cli.parse_args()
    if a.action == "install":
        if len(a.args) != 1:
            cli.error("install requires a GitHub noreply email")
        install(a.args[0])
    elif a.action == "pre-commit":
        for key in ["GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"]:
            check_identity(git("var", key))
    elif a.action == "commit-msg":
        check_text(Path(a.args[0]).read_text(encoding="utf8", errors="replace"))
    elif a.action == "pre-push":
        refs = []
        for line in sys.stdin:
            _, local, remote, _ = line.split()
            check_text(remote)
            if local.strip("0"):
                refs.append(local)
        audit(refs)
    else:
        audit(a.args or ["HEAD"])
        print("Git email check passed.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(
            str(exc)
            if isinstance(exc, ValueError)
            else "Git privacy check could not complete."
        )
