"""Original Arara materials, in GTK logical pixels. Never capture the desktop."""
import math
import cairo
from gi.repository import Gdk, GLib, Gtk
from .core import DEFAULTS, body_alpha
from .edges import flip, leading, placed, upright
from .themes import BADGE, MARK, TRACK, TRACK_ALPHA, find, ink, look_of, plate


def rounded(cr, x, y, width, height, radius):
    r = min(radius, width / 2, height / 2)
    cr.new_sub_path()
    for i, (cx, cy) in enumerate(((x+width-r, y+r), (x+width-r, y+height-r),
                                   (x+r, y+height-r), (x+r, y+r))):
        cr.arc(cx, cy, r, (i-1)*math.pi/2, i*math.pi/2)
    cr.close_path()


def gradient(x, y, stops):
    g = cairo.LinearGradient(0, 0, x, y)
    for pos, rgb, alpha in stops:
        g.add_color_stop_rgba(pos, *(n / 255 for n in rgb), alpha)
    return g


def material(cr, width, height, theme, opacity, composited=True, panel=False,
             corners=DEFAULTS['corners']):
    """A tinted body with separate inner/outer highlights and a dark lower lip."""
    if min(width, height) < 8:
        return
    cr.save()
    theme = find(theme)
    top, low, tint = theme.body, theme.rim, theme.reflection
    white = (255, 255, 255)
    radius = 0 if not composited else min(corners, 16 if panel else height / 2)
    rounded(cr, 0, 0, width, height, radius)
    cr.clip()
    if panel:
        sheet(cr, width, height, theme, radius)
        cr.restore()
        return
    alpha = body_alpha(theme, opacity, composited)
    cr.set_source(gradient(0, height, [(0, top, alpha), (.68, low, alpha), (1, top, alpha)]))
    cr.paint()
    cr.set_source(gradient(0, height, [(0, white, .19), (.11, tint, .07), (.5, tint, .01),
                                       (.89, white, .025), (1, white, .13)]))
    cr.paint()
    # A broad, asymmetric reflection. No timer or animated noise.
    cr.set_source(gradient(width, height * .25, [(0, tint, .12), (.27, tint, .015),
                                                  (.7, white, .00), (1, tint, .105)]))
    cr.paint()
    # Light catches the convex edge at each end of the glass.
    if composited:
        for x, y in ((radius, 0), (width-radius, height)):
            shine = cairo.RadialGradient(x, y, 0, x, y, height*1.25)
            shine.add_color_stop_rgba(0, .84, .95, 1, theme.shine)
            shine.add_color_stop_rgba(1, .84, .95, 1, 0)
            cr.set_source(shine)
            cr.paint()
    rounded(cr, 2, 2, width-4, height-4, max(0, radius-2))
    cr.set_line_width(2)
    cr.set_source(gradient(0, height, [(0, white, .20), (.13, white, .025),
                                       (.86, low, .035), (1, low, .3)]))
    cr.stroke()
    rounded(cr, .6, .6, width-1.2, height-1.2, max(0, radius-.6))
    cr.set_line_width(1)
    cr.set_source(gradient(width*.28, height, [
        (0, white, .76), (.24, white, .35), (.57, tint, .24), (.84, white, .55), (1, white, .31)]))
    cr.stroke()
    cr.restore()


def sheet(cr, width, height, theme, radius):
    """A panel is quieter than the bar: solid, lit from above, inside a line of one pixel."""
    white = (255, 255, 255)
    cr.set_source(gradient(0, height, [(0, theme.body, 1), (1, theme.rim, 1)]))
    cr.paint()
    # All of it stands above the desktop, so not even the lower end of a black theme is black.
    cr.set_source(gradient(0, height, [(0, white, .055), (1, white, .04)]))
    cr.paint()
    rounded(cr, .5, .5, width-1, height-1, max(0, radius-.5))
    cr.set_line_width(1)
    # White is no edge for a light panel over a white window.
    light = theme.mode == 'light'
    cr.set_source(gradient(0, height, [(0, theme.text if light else white, .24 if light else .2),
                                       (1, theme.text if light else white, .24 if light else .09)]))
    cr.stroke()


def bodiless(theme, composited):
    """Nothing is drawn behind the icons. Without a compositor that would be a black box."""
    return theme.floating and composited


SHADOW = 12  # transparent margin the dock window keeps around the bar


def shadow(cr, x, y, width, height, corners):
    """Depth around the bar, outside it only so the glass keeps its own tint."""
    radius = min(corners, width / 2, height / 2)
    cr.save()
    cr.rectangle(x-SHADOW, y-SHADOW, width+2*SHADOW, height+2*SHADOW)
    rounded(cr, x, y, width, height, radius)
    cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    cr.clip()
    for n in range(1, 11):
        rounded(cr, x-n, y+3-n, width+2*n, height+2*n, radius+n*.6)
        cr.set_source_rgba(.008, .04, .1, .028)
        cr.fill()
    cr.restore()


DEPTH = 22  # the same around a panel, which stands further from the desktop


def cast(cr, x, y, width, height, corners):
    """The shadow of a panel, fainter with the distance and a little lower than the panel."""
    left, top, right, bottom = cr.clip_extents()
    if x <= left and y <= top and right <= x + width and bottom <= y + height:
        return  # Only something on the panel is being painted again.
    fall, reach = 4, DEPTH - 4
    cr.save()
    cr.rectangle(x-DEPTH, y-DEPTH, width+2*DEPTH, height+2*DEPTH)
    rounded(cr, x, y, width, height, corners)
    cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    cr.clip()
    for n in range(1, reach):
        rounded(cr, x-n, y+fall-n, width+2*n, height+2*n, corners+n)
        cr.set_source_rgba(0, .01, .04, .05*(1 - n/reach))
        cr.fill()
    cr.restore()


def surface(widget, prefs, panel=False):
    look = look_of(prefs)
    theme = look.panel if panel else look.theme
    column = not panel and upright(prefs['edge'])
    cache = {}  # one rendered material: zoom frames repaint the bar behind the icons
    def draw(box, cr):
        x, y = 0, 0
        width, height = box.get_allocated_width(), box.get_allocated_height()
        if not panel:  # Which may be on its way to another length.
            x, y, width, height = box.body()
        if min(width, height) < 8:
            return False
        composited = box.get_screen().is_composited()
        if not panel and bodiless(theme, composited):
            return False
        key = (width, height, box.get_scale_factor(), composited, prefs['opacity'], prefs['corners'])
        if key not in cache:
            image = cr.get_target().create_similar(cairo.CONTENT_COLOR_ALPHA, width, height)
            pen, sides = cairo.Context(image), (width, height)
            if column:  # The same glass on its side, or its lights would stretch along the bar.
                pen.transform(cairo.Matrix(0, 1, 1, 0, 0, 0))
                sides = height, width
            material(pen, *sides, theme, prefs['opacity'],
                     composited, panel, corners=prefs['corners'])
            cache.clear()
            cache[key] = image
        cr.save()
        cr.set_source_surface(cache[key], x, y)
        cr.paint()
        cr.restore()
        return False
    widget.get_style_context().add_class('corners-' + str(prefs['corners']))
    widget.connect('draw', draw)
    widget.connect('destroy', lambda *_: cache.clear())


def texture(gicon, fallback, size, scale):
    """Resolve a launcher once at its largest useful resolution, not per zoom frame."""
    pixbuf = fallback
    if gicon:
        info = Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(
            gicon, size, scale, Gtk.IconLookupFlags.FORCE_SIZE)
        if info:
            try:
                pixbuf = info.load_icon()
            except GLib.Error:
                pass
    if not pixbuf:
        try:
            pixbuf = Gtk.IconTheme.get_default().load_icon(
                'application-x-executable', size*scale, Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            return None
    return Gdk.cairo_surface_create_from_pixbuf(pixbuf, 1, None)


def emblem(cr, source, x, y, size):
    if source is None:
        return
    cr.save()
    cr.translate(x, y)
    scale = size / max(source.get_width(), source.get_height())
    cr.scale(scale, scale)
    side = max(source.get_width(), source.get_height())  # whole pixels keep rest art sharp
    cr.translate((side-source.get_width())//2, (side-source.get_height())//2)
    cr.set_source_rgba(.015, .03, .08, .24)
    cr.mask_surface(source, 0, 1.8/scale)
    cr.set_source_surface(source, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    cr.paint()
    cr.restore()


def progress_bar(cr, x, y, size, fraction, fill):
    """Across the foot of the icon. Its own dark track keeps it legible on any theme or art."""
    width, height = size * .84, max(5, size * .12)
    left, top = x + (size-width)/2, y + size - height
    cr.save()
    rounded(cr, left, top, width, height, height/2)
    cr.set_source_rgba(*(n / 255 for n in TRACK), TRACK_ALPHA)
    cr.fill_preserve()
    cr.set_line_width(1)
    cr.set_source_rgba(1, 1, 1, .8)
    cr.stroke()
    if fraction > 0:
        inner = height - 2
        rounded(cr, left+1, top+1, max(inner, (width-2)*fraction), inner, inner/2)
        cr.set_source_rgb(*(n / 255 for n in fill))
        cr.fill()
    cr.restore()


def on_the_way(owner, name, rest):
    """The value of one of owner's movements while it runs; otherwise what its state says."""
    tween = getattr(owner, name, None)
    return tween.value if tween and tween.running else rest


def count_badge(cr, limit, x, y, size, text, scale=1):
    """A pill on the upper right corner, kept inside the tile at rest and under the lens."""
    height = max(12, size * .38)
    cr.save()
    cr.select_font_face('Ubuntu', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(height * .7)
    ink = cr.text_extents(text)
    width = max(height, ink.x_advance + height*.5)
    left = min(limit - width - 1, x + size + 3 - width)
    top = max(1, y - 3)
    if scale != 1:  # About its middle.
        middle = left + width/2, top + height/2
        cr.translate(*middle)
        cr.scale(scale, scale)
        cr.translate(-middle[0], -middle[1])
    rounded(cr, left-1, top-.2, width+2, height+2, height/2+1)  # soft drop on light themes
    cr.set_source_rgba(.03, .07, .14, .35)
    cr.fill()
    rounded(cr, left, top, width, height, height/2)
    cr.set_source(gradient(0, top+height, [(0, BADGE[0], 1), (1, BADGE[1], 1)]))
    cr.fill_preserve()
    cr.set_line_width(1.2)
    cr.set_source_rgba(1, 1, 1, .95)
    cr.stroke()
    cr.move_to(left + (width-ink.width)/2 - ink.x_bearing,
               top + (height-ink.height)/2 - ink.y_bearing)
    cr.set_source_rgb(1, 1, 1)
    cr.show_text(text)
    cr.new_path()  # The text leaves the pen at its end: the next arc would start with a line to it.
    cr.restore()


def icon_spot(area, btn, edge):
    """Where the square of an icon goes on its tile: x, y, size."""
    w, h = area.get_allocated_width(), area.get_allocated_height()
    if upright(edge):  # Worked out along and across the bar, then turned back.
        w, h = h, w
    size = min(btn.icon_size, w, h-8)
    x, y = (w-size)/2, (h-size-6)/2
    if size == btn.rest:  # snap to device pixels; zoom frames stay subpixel to move smoothly
        s = area.get_scale_factor()
        x, y = round(x*s)/s, round(y*s)/s
    y = h - size - y if leading(edge) else y
    return (y, x, size) if upright(edge) else (x, y, size)


def icon_box(area, btn, edge):
    """The art to use and where its square goes on the tile: source, x, y, size."""
    x, y, size = icon_spot(area, btn, edge)
    return btn.rest_texture if size == btn.rest else btn.texture, x, y, size


def paint_art(area, cr, btn, edge, fill=MARK):
    """The icon with what travels along when it bounces: its counter and progress, in fill."""
    source, x, y, size = icon_box(area, btn, edge)
    emblem(cr, source, x, y, size)
    mark = getattr(btn, 'mark', None)
    if mark:
        if mark.progress is not None:
            progress_bar(cr, x, y, size, mark.progress / 100, fill)
        if mark.count:
            count_badge(cr, area.get_allocated_width(), x, y, size, mark.count,
                        1.25 - .25*on_the_way(btn, 'popped', 1))


def glint(area, cr, btn, edge):
    """Light on the glass behind an icon under the lens, with the same finite animation."""
    size = icon_spot(area, btn, edge)[2]
    if size <= btn.rest:
        return
    w, h = area.get_allocated_width(), area.get_allocated_height()
    amount = (size - btn.rest) / max(1, btn.limit - btn.rest)
    cx, cy = w/2, h/2
    if upright(edge):
        cx = w*(.57 if leading(edge) else .43)
    else:
        cy = h*(.57 if leading(edge) else .43)
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, min(w, h)/2)
    g.add_color_stop_rgba(0, .68, .86, 1, .5*amount)
    g.add_color_stop_rgba(1, .68, .86, 1, 0)
    cr.set_source(g)
    cr.paint()


def paint_icon(area, cr, btn, tint, edge, fill=MARK, floating=False):
    """tint is the colour of the running and active marks, fill the one of the progress bar.

    With floating there is no glass: nothing to catch the light, and the marks need an outline
    to show on any wallpaper.
    """
    w, h = area.get_allocated_width(), area.get_allocated_height()
    if not floating:
        glint(area, cr, btn, edge)
    if getattr(btn, 'rise', None) is None:  # In the air, the dock window draws it instead.
        arrival = on_the_way(btn, 'arrival', 1)
        if arrival < 1:  # New on the bar: it grows out of its middle as it appears.
            x, y, size = icon_spot(area, btn, edge)
            cr.save()
            cr.push_group()
            cr.translate(x + size/2, y + size/2)
            cr.scale(.6 + .4*arrival, .6 + .4*arrival)
            cr.translate(-x - size/2, -y - size/2)
            paint_art(area, cr, btn, edge, fill)
            cr.pop_group_to_source()
            cr.paint_with_alpha(arrival)
            cr.restore()
        else:
            paint_art(area, cr, btn, edge, fill)
    # opened goes from no mark to a mark, stretched from the dot to the dash of the active one.
    opened = on_the_way(btn, 'opened', 1 if btn.xids else 0)
    if opened:
        stretched = on_the_way(btn, 'stretched',
                               1 if btn.get_style_context().has_class('focused') else 0)
        along, across = (h, w) if upright(edge) else (w, h)
        middle = 3.5 if leading(edge) else across - 3.5  # On the side of the screen edge.
        if stretched or opened < 1:  # At 0 this is the dot, at 1 the dash.
            length = (3.8 + 8.2*stretched) * opened
            depth = (3.8 - .8*stretched) * opened
            dash = along/2 - length/2, middle - depth/2, length, depth
            rounded(cr, *(flip(dash) if upright(edge) else dash), depth/2)
        else:
            dot = along/2, middle
            cr.arc(*(dot[::-1] if upright(edge) else dot), 1.9, 0, math.tau)
        if floating:
            cr.set_source_rgba(*(n / 255 for n in ink(tint)), .8)
            cr.set_line_width(2.6 * opened)
            cr.stroke_preserve()
        cr.set_source_rgba(*(n / 255 for n in tint), 1 if floating else .72 + .28*stretched)
        cr.fill()


def glyph(paint, size):
    """A small icon of our own, in the text colour of wherever it sits.

    The symbolic icons of a theme are SVG files, and the first one shown makes GTK load a whole
    library that then stays in memory: too much for what is always, or at every hover, in sight.
    """
    area = Gtk.DrawingArea(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    area.set_size_request(size, size)
    area.get_style_context().add_class('symbol')

    def draw(area, cr):
        context = area.get_style_context()
        Gdk.cairo_set_source_rgba(cr, context.get_color(context.get_state()))
        engrave(cr, paint, (area.get_allocated_width() - size) / 2,
                (area.get_allocated_height() - size) / 2, size)

    area.connect('draw', draw)
    return area


def engrave(cr, paint, x, y, size):
    """The same anywhere, in the colour set before."""
    cr.save()
    cr.new_path()
    cr.translate(x, y)
    cr.scale(size/16, size/16)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    paint(cr)
    cr.restore()


def cross(cr):
    for x in (4, 12):
        cr.move_to(x, 4)
        cr.line_to(16 - x, 12)
    cr.set_line_width(2)
    cr.stroke()


SIDE = 48  # The icons of the dock itself are drawn on a square of this side.
INK = .14, .21, .32


def own(cr, paint, x, y, size):
    """An icon of the dock itself, with the shadow of the launchers around it.

    Painted again at every size: few lines, and always sharp.
    """
    cr.save()
    cr.translate(x, y)
    cr.scale(size/SIDE, size/SIDE)
    cr.push_group()
    paint(cr)
    art = cr.pop_group()
    cr.save()
    cr.translate(0, 1.8*SIDE/size)
    cr.set_source_rgba(.015, .03, .08, .24)
    cr.mask(art)
    cr.restore()
    cr.set_source(art)
    cr.paint()
    cr.restore()


def rim(cr):
    """Around a square icon, a dark line and a light one: each shows where the other does not."""
    cr.set_line_width(1.1)
    for inset, colour in ((1.5, (*INK, .38)), (2.5, (1, 1, 1, .75))):
        rounded(cr, inset, inset, SIDE - 2*inset, SIDE - 2*inset, 12.5 - inset)
        cr.set_source_rgba(*colour)
        cr.stroke()


def plaque(cr):
    """The body of those that have no shape of their own."""
    rounded(cr, 2, 2, 44, 44, 10.5)
    cr.set_source(gradient(0, SIDE, [(.04, (248, 251, 255), 1), (.96, (155, 179, 208), 1)]))
    cr.fill()
    rim(cr)


def controls(cr):
    """Two switches, for the preferences."""
    plaque(cr)
    for y, x in ((16, 17), (32, 31)):
        rounded(cr, 9, y-5.8, 30, 11.6, 5.8)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.arc(x, y, 3.9, 0, math.tau)
        cr.set_source_rgb(.97, .99, 1)
        cr.fill()


def horizon(cr, w, h):
    """Illustrated coast used only inside the preferences preview."""
    cr.save()
    cr.scale(w, h)
    cr.set_source(gradient(.06, 1, [(0, (45, 113, 182), 1), (.42, (132, 196, 219), 1),
                                  (.69, (255, 203, 153), 1), (1, (236, 134, 97), 1)]))
    cr.paint()
    cr.save()
    cr.scale(h/w, 1)
    sun_x = .735*w/h
    g = cairo.RadialGradient(sun_x, .53, .04, sun_x, .53, .65)
    g.add_color_stop_rgba(0, 1, .86, .63, 1)
    g.add_color_stop_rgba(1, 1, .82, .64, 0)
    cr.set_source(g)
    cr.paint()
    cr.arc(sun_x, .53, .105, 0, math.tau)
    cr.set_source_rgb(1, .968, .84)
    cr.fill()
    cr.restore()
    # Layered headlands. The waterline stays visible through the preview.
    for start, path, color in [
            (.27, (.16, .06, .36, .77, .57, .66), (74, 129, 166)),
            (.13, (.19, .61, .20, .32, .42, .68), (50, 96, 145)),
            (.47, (.08, .33, .14, .66, .25, .71), (30, 73, 118))]:
        cr.move_to(0, start)
        cr.curve_to(*path)
        cr.line_to(0, .76)
        cr.close_path()
        cr.set_source(gradient(.16, .93, [(0, color, 1), (1, (112, 165, 191), 1)]))
        cr.fill()
    cr.rectangle(0, .675, 1, .325)
    cr.set_source(gradient(0, 1, [(.675, (107, 177, 199), 1), (1, (22, 79, 124), 1)]))
    cr.fill()
    for i in range(12):
        x = .735+.012*math.sin(i*1.7)
        width = .052 - .003*i
        cr.rectangle(x-width, .68+i*.026, width*2, .009)
        cr.set_source_rgba(1, .84, .61, .96-i*.068)
        cr.fill()
    cr.move_to(1, .19)
    cr.curve_to(.92, .17, .90, .69, .773, .75)
    cr.line_to(1, .85)
    cr.set_source_rgb(.10, .27, .43)
    cr.fill()
    cr.move_to(1, .34)
    cr.curve_to(.94, .47, .94, .93, .64, 1)
    cr.line_to(1, 1)
    cr.set_source_rgb(.07, .19, .33)
    cr.fill()
    cr.restore()


# Radius of the plates for each choice of corners, as in the stylesheet.
PLATE_CORNERS = {4: 3, 12: 9, 20: 14, 28: 18}


def sample_tile(cr, theme, opacity, corners):
    """A clock on its plate, 44 by 32: what opacity and corners change on a bar without a body."""
    rounded(cr, 0, 0, 44, 32, PLATE_CORNERS[corners] * 32/44)  # On the bar it is 44 high.
    cr.set_source_rgba(*(n / 255 for n in theme.body), plate(theme, opacity))
    cr.fill()
    cr.select_font_face('Ubuntu', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(13)
    text = cr.text_extents('10:24')
    cr.move_to(22 - text.width/2 - text.x_bearing, 16 - text.height/2 - text.y_bearing)
    cr.set_source_rgb(*(n / 255 for n in theme.text))
    cr.show_text('10:24')


def miniature(area, cr, settings):
    w, h = area.get_allocated_width(), area.get_allocated_height()
    theme, opacity = settings.look().theme, settings.read('opacity')
    bare = bodiless(theme, area.get_screen().is_composited())
    rounded(cr, 0, 0, w, h, 9)
    cr.clip()
    horizon(cr, w, h)
    corners = settings.read('corners') * .81
    size = settings.read('size') * .81
    edge = settings.read('edge')
    column = upright(edge)
    # A column has to fit the height of this picture: fewer icons, drawn smaller.
    icons = [btn.texture for btn in settings.dock.apps.launchers()[:3 if column else 6]]
    gap = size + 13
    tail = 31 + 52*theme.floating  # Around the button of the preferences, with a tile if it has one.
    width = gap * len(icons) + size + tail
    height = size + 22
    if column:
        scale = (h - 12) / (3 * (52*.81 + 13) + 52*.81 + tail)  # The largest icons still fit.
        width, height = height, width
        cr.translate(*placed(edge, (0, 0, w, h), (width*scale, height*scale), 11))
        cr.scale(scale, scale)
    else:
        y = 11 if edge == 'top' else h-height-11
        cr.translate((w-width)/2, y)
    for i in range(1, 1 if bare else 8):
        rounded(cr, -i*.6, 2-i*.35, width+1.2*i, height+i, corners+i*.35)
        cr.set_source_rgba(.02, .08, .16, .042)
        cr.fill()
    cr.save()
    if column:
        cr.transform(cairo.Matrix(0, 1, 1, 0, 0, 0))
        width, height = height, width
    if not bare:
        material(cr, width, height, theme, opacity,
                 composited=area.get_screen().is_composited(), corners=corners)
        cr.rectangle(width-size-22, 10, 1, height-20)
        cr.set_source_rgba(.9, .98, 1, .47)
        cr.fill()
    cr.restore()
    for i, source in enumerate(icons):  # The icons stay the right way up.
        spot = 12+i*gap, 10
        emblem(cr, source, *(spot[::-1] if column else spot), size)
    if theme.floating:
        cr.save()
        start = width - size - 72
        spot = (height/2-22, start) if column else (start, height/2-16)
        cr.translate(*spot)
        sample_tile(cr, theme, opacity, settings.read('corners'))
        cr.restore()
    spot = width-size-13, 10
    own(cr, controls, *(spot[::-1] if column else spot), size)
