# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""Makes the app icons (mobile/icons, not kept in git) from the web app's icon."""
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "icons"
IOS = (20, 29, 40, 58, 60, 76, 80, 87, 120, 152, 167, 180, 640, 1024, 1280, 1920)
ANDROID = {"round": (48, 72, 96, 144, 192), "square": (48, 72, 96, 144, 192, 320, 480, 640, 960, 1280),
           "adaptive": (108, 162, 216, 324, 432)}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    src = Image.open(HERE.parent / "eaveluxos" / "static" / "icon-maskable-512.png").convert("RGB")
    for name, size in [(f"icon-{n}", n) for n in IOS] + [(f"icon-{k}-{n}", n) for k, v in ANDROID.items() for n in v]:
        src.resize((size, size), Image.LANCZOS).save(OUT / f"{name}.png")
