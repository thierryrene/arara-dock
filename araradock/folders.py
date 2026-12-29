"""What a pinned folder shows when it opens. Toolkit-free; reads only when asked."""
import heapq
import os
import unicodedata
from collections import namedtuple

from .core import fold, is_folder
from .i18n import tr
from .pins import clean_uris, local_path

CAP = 40  # rows shown; the rest is one click away in the file manager
SCAN_LIMIT = 5000  # entries looked at, so a huge folder cannot stall the dock

Item = namedtuple('Item', 'name path folder')
# total counts the listable entries seen; partial means the folder was not read to the end.
Listing = namedtuple('Listing', 'items total partial error', defaults=((), 0, False, None))


def readable(name):
    """A file name as a label can show it: names are bytes and need not be UTF-8."""
    name = name.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace')
    return ''.join('?' if unicodedata.category(char) == 'Cc' else char for char in name)


def brief(name, limit=80):
    """A name or address of any length as part of a message: both ends of it."""
    if len(name) > limit:
        name = name[:limit//2 - 1] + '…' + name[-limit//2:]
    return readable(name)


def order(item):
    return not item.folder, fold(item.name), item.name


def list_folder(path, cap=CAP, scan_limit=SCAN_LIMIT):
    """Folders first, then files, without hidden entries. Never raises for what is on disk.

    Broken links, sockets and pipes are neither and are left out: opening them leads nowhere.
    """
    total = scanned = 0
    partial = False

    def entries(found):
        nonlocal total, scanned, partial
        for entry in found:
            if scanned >= scan_limit:
                partial = True
                return
            scanned += 1
            if entry.name.startswith('.'):
                continue
            try:  # Both follow links, so a link to a folder can be entered.
                folder = entry.is_dir()
                if not folder and not entry.is_file():
                    continue
            except OSError:
                continue
            total += 1
            yield Item(entry.name, entry.path, folder)

    try:
        with os.scandir(path) as found:
            items = heapq.nsmallest(cap, entries(found), key=order)
    except FileNotFoundError:
        return Listing(error=tr('Esta pasta não existe mais.'))
    except PermissionError:
        return Listing(error=tr('Sem permissão para ler esta pasta.'))
    except OSError:
        return Listing(error=tr('Não foi possível ler esta pasta.'))
    return Listing(tuple(items), total, partial)


def dropped_folders(uris):
    """The local folders among dropped items, once each. Looks at the disk, so only on a drop."""
    paths = (local_path(uri) for uri in clean_uris(uris))
    return list(dict.fromkeys(path for path in paths
                              if path and is_folder(path) and os.path.isdir(path)))


def folder_name(path):
    return readable(os.path.basename(path.rstrip('/')) or '/')
