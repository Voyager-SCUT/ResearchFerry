"""Record or verify ordered file digests and a Python environment. Never run code."""
import argparse
from contextlib import contextmanager
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys


@contextmanager
def regular(path, create=False):
    """Walk directories by descriptor. Fail closed without POSIX no-follow support."""
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("POSIX no-follow support required")
    p = Path(path)
    if p.name in ("", ".."):
        raise ValueError("regular file required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(p.anchor or ".", flags)
    try:
        for part in p.parts[bool(p.anchor):-1]:
            child = os.open(part, flags, dir_fd=parent)
            os.close(parent)
            parent = child
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL if create else os.O_RDONLY
        fd = os.open(p.name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("regular file required")
        with os.fdopen(fd, "wb" if create else "rb", closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)


def digest(path):
    h = hashlib.sha256()
    with regular(path) as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(args):
    if not args.code or not args.output:
        raise ValueError("code and outputs required")
    packages = {}
    for name in args.package:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise ValueError("distribution name required")
        name = re.sub(r"[._-]+", "-", name.lower())
        version = metadata.version(name)
        if not version or not re.fullmatch(r"[A-Za-z0-9.!+_-]+", version):
            raise ValueError("invalid version")
        packages[name] = version
    data = {
        "schema": "research-session/1", "seed": args.seed,
        "environment": {"python": platform.python_version(),
                        "implementation": sys.implementation.name,
                        "system": platform.system(), "machine": platform.machine(),
                        "packages": packages},
        "sha256": {k: [digest(p) for p in getattr(args, k)]
                   for k in ("code", "input", "output")},
    }
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("ascii")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     epilog="Repeat files in the same order per role. "
                                            "List all relevant distributions explicitly.")
    parser.add_argument("action", choices=["save", "verify"])
    parser.add_argument("manifest")
    for role in ("code", "input", "output"):
        parser.add_argument("--" + role, action="append", default=[], required=role != "input")
    parser.add_argument("--package", action="extend", nargs="+", default=[])
    parser.add_argument("--seed", type=int)
    args = parser.parse_args(argv)
    try:
        expected = manifest(args)
        if args.action == "save":
            with regular(args.manifest, create=True) as out:
                out.write(expected)
            verdict = "SAVED"
        else:
            with regular(args.manifest) as src:
                if src.read(len(expected) + 1) != expected:
                    raise ValueError("manifest mismatch")
            verdict = "BYTES_AND_ENV_MATCH"
    except (OSError, ValueError, metadata.PackageNotFoundError):
        print("RECORD_FAILED: check files, new destination, order, seed and environment",
              file=sys.stderr)
        return 1
    print(json.dumps({"status": verdict, "manifest_sha256": hashlib.sha256(expected).hexdigest(),
                      "rerun": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
