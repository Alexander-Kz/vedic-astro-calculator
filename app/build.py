#!/usr/bin/env python3
"""
Build script: creates macOS .app via PyInstaller, then wraps it in a .dmg.

Supports universal2 builds (Apple Silicon + Intel) when possible.

Usage:
    python app/build.py             # build for current architecture
    python app/build.py --universal # build universal binary (ARM + x86_64)
"""

import os
import platform
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
DIST = PROJECT / "dist"
BUILD = PROJECT / "build"
APP_NAME = "Vedic Astrology Calculator"
BUNDLE_ID = "com.vedic.astrology.calculator"


def find_customtkinter():
    import customtkinter
    return Path(customtkinter.__file__).parent


def build_app(universal=False):
    ctk_path = find_customtkinter()
    cities_db = HERE / "data" / "cities.db"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--windowed",
        f"--name={APP_NAME}",
        f"--add-data={ctk_path}:customtkinter",
        "--hidden-import=swisseph",
        "--hidden-import=customtkinter",
        "--hidden-import=timezonefinder",
        "--hidden-import=zoneinfo",
        "--hidden-import=h3",
        "--collect-all=customtkinter",
        "--collect-all=timezonefinder",
    ]

    # Universal binary for both Apple Silicon and Intel
    if universal:
        cmd.append("--target-arch=universal2")
        print("Building universal binary (ARM + x86_64)...")
    else:
        arch = platform.machine()
        print(f"Building for current architecture: {arch}")

    # Add cities database
    if cities_db.exists():
        cmd.append(f"--add-data={cities_db}:data")
    else:
        print("WARNING: cities.db not found. Run: python app/build_cities_db.py")

    # Add system prompt for LLM analysis
    prompt_file = PROJECT / "prompts" / "vedic_analysis_system_prompt.md"
    if prompt_file.exists():
        cmd.append(f"--add-data={prompt_file}:prompts")
    else:
        print("WARNING: vedic_analysis_system_prompt.md not found.")

    # Add zoneinfo data for timezone support
    try:
        import importlib.resources
        import zoneinfo
        zi_path = Path(zoneinfo.__file__).parent
        tzdata_dir = zi_path / "tzdata"
        if not tzdata_dir.exists():
            try:
                import tzdata
                tzdata_dir = Path(tzdata.__file__).parent
            except ImportError:
                tzdata_dir = None
        if tzdata_dir and tzdata_dir.exists():
            cmd.append(f"--add-data={tzdata_dir}:zoneinfo/tzdata")
            cmd.append("--hidden-import=tzdata")
    except Exception:
        pass

    # Add icon if it exists
    icon = HERE / "assets" / "icon.icns"
    if icon.exists():
        cmd.append(f"--icon={icon}")

    # Entry point
    cmd.append(str(HERE / "gui.py"))

    print("Running PyInstaller...")
    subprocess.run(cmd, check=True, cwd=str(PROJECT))

    # Patch Info.plist for better macOS compatibility
    _patch_info_plist()

    # Re-sign after patching (PyInstaller signs during build, but plist
    # patch invalidates the signature → kLSNoExecutableErr on other Macs)
    _codesign_app()

    print(f"\n✓ .app created: dist/{APP_NAME}.app")


def _patch_info_plist():
    """Add required keys to Info.plist for macOS compatibility."""
    plist_path = DIST / f"{APP_NAME}.app" / "Contents" / "Info.plist"
    if not plist_path.exists():
        return

    with open(plist_path, "rb") as f:
        plist = plistlib.load(f)

    plist["CFBundleIdentifier"] = BUNDLE_ID
    plist["CFBundleShortVersionString"] = "2.2"
    plist["CFBundleVersion"] = "2.2.0"
    plist["LSMinimumSystemVersion"] = "10.15"
    plist["NSHighResolutionCapable"] = True
    plist["CFBundleDisplayName"] = APP_NAME
    plist["NSSupportsAutomaticTermination"] = False
    plist["NSSupportsSuddenTermination"] = False

    with open(plist_path, "wb") as f:
        plistlib.dump(plist, f)

    print("✓ Info.plist patched with compatibility settings")


def _codesign_app():
    """Re-sign the .app bundle after all modifications.

    PyInstaller signs the bundle during build, but _patch_info_plist()
    modifies Info.plist afterwards, which invalidates the signature.
    We must re-sign so macOS accepts the bundle (fixes kLSNoExecutableErr).
    """
    app_path = DIST / f"{APP_NAME}.app"
    if not app_path.exists():
        return

    print("Re-signing .app bundle (ad-hoc)...")
    subprocess.run(
        ["codesign", "--force", "--deep", "--sign", "-", str(app_path)],
        check=True,
    )
    print("✓ .app re-signed after Info.plist patch")


def build_dmg():
    app_path = DIST / f"{APP_NAME}.app"
    if not app_path.exists():
        print(f"ERROR: {app_path} not found. Run build_app() first.")
        sys.exit(1)

    dmg_path = DIST / f"{APP_NAME}.dmg"
    dmg_path.unlink(missing_ok=True)

    staging = DIST / "dmg_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    shutil.copytree(str(app_path), str(staging / f"{APP_NAME}.app"),
                    symlinks=True)
    os.symlink("/Applications", str(staging / "Applications"))

    subprocess.run([
        "hdiutil", "create",
        "-volname", APP_NAME,
        "-srcfolder", str(staging),
        "-ov", "-format", "UDZO",
        str(dmg_path),
    ], check=True)

    shutil.rmtree(staging)
    print(f"\n✓ .dmg created: {dmg_path}")


if __name__ == "__main__":
    universal = "--universal" in sys.argv
    build_app(universal=universal)
    build_dmg()
