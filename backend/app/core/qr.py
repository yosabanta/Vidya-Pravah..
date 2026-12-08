"""Server-side QR code image rendering using Python Segno."""

from __future__ import annotations

import io

import segno


def generate_qr_svg(
    opaque_token: str,
    scale: int = 6,
    border: int = 2,
    dark: str = "#07070F",
    light: str = "#FFFFFF",
) -> str:
    """Render an opaque backend token into a crisp SVG QR image via Segno."""
    qr = segno.make(opaque_token, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=scale, border=border, dark=dark, light=light, xmldecl=False)
    return buf.getvalue().decode("utf-8")


def generate_qr_data_uri(
    opaque_token: str,
    scale: int = 6,
    border: int = 2,
    dark: str = "#07070F",
    light: str = "#FFFFFF",
) -> str:
    """Render an opaque backend token into an SVG data URI via Segno."""
    qr = segno.make(opaque_token, error="m")
    return qr.svg_data_uri(scale=scale, border=border, dark=dark, light=light)
