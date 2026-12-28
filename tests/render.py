"""Render actual GTK widgets against an optional illustration."""
import os
from pathlib import Path


def capture(window, name):
    print("captura:",name)
    if not os.environ.get('ARARA_PREVIEW'):
        return
    import cairo
    w, h = window.get_allocated_width(), window.get_allocated_height()
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    window.draw(cairo.Context(surface))
    surface.write_to_png(str(Path(os.environ['ARARA_PREVIEW']) / (name + '.png')))


def glass_preview(dock, filename='arara.png'):
    """Render the real GTK window over the settings illustration, not a user's desktop."""
    if not os.environ.get('ARARA_PREVIEW'):
        return
    import cairo
    from araradock.glass import horizon, rounded
    w, h = dock.get_size()
    width, height = w+108, h+152
    sheet = cairo.ImageSurface(cairo.FORMAT_ARGB32, width*2, height*2)
    cr = cairo.Context(sheet)
    cr.scale(2, 2)
    horizon(cr, width, height)
    cr.translate(54, height-h-26)
    for n in range(1, 15):
        rounded(cr, -n, 4-n*.5, w+n*2, h+n*1.55, dock.prefs['corners']+n*.65)
        cr.set_source_rgba(.02, .06, .19, .023)
        cr.fill()
    dock.draw(cr)
    sheet.write_to_png(str(Path(os.environ['ARARA_PREVIEW']) / filename))


