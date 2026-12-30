"""The small icons of buttons and fields, drawn on a square of 16 units in the colour of the text.

Those of an icon theme are SVG files: the first one shown makes GTK load a whole library.
"""
import cairo

from .glass import cross, glyph, rounded

LINE = 1.8


def stroke(*points):
    """A line through the points."""
    def paint(cr):
        for point in points:
            cr.line_to(*point)
        cr.set_line_width(LINE)
        cr.stroke()
    return paint


def triangle(cr, x, width, tall=9.6):
    """Its base at x, its point width further on; the line around it rounds the corners."""
    cr.move_to(x, 8 - tall/2)
    cr.line_to(x + width, 8)
    cr.line_to(x, 8 + tall/2)
    cr.close_path()
    cr.set_line_width(1.6)
    cr.stroke_preserve()
    cr.fill()


def play(cr):
    triangle(cr, 4.6, 8)


def pause(cr):
    for x in (3.6, 9.2):
        rounded(cr, x, 2.6, 3.2, 10.8, 1)
    cr.fill()


def skip(direction):
    """To the track before or after: a triangle against a bar."""
    def paint(cr):
        cr.translate(8, 0)
        cr.scale(direction, 1)
        cr.translate(-8, 0)
        triangle(cr, 3.4, 6.6, 8.4)
        rounded(cr, 11.4, 3, 2, 10, 1)
        cr.fill()
    return paint


def add(cr):
    stroke((8, 3.2), (8, 12.8))(cr)
    stroke((3.2, 8), (12.8, 8))(cr)


def lens(cr):
    cr.arc(6.8, 6.8, 4.5, 0, 6.2832)
    cr.set_line_width(1.6)
    cr.stroke()
    stroke((10.2, 10.2), (13.6, 13.6))(cr)


def speaker(cr):
    """With two waves: something plays there."""
    for x, y in ((1.8, 6), (4.2, 6), (7.4, 3.2), (7.4, 12.8), (4.2, 10), (1.8, 10)):
        cr.line_to(x, y)
    cr.close_path()
    cr.set_line_width(1.2)
    cr.stroke_preserve()
    cr.fill()
    for radius in (3, 5.8):
        cr.arc(8, 8, radius, -.8, .8)
        cr.set_line_width(1.5)
        cr.stroke()


def warning(cr):
    for point in ((8, 2), (14.4, 13.2), (1.6, 13.2)):
        cr.line_to(*point)
    cr.close_path()
    cr.set_line_width(1.3)
    cr.stroke()
    rounded(cr, 7.35, 5.8, 1.3, 3.9, .6)
    rounded(cr, 7.35, 10.6, 1.3, 1.3, .6)
    cr.fill()


def battery(cr, percent, charging):
    """Filled as far as it is charged. A mark over it says that it is charging or nearly empty."""
    cr.push_group()
    cr.set_line_width(1.3)
    rounded(cr, .8, 4, 12.8, 8, 2.3)
    cr.stroke()
    rounded(cr, 14.5, 6.5, 1.1, 3, .5)
    cr.fill()
    level = max(1, 9.4 * percent/100)
    rounded(cr, 2.5, 5.7, level, 4.6, min(level/2, 1))
    cr.fill()
    if charging:
        for point in ((8.6, 1.4), (4, 8.9), (6.8, 8.9), (5.8, 14.6), (10.4, 7.1), (7.6, 7.1)):
            cr.line_to(*point)
        cr.close_path()
        cr.set_operator(cairo.OPERATOR_CLEAR)  # Apart from what is under it.
        cr.set_line_width(2)
        cr.stroke_preserve()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.fill()
    elif percent <= 10:
        rounded(cr, 6.6, 5.6, 1.3, 2.9, .6)
        rounded(cr, 6.6, 9.3, 1.3, 1.3, .6)
        cr.fill()
    cr.pop_group_to_source()
    cr.paint()


PAINTS = {
    'play': play, 'pause': pause, 'previous': skip(-1), 'next': skip(1),
    'back': stroke((9.8, 3.4), (5.2, 8), (9.8, 12.6)),
    'up': stroke((3.4, 9.8), (8, 5.2), (12.6, 9.8)),
    'down': stroke((3.4, 6.2), (8, 10.8), (12.6, 6.2)),
    'add': add, 'remove': stroke((3.2, 8), (12.8, 8)), 'close': cross,
    'search': lens, 'sound': speaker, 'warning': warning,
}


def symbol(name, size=18):
    return glyph(PAINTS[name], size)
