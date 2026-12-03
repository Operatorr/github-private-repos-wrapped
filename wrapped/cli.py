import argparse
import base64
import io
import json
import os
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from .bitbucket import collect_bitbucket, merge
from .cards import render
from .collect import collect


def main():
    p = argparse.ArgumentParser(
        description="Save your GitHub year as nine story PNGs and a local JSON snapshot."
    )
    p.add_argument("--year", type=int, help="calendar year (default: current year)")
    p.add_argument(
        "--out", type=Path, default=Path.cwd(), help="parent directory for the export"
    )
    p.add_argument(
        "--email",
        action="append",
        default=[],
        help="additional Git author email you used (repeatable)",
    )
    p.add_argument(
        "--access-only",
        action="append",
        default=[],
        metavar="LOGIN",
        help="use this GitHub account for repository access only; count other known author identities",
    )
    p.add_argument(
        "--bitbucket-env",
        type=Path,
        help="include Bitbucket accounts configured in a contributions.env file",
    )
    p.add_argument("--from-json", type=Path, help="render a previous snapshot offline")
    p.add_argument(
        "--avatar", type=Path, help="profile image to include on the bento poster"
    )
    args = p.parse_args()
    if args.from_json and (
        args.year or args.email or args.access_only or args.bitbucket_env
    ):
        p.error("--from-json uses the year and commit selection stored in the snapshot")
    year = date.today().year if args.year is None else args.year
    if not 1970 <= year <= 9999:
        p.error("--year must be between 1970 and 9999")
    try:
        data = (
            json.loads(args.from_json.read_text())
            if args.from_json
            else collect(year, args.email, args.access_only)
        )
        if args.bitbucket_env:
            merge(data, collect_bitbucket(year, args.bitbucket_env, args.email))
        if data["version"] != 1 or type(data["year"]) is not int:
            raise ValueError("Unsupported snapshot.")
        if args.avatar:
            with Image.open(args.avatar) as original:
                face = ImageOps.fit(
                    ImageOps.exif_transpose(original).convert("RGB"), (320, 320)
                )
                buffer = io.BytesIO()
                face.save(buffer, format="JPEG", quality=93)
                data["avatar_jpeg"] = base64.b64encode(buffer.getvalue()).decode(
                    "ascii"
                )
        args.out.mkdir(parents=True, exist_ok=True)
        prefix = f"github-wrapped-{data['year']}"
        # Stage on the destination filesystem. Publish the complete set together.
        with TemporaryDirectory(dir=args.out, prefix=prefix + "-") as tmp:
            folder = Path(tmp)
            (folder / ".gitignore").write_text("*\n")
            (folder / "data.json").write_text(json.dumps(data, indent=2) + "\n")
            render(data, folder)
            dest = args.out / prefix
            sequence = 1
            while dest.exists():
                sequence += 1
                dest = args.out / f"{prefix}-{sequence}"
            os.rename(folder, dest)
        print(f"Saved nine PNGs and data.json in {dest.resolve()}")
    except (RuntimeError, OSError, KeyError, ValueError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
