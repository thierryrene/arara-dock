"""Reads an HTTP answer without setting its limit aside."""

PIECE = 64 * 1024


def bounded(response, limit):
    """Up to limit + 1 bytes: one more than allowed tells the caller that the answer is too long.

    In pieces, because http.client in Python 3.8 allocates and zeroes the size asked for, however short
    the answer is, and malloc keeps those pages resident in the arena of the worker thread.
    """
    parts, size = [], 0
    while size <= limit:
        part = response.read(min(PIECE, limit + 1 - size))
        if not part:
            break
        parts.append(part)
        size += len(part)
    return b''.join(parts)
