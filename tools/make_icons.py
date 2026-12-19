#!/usr/bin/env python3
"""Writes the app icons into data/icons/hicolor/.

Glyph: a shield with a clock (screen time, protected).
Light: Aurora gradient tile (violet -> cyan), white shield, violet clock.
Dark: navy tile with an Aurora gradient rim, gradient shield, navy clock.
Symbolic: one colour, recoloured by GNOME Shell.
Run again after changing this file: python3 tools/make_icons.py
"""
import os

APP_ID = "pl.jgu.LinuxScreenTimeProtector"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "icons", "hicolor")

SHIELD = "M128 40 L200 66 V124 C200 170 170 202 128 218 C86 202 56 170 56 124 V66 Z"
CLOCK = ('<circle cx="128" cy="128" r="42" fill="none" stroke="{c}" stroke-width="11"/>'
         '<path d="M128 128 V100 M128 128 L150 141" fill="none" stroke="{c}" stroke-width="11" '
         'stroke-linecap="round"/><circle cx="128" cy="128" r="7" fill="{c}"/>')


def icon(dark):
    defs = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{"#a855f7" if dark else "#7c5cff"}"/>'
            f'<stop offset="1" stop-color="{"#22d3ee" if dark else "#22b8e6"}"/></linearGradient>')
    if dark:
        body = ('<rect x="10" y="10" width="236" height="236" rx="58" fill="#12142a"/>'
                '<rect x="15" y="15" width="226" height="226" rx="53" fill="none" stroke="url(#g)" '
                'stroke-width="8"/>'
                f'<path d="{SHIELD}" fill="url(#g)"/>' + CLOCK.format(c="#12142a"))
    else:
        body = ('<rect x="10" y="10" width="236" height="236" rx="58" fill="url(#g)"/>'
                f'<path d="{SHIELD}" fill="#ffffff"/>' + CLOCK.format(c="#5b3fd6"))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
            f'<defs>{defs}</defs>{body}</svg>\n')


# fills only: GNOME recolours fills of symbolic icons
SYMBOLIC = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
            '<path fill="#2e3436" fill-rule="evenodd" d="M8 .6 14 2.8V7.6c0 3.7-2.5 6.3-6 7.8'
            'C4.5 13.9 2 11.3 2 7.6V2.8Zm0 3.4a3.6 3.6 0 1 0 0 7.2A3.6 3.6 0 0 0 8 4Z'
            'm-.7 1.2h1.4v2.3l1.6 1-.7 1.2-2.3-1.4Z"/></svg>\n')


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(os.path.relpath(path))


def main():
    write(f"scalable/apps/{APP_ID}.svg", icon(False))
    write(f"scalable/apps/{APP_ID}-light.svg", icon(False))
    write(f"scalable/apps/{APP_ID}-dark.svg", icon(True))
    write(f"symbolic/apps/{APP_ID}-symbolic.svg", SYMBOLIC)


if __name__ == "__main__":
    main()
