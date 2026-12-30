"""The lens: how large an icon gets under the pointer, the room it needs and its pace. No GTK."""
PACE = 170000  # microseconds from one size to another


def largest(prefs):
    """Size of an icon under the lens."""
    size = prefs['size']
    return round(size * prefs['zoom']/100) if prefs['animations'] else size


def slot(prefs):
    """Length along the bar and depth across it of the place of an icon, at rest or not."""
    size, limit = prefs['size'], largest(prefs)
    return max(size+8, limit), max(size+14, limit+8)


def eased(elapsed):
    """How much of the way is done, from 0 to 1."""
    return 1 - (1 - min(1, elapsed / PACE))**3
