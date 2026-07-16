"""
classification/isic.py
Loader for the ISIC Rev. 5 hierarchical taxonomy.
Student: 23135689

Source of truth is the official UNSD structure file, vendored in
resources/isic_rev5_structure.csv and downloaded from:

    https://unstats.un.org/unsd/classifications/Econ/Download/
        In Text/ISIC_Rev_5_english_structure.csv

ISIC Rev. 5 has 22 sections (A-V) and 87 divisions. The professor asks us to
"go down two levels, i.e. divisions (not just sections)", so a class in this
project is always a DIVISION (2-digit code), and every division carries its
parent section for the level-1 rollup.
"""

import csv
import os
from collections import OrderedDict

RESOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "resources", "isic_rev5_structure.csv")


class Division:
    """One ISIC Rev. 5 division (level 2) plus its parent section (level 1)."""

    __slots__ = ("code", "title", "section", "section_title")

    def __init__(self, code, title, section, section_title):
        self.code = code
        self.title = title
        self.section = section
        self.section_title = section_title

    @property
    def full_name(self):
        """Full class name used as the histogram bin name in the report."""
        return f"{self.code} {self.title}"

    def __repr__(self):
        return f"<Division {self.code} {self.title!r}>"


def _rows():
    with open(RESOURCE, encoding="utf-8") as fh:
        reader = csv.reader(fh)
        next(reader)  # header
        for row in reader:
            if len(row) >= 2 and row[0].strip():
                yield row[0].strip(), row[1].strip()


def load_divisions():
    """Return OrderedDict of division code -> Division, in official order."""
    divisions = OrderedDict()
    section = section_title = None
    for code, title in _rows():
        if len(code) == 1 and code.isalpha():
            section, section_title = code, title
        elif len(code) == 2 and code.isdigit():
            divisions[code] = Division(code, title, section, section_title)
    return divisions


def load_sections():
    """Return OrderedDict of section letter -> section title."""
    sections = OrderedDict()
    for code, title in _rows():
        if len(code) == 1 and code.isalpha():
            sections[code] = title
    return sections


DIVISIONS = load_divisions()
SECTIONS = load_sections()

# Guard: the shape of ISIC Rev. 5 is fixed. If the vendored file is swapped for
# a Rev. 4 file by mistake the counts differ (Rev. 4 = 21 sections / 88
# divisions), so fail loudly rather than silently classify against the wrong
# standard.
assert len(SECTIONS) == 22, f"expected 22 ISIC Rev.5 sections, got {len(SECTIONS)}"
assert len(DIVISIONS) == 87, f"expected 87 ISIC Rev.5 divisions, got {len(DIVISIONS)}"


def full_name(code):
    d = DIVISIONS.get(code)
    return d.full_name if d else None


if __name__ == "__main__":
    print(f"ISIC Rev. 5: {len(SECTIONS)} sections, {len(DIVISIONS)} divisions")
    for code, d in DIVISIONS.items():
        print(f"  {d.section} {code}  {d.title}")
