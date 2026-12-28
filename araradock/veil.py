"""Where the veil around a highlighted window goes. Pure geometry, in logical pixels.

Rectangles are (x, y, width, height).
"""
import math
from .core import overlaps


def logical(rect, scale):
    """Device pixels, which the X server counts in, to the pixels GTK draws in."""
    return tuple(n / scale for n in rect)


def stage(window, monitors):
    """The monitors the window can be seen on: none if it is wholly outside the screen."""
    return [monitor for monitor in monitors if overlaps(window, monitor)]


def bounds(rects):
    left, top = min(r[0] for r in rects), min(r[1] for r in rects)
    return (left, top, max(r[0] + r[2] for r in rects) - left,
            max(r[1] + r[3] for r in rects) - top)


def rounded_rows(rect, radius):
    """A rectangle with round corners as plain ones: a row per pixel only where it curves."""
    x, y, width, height = rect
    radius = int(min(radius, width / 2, height / 2))
    rows = [(x, y + radius, width, height - 2 * radius)]
    for i in range(radius):
        # Rounded towards the corner: the soft edge belongs to what is being spared.
        inset = int(radius - math.sqrt(radius ** 2 - (radius - i - .5) ** 2))
        rows += [(x + inset, y + i, width - 2 * inset, 1),
                 (x + inset, y + height - 1 - i, width - 2 * inset, 1)]
    return [row for row in rows if row[2] > 0 and row[3] > 0]


def subtract(rects, hole):
    x, y, width, height = hole
    left = []
    for rect in rects:
        if not overlaps(rect, hole):
            left.append(rect)
            continue
        rx, ry, rw, rh = rect
        top, bottom = max(ry, y), min(ry + rh, y + height)
        left += [part for part in (
            (rx, ry, rw, top - ry), (rx, bottom, rw, ry + rh - bottom),
            (rx, top, x - rx, bottom - top),
            (x + width, top, rx + rw - x - width, bottom - top)) if part[2] > 0 and part[3] > 0]
    return left


def veiled(monitors, spared):
    """The monitors minus the bar and the panel, given as (rectangle, corner radius)."""
    rects = list(monitors)
    for rect, radius in spared:
        for row in rounded_rows(rect, radius):
            rects = subtract(rects, row)
    return rects


def shared(rect, other):
    """Area that two rectangles have in common."""
    width = min(rect[0] + rect[2], other[0] + other[2]) - max(rect[0], other[0])
    height = min(rect[1] + rect[3], other[1] + other[3]) - max(rect[1], other[1])
    return max(0, width) * max(0, height)


def in_sight(window, monitors, spared):
    """How much of what the monitors have of a window is not behind the bar and the panel."""
    whole = sum(shared(window, monitor) for monitor in monitors)
    return whole and sum(shared(window, rect) for rect in veiled(monitors, spared)) / whole


def outline(window, area, width):
    """Middle of a line around the window, brought inside where the screen would cut it."""
    x, y, w, h = window
    left, top = max(x - width / 2, area[0] + width / 2), max(y - width / 2, area[1] + width / 2)
    right = min(x + w + width / 2, area[0] + area[2] - width / 2)
    bottom = min(y + h + width / 2, area[1] + area[3] - width / 2)
    return left, top, max(0, right - left), max(0, bottom - top)
