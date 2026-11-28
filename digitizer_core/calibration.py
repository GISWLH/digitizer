"""Axis-frame calibration that tolerates page rotation and shear.

Separable [pixel, value] anchors assume the x axis is exactly horizontal. A
scanned or slightly rotated page breaks that: 0.5 degrees across 800 px moves
the y position by 7 px, often beyond a 1% tolerance. Anchors written as
[x_pixel, y_pixel, value] carry the point actually clicked on each axis.

Each axis is a line P = A + t * u in pixels, with t the transformed value
(log10 for log axes). The x axis is the line where y equals its bottom value
and vice versa, so pixel(p) = O + t_x * u + t_y * v with a solvable origin O.
No resampling: the original pixels keep their coordinates.
"""
import math
import numpy as np
from ._thu.raster_digitizer_core import AxisCalibration, _transform_value, _inverse_value


def _line(anchors, scale):
    a = np.asarray(anchors, float)
    t = np.array([_transform_value(v, scale) for v in a[:, 2]])
    if len(a) < 2 or np.ptp(t) <= 0:
        raise ValueError("Each axis needs two anchors with distinct values.")
    design = np.column_stack([np.ones_like(t), t])
    coef, *_ = np.linalg.lstsq(design, a[:, :2], rcond=None)
    residual = a[:, :2] - design @ coef
    return coef[0], coef[1], residual, t


class FrameCalibration:
    """Affine map between original pixels and (transformed) data coordinates."""

    def __init__(self, x_anchors, y_anchors, x_scale="linear", y_scale="linear"):
        self.scales = (x_scale, y_scale)
        ax, u, rx, _ = _line(x_anchors, x_scale)
        ay, v, ry, _ = _line(y_anchors, y_scale)
        basis = np.column_stack([u, v])
        if abs(np.linalg.det(basis)) < 1e-9:
            raise ValueError("x and y axis anchors are parallel.")
        # ax = O + ty_axis * v ; ay = O + tx_axis * u
        ty_axis, tx_axis = np.linalg.solve(np.column_stack([v, -u]), ax - ay)
        self.origin = ax - ty_axis * v
        self.basis = basis
        self.inverse = np.linalg.inv(basis)
        self.residuals_pixels = np.concatenate([np.linalg.norm(rx, axis=1), np.linalg.norm(ry, axis=1)])
        angle_x = math.degrees(math.atan2(u[1], u[0]))
        angle_y = math.degrees(math.atan2(v[0], -v[1]))
        self.rotation_deg = angle_x
        self.shear_deg = angle_y - angle_x

    def transformed(self, px, py):
        t = self.inverse @ (np.array([px, py], float) - self.origin)
        return float(t[0]), float(t[1])

    def to_data(self, px, py):
        tx, ty = self.transformed(px, py)
        return _inverse_value(tx, self.scales[0]), _inverse_value(ty, self.scales[1])

    def errors(self, px, py, pixel_sigma=.75):
        """Data-space sigma from an isotropic pixel sigma plus anchor residuals."""
        rms = float(np.sqrt(np.mean(np.square(self.residuals_pixels)))) if len(self.residuals_pixels) else 0
        sigma = math.hypot(pixel_sigma, rms)
        tx, ty = self.transformed(px, py)
        out = []
        for row, t, scale in zip(self.inverse, (tx, ty), self.scales):
            s = float(np.linalg.norm(row)) * sigma
            out.append(abs(math.log(10) * 10**t * s) if scale == "log10" else s)
        return tuple(out)

    def rectifier(self, bounds):
        """Affine map from an axis-aligned evidence raster back to original pixels.

        Rectified X is linear in x and Y in y, at the frame's own resolution, with
        the plot's bottom-left corner fixed. Returns (2x3 dst->src matrix,
        rectified bounds, to_original(X, Y)). Only derived evidence maps are
        warped; reported coordinates are mapped back to the untouched source.
        """
        l, t, r, b = bounds
        su, sv = np.linalg.norm(self.basis[:, 0]), np.linalg.norm(self.basis[:, 1])
        corners = [self.transformed(*c) for c in ((l, b), (r, b), (l, t), (r, t))]
        tx_l = min(c[0] for c in corners[::2]); tx_r = max(c[0] for c in corners[1::2])
        ty_b = min(c[1] for c in corners[:2]); ty_t = max(c[1] for c in corners[2:])
        X0, Y0 = l - tx_l * su, b + ty_b * sv
        A = np.column_stack([self.basis[:, 0] / su, -self.basis[:, 1] / sv])
        c = self.origin - A @ np.array([X0, Y0])
        matrix = np.column_stack([A, c])
        rect = [l, int(round(b - (ty_t - ty_b) * sv)), int(round(l + (tx_r - tx_l) * su)), b]
        return matrix, rect, lambda X, Y: tuple(A @ np.array([X, Y]) + c), (X0, su)

    def report(self):
        return dict(model="axis_frame_affine", origin=self.origin.tolist(), basis=self.basis.tolist(),
                    rotation_deg=round(self.rotation_deg, 4), shear_deg=round(self.shear_deg, 4),
                    max_anchor_residual_px=float(self.residuals_pixels.max()) if len(self.residuals_pixels) else 0)


class SeparableCalibration:
    """The original THU model: x from the column, y from the row."""

    def __init__(self, xaxis, yaxis):
        self.x, self.y = xaxis, yaxis

    def to_data(self, px, py):
        return self.x.value_at_pixel(px), self.y.value_at_pixel(py)

    def errors(self, px, py, pixel_sigma=.75):
        return self.x.uncertainty_at_pixel(px, pixel_sigma=.75), self.y.uncertainty_at_pixel(py, pixel_sigma=pixel_sigma)

    def report(self):
        return dict(model="separable", x=self.x.report(), y=self.y.report())


def is_frame(config):
    anchors = [a for name in ("x", "y") for a in config["axes"][name]["anchors"]]
    lengths = {len(a) for a in anchors}
    if lengths not in ({2}, {3}):
        raise ValueError("Use [pixel, value] anchors for both axes, or [x_pixel, y_pixel, value] for both.")
    return lengths == {3}


def calibration(config):
    x, y = config["axes"]["x"], config["axes"]["y"]
    xs, ys = x.get("scale", "linear"), y.get("scale", "linear")
    if is_frame(config):
        return FrameCalibration(x["anchors"], y["anchors"], xs, ys)
    return SeparableCalibration(AxisCalibration.fit(x["anchors"], scale=xs), AxisCalibration.fit(y["anchors"], scale=ys))


def separable_anchors(config):
    """[pixel, value] pairs for drawing and legacy routes (x column / y row)."""
    if not is_frame(config):
        return config["axes"]["x"]["anchors"], config["axes"]["y"]["anchors"]
    return ([[a[0], a[2]] for a in config["axes"]["x"]["anchors"]],
            [[a[1], a[2]] for a in config["axes"]["y"]["anchors"]])
