"""Expert decisions after visual review of the zoomed crosshair images (verification/*_r4_*)
and the per-column pixel-class profiles (prof.py).

LINE_RANGE: hours where the blue line exists (start, end). All four lines start at h=0
(under/next to the red dash at the left panel edge) and end at h~23.83 (under the
red/black dash at the band's right edge), so no sampled position (0.25..23.75) is outside.

OVERRIDES[pid][hour] = ("hidden", reason) | ("ok", reason, unc_px) | ("y", pixel_y, reason[, unc_px])
Only positions where the expert decision differs from the automatic column-state rule are listed.
"""
LINE_RANGE = {"f05": (0.0, 23.83), "f06": (0.0, 23.83), "f07": (0.0, 23.83), "f08": (0.0, 23.83)}

OVERRIDES = {
    "f05": {
        1.25: ("ok", "accepted after review: line fully visible up to the left end of a red dash; "
                     "col 216 bottom AA pixel mixed with the dash end-cap (auto rule rejected it by 1.2 px)", 3.0),
        4.0: ("ok", "accepted after review: blue core (4 px) and crisp top edge fully visible; only the bottom "
                    "anti-alias fringe (~1 px) merges with the green GPP dash below", 3.2),
        12.75: ("hidden", "hidden after review: apex of a small peak; its top edge runs into the red dash, "
                          "so the peak maximum and the column centre cannot be determined"),
    },
    "f06": {
        11.75: ("hidden", "hidden after review: top of the column run is under the red dash (red pixels "
                          "directly on blue core in cols 1579-1580); centroid would be biased low"),
    },
    "f07": {
        12.75: ("hidden", "hidden after review: bottom of the column run runs straight into the red dash "
                          "(V tip continues under it); centroid would be biased high"),
    },
    "f08": {},
}
