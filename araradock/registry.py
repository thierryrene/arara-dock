"""The bar widgets, each declared once for the dock and for the preferences.

Internal only: nothing is discovered or loaded from outside the package. The factories import
what they build when called, so core can read the declarations without GTK.
"""
import os
import sys
from collections import namedtuple
from pathlib import Path

from .edges import upright
from .i18n import later, tr

# key is also the preference that turns the widget on; widgets of one group share separators.
# title and tip are translated where they are shown.
Spec = namedtuple('Spec', 'key title default factory tip group', defaults=(None, 'tiles'))


def column(dock):
    """On a side edge a widget has to fit the width of an icon."""
    return upright(dock.prefs['edge'])


def stacks(dock):
    from .stacks import Stacks
    return Stacks(dock.prefs, dock.error, lambda folders: dock.keep(folders=folders))


def media(dock):
    from .widgets import GLib, Music
    try:
        return Music(dock.error, dock.prefs['remote'], dock.prefs['lyrics'], column(dock),
                     dock.prefs['media_idle'])
    except GLib.Error:
        print(tr('MPRIS indisponível nesta sessão.'), file=sys.stderr)


def metrics(dock):
    from .widgets import Metrics
    return Metrics(dock.usage_history, dock.alerts if dock.prefs['alerts'] else (),
                   dock.prefs['netunit'] == 'bits', column(dock))


def network(dock):
    from .widgets import GLib, Network
    from .core import Traffic
    dock.traffic = dock.traffic or Traffic(
        Path(GLib.get_user_data_dir()) / 'arara-dock' / 'traffic.json')
    dock.traffic.count(dock.prefs['netscope'] == 'all')
    return Network(dock.traffic, dock.prefs['netunit'] == 'bits', column(dock))


def clock(dock):
    from .clocktile import Clock
    return Clock(narrow=column(dock))


def battery(dock):
    from .batterytile import Battery
    return Battery(narrow=column(dock))


def volume(dock):
    from .soundtile import SoundTile, offered
    return SoundTile(dock.error, dock.prefs) if offered() else None


def screen(dock):
    from .screentile import ScreenTile, offered
    return ScreenTile(dock.error, dock.prefs) if offered() else None


def quiet(dock):
    from .quiettile import QuietTile, offered
    return QuietTile(dock.prefs) if offered() else None


def power(dock):
    from .powertile import PowerTile
    return PowerTile(dock.error, dock.prefs)


def workspaces(dock):
    from .workspaces import Workspaces
    return Workspaces(narrow=column(dock))


def desktop(dock):
    from .showdesktop import ShowDesktop
    return ShowDesktop(dock.prefs)


def appgrid(dock):
    from .appgrid import offered
    from .gridtile import GridTile
    return GridTile(dock.error, dock.prefs) if offered(os.environ) else None


def clipboard(dock):
    from .clipboard import ClipboardTile, service
    dock.clipboard = service(dock.clipboard, True)  # The same watcher across rebuilds.
    return ClipboardTile(dock.clipboard, dock.prefs)


def trash(dock):
    from .trashtile import TrashTile
    return TrashTile(dock.error, dock.prefs)


# In the default order on the bar.
WIDGETS = (
    # In the group of the media tile: all three sit with the applications, unseparated.
    Spec('appgrid', later('Grade de aplicativos do GNOME'), True, appgrid,
         later('Abre a grade de aplicativos do GNOME Shell; em outros ambientes o botão não aparece'),
         group='media'),
    Spec('stacks', later('Pastas fixadas'), True, stacks,
         later('Escolha as pastas na página Aplicativos'), group='media'),
    Spec('media', later('Mídia em reprodução'), True, media, group='media'),
    Spec('metrics', later('CPU e memória em tempo real'), True, metrics),
    Spec('network', later('Rede: velocidade e consumo'), True, network,
         later('Totais por dia, guardados só neste computador')),
    Spec('clock', later('Relógio'), False, clock),
    Spec('battery', later('Bateria'), False, battery, later('Fica oculta em computadores sem bateria')),
    Spec('volume', later('Volume e microfone'), False, volume,
         later('Role sobre o ícone para ajustar; o botão do meio silencia')),
    Spec('screen', later('Brilho e Luz Noturna'), False, screen,
         later('Role sobre o ícone para ajustar o brilho; em telas sem esse ajuste, só a Luz Noturna')),
    Spec('quiet', later('Não Perturbe'), False, quiet,
         later('Liga e desliga os avisos do GNOME que aparecem na tela')),
    Spec('workspaces', later('Espaços de trabalho'), False, workspaces),
    Spec('desktop', later('Mostrar a área de trabalho'), False, desktop),
    Spec('clipboard', later('Histórico da área de transferência'), False, clipboard,
         later('Só textos, guardados na memória; senhas marcadas pelo gerenciador são ignoradas')),
    Spec('trash', later('Lixeira'), True, trash,
         later('Arraste arquivos até ela para movê-los para a lixeira')),
    Spec('power', later('Bloquear, suspender e desligar'), False, power,
         later('O GNOME pede confirmação antes de encerrar a sessão, reiniciar ou desligar')),
)
BY_KEY = {spec.key: spec for spec in WIDGETS}
KEYS = tuple(BY_KEY)
SWITCHES = {spec.key: spec.default for spec in WIDGETS}


def arrange(saved):
    """Every known widget once: the saved order, with missing ones near their default place."""
    order = list(dict.fromkeys(key for key in saved if key in BY_KEY))
    for index, key in enumerate(KEYS):
        if key not in order:
            before = [other for other in KEYS[:index] if other in order]
            order.insert(order.index(before[-1]) + 1 if before else 0, key)
    return order
