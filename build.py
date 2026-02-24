"""Build ShoutFlow executable using PyInstaller.

Usage:
    python build.py          Build the executable
    python build.py --clean  Clean build artifacts first, then build

Output:
    dist/ShoutFlow/ShoutFlow.exe
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def clean():
    """Remove previous build artifacts."""
    dirs_to_remove = [ROOT / "build", ROOT / "dist"]
    for d in dirs_to_remove:
        if d.exists():
            print(f"Removing {d} ...")
            shutil.rmtree(d)
    print("Clean complete.")


def generate_icon():
    """Generate the .ico file if it doesn't exist."""
    ico_path = ROOT / "shoutflow.ico"
    if not ico_path.exists():
        print("Generating application icon...")
        subprocess.run(
            [sys.executable, str(ROOT / "build_icon.py")],
            check=True,
        )
    else:
        print(f"Icon already exists: {ico_path}")


def build():
    """Run PyInstaller with the spec file."""
    spec_file = ROOT / "shoutflow.spec"
    if not spec_file.exists():
        print(f"ERROR: Spec file not found: {spec_file}", file=sys.stderr)
        sys.exit(1)

    print("Building ShoutFlow executable...")
    print("=" * 50)

    result = subprocess.run(
        [sys.executable, "-m", "PyInstaller", str(spec_file), "--noconfirm"],
        cwd=str(ROOT),
    )

    if result.returncode != 0:
        print("\nBuild FAILED.", file=sys.stderr)
        sys.exit(result.returncode)

    exe_path = ROOT / "dist" / "ShoutFlow" / "ShoutFlow.exe"
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print("\n" + "=" * 50)
        print(f"Build SUCCESS!")
        print(f"Executable: {exe_path}")
        print(f"Exe size:   {size_mb:.1f} MB")
        print(f"Full dist:  {exe_path.parent}")

        # Calculate total distribution size
        total = sum(
            f.stat().st_size
            for f in exe_path.parent.rglob("*")
            if f.is_file()
        )
        print(f"Total size: {total / (1024 * 1024):.1f} MB")
        print("=" * 50)
    else:
        print(f"\nWARNING: Expected exe not found at {exe_path}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Build ShoutFlow executable")
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Remove previous build artifacts before building",
    )
    args = parser.parse_args()

    if args.clean:
        clean()

    generate_icon()
    build()


if __name__ == "__main__":
    main()
