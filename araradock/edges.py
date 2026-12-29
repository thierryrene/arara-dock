"""The four screen edges the dock can sit on. Pure geometry, in logical pixels.

Rectangles are (x, y, width, height). Everything is worked out for a bar along the top or the
bottom: a side edge is the same thing mirrored across the diagonal, there and back.
"""
EDGES = ('left', 'right', 'top', 'bottom')  # in the order of _NET_WM_STRUT


def upright(edge):
    """On a side edge the bar is a column."""
    return edge in ('left', 'right')


def leading(edge):
    """Do coordinates grow from this edge towards the middle of the screen?"""
    return edge in ('left', 'top')


def flip(rect):
    x, y, width, height = rect
    return y, x, height, width


def level(edge, *rects):
    """The rectangles as a bar on this edge sees them: along the bar first, then away from it."""
    return [flip(rect) if upright(edge) else tuple(rect) for rect in rects]


def placed(edge, area, size, gap):
    """Corner of a bar of that (width, height), centred along its edge of the area."""
    (x, y, length, depth), (_, _, width, height) = level(edge, area, (0, 0, *size))
    corner = x + (length - width) // 2, y + gap if leading(edge) else y + depth - height - gap
    return corner[::-1] if upright(edge) else corner


def beside(edge, bar, tile, size, gap, area):
    """Corner of a panel: past the bar, centred on its tile and kept inside the area."""
    bar, tile, area, (_, _, width, height) = level(edge, bar, tile, area, (0, 0, *size))
    x = tile[0] + (tile[2] - width) // 2
    y = bar[1] + bar[3] + gap if leading(edge) else bar[1] - height - gap
    corner = (max(area[0], min(x, area[0] + area[2] - width)),
              max(area[1], min(y, area[1] + area[3] - height)))
    return corner[::-1] if upright(edge) else corner
