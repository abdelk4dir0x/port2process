"""Create static Inter weight files from the bundled variable font.

Run once at development time:  py tools/build_fonts.py
The generated TTFs are committed so the app works fully offline.
"""
from pathlib import Path

from fontTools import ttLib
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "Inter-Variable.ttf"
WEIGHTS = {"Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700, "ExtraBold": 800}


def main() -> None:
    for name, weight in WEIGHTS.items():
        font = ttLib.TTFont(SOURCE)
        instancer.instantiateVariableFont(font, {"wght": weight}, inplace=True, optimize=True)
        target = ROOT / "assets" / f"Inter-{name}.ttf"
        font.save(target)
        font.close()
        print(target.name, target.stat().st_size)


if __name__ == "__main__":
    main()
