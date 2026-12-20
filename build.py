#!/usr/bin/env python3
"""Build the SG Bus Alfred workflow and its location helper on macOS."""
import argparse
from pathlib import Path
import plistlib
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
WORKFLOW = ROOT / "Workflow"
BUNDLE = WORKFLOW / ".location/SG Bus Location.app"
KEYWORD = "C3A43290-9C87-4E0F-AC4D-3ED2485932C1"
UI = "683FD33C-36C6-42B0-9DC1-65FAD59354C6"

def run(*args):
    subprocess.run([str(a) for a in args], check=True)

def build_helper(universal):
    contents = BUNDLE / "Contents"
    binary = contents / "MacOS/LocationHelper"
    binary.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "Sources/LocationInfo.plist", contents / "Info.plist")
    build = ROOT / ".build"
    build.mkdir(exist_ok=True)
    targets = ["arm64", "x86_64"] if universal else [None]
    binaries = []
    for arch in targets:
        out = build / ("location-" + (arch or "native"))
        args = ["swiftc", "-O", "-module-cache-path", build / "module-cache"]
        if arch:
            args += ["-target", f"{arch}-apple-macosx13.0"]
        run(*args, ROOT / "Sources/LocationHelper.swift", "-o", out)
        binaries.append(out)
    if universal:
        run("lipo", "-create", *binaries, "-output", binary)
    else:
        shutil.copy2(binaries[0], binary)
    binary.chmod(0o755)
    run("codesign", "--force", "--sign", "-", BUNDLE)

def build(version, output, universal):
    run("python3", ROOT / "make_ui.py")
    build_helper(universal)
    info = {
        "name": "Singapore Bus", "description": "Nearby Singapore bus stops and live arrivals",
        "bundleid": "local.eddie.sg-bus", "createdby": "Eddie", "category": "Productivity",
        "version": version, "disabled": False,
        "connections": {KEYWORD: [{"destinationuid": UI, "modifiers": 0, "modifiersubtext": "", "vitoclose": False}]},
        "objects": [
            {"uid": KEYWORD, "type": "alfred.workflow.input.keyword", "version": 1,
             "config": {"argumenttype": 1, "keyword": "bus", "text": "Singapore Bus",
                        "subtext": "Find nearby stops or enter a 5-digit stop code", "withspace": True}},
            {"uid": UI, "type": "alfred.workflow.userinterface.alfredui", "version": 1,
             "config": {"path": "bus.alfredui", "stackview": False, "launchmode": 0}}],
        "uidata": {KEYWORD: {"xpos": 60, "ypos": 60}, UI: {"xpos": 330, "ypos": 60}},
        "userconfigurationconfig": [{"label": "LTA DataMall account key", "variable": "lta_account_key",
             "type": "textfield", "description": "Optional. Leave blank to use the public ArriveLah feed.",
             "config": {"default": "", "placeholder": "Optional account key", "required": False, "trim": True}}],
        "readme": "Type bus to find nearby stops. Type bus followed by a 5-digit stop code to look up a stop directly. See the project README for data sources and permissions."
    }
    (WORKFLOW / "info.plist").write_bytes(plistlib.dumps(info, sort_keys=False))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(WORKFLOW.rglob("*")):
            if path.is_file() and not any((p.startswith(".") and p != ".location") or p == "__pycache__" for p in path.relative_to(WORKFLOW).parts):
                archive.write(path, path.relative_to(WORKFLOW))
    print(output)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/Singapore-Bus.alfredworkflow")
    parser.add_argument("--universal", action="store_true")
    args = parser.parse_args()
    build(args.version, args.output.resolve(), args.universal)
