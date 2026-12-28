# Arara Dock v0.1.0

> Rascunho das notas de versão. Nenhuma release ou tag foi criada. Revise contra o
> `CHANGELOG.md` antes de publicar, principalmente o que entrar depois deste texto.

## Português

Primeira versão publicada do Arara Dock, um dock independente para GNOME em X11.

### O que vem nela

- Aplicativos fixados e em execução, com janelas agrupadas, zoom progressivo e reordenação por arraste.
- Menu do botão direito, rolagem para trocar de janela e clique do meio para abrir outra.
- Aviso nos aplicativos que pedem atenção, contadores e barra de progresso publicados por eles.
- Arraste aplicativos para fixar, arquivos para abrir e pastas para ter à mão; separadores e trava.
- Painel ao passar o mouse com prévia de cada janela (`previews`, ligada por padrão); guias do
  Chrome, Chromium e Firefox com a extensão opcional.
- Player de mídia (MPRIS) com capa, progresso e troca de player. Letras sincronizadas são opcionais
  e vêm desligadas: quando ligadas, título, artista, álbum e duração são enviados ao `lrclib.net`.
- Monitor de CPU e memória com alertas, os cinco processos mais pesados e um bloco do sistema.
- Widget de rede com velocidade atual, totais de hoje, da semana e do mês e gráficos. O histórico
  fica só no seu computador. Pode mostrar bits e contar todas as interfaces.
- Lixeira na barra e, se você ligar, relógio, bateria, espaços de trabalho, mostrar a área de trabalho e
  histórico da área de transferência, só em memória. Cada bloco pode ser desligado e reordenado.
- Nove temas, temas próprios em arquivos JSON, claro ou escuro conforme o sistema e cor de destaque.
- Preferências por monitor, cantos, opacidade e quatro modos de ocultação, inclusive só com janela
  maximizada.
- Pacote `.deb`, além da execução direto da pasta do projeto.

### Requisitos

Sessão X11 (Wayland não é suportado). A interface está em português do Brasil.

### Instalar

```sh
sudo apt install ./arara-dock_0.1.0_all.deb
arara-dock
```

Para iniciar ao entrar no sistema, ligue a opção nas preferências ou rode
`/usr/lib/arara-dock/integrar login`. Para as guias do navegador, carregue a extensão de
`/usr/lib/arara-dock/browser/` e registre com `/usr/lib/arara-dock/integrar Firefox` (ou
`Chrome <ID>`, `Chromium <ID>`).

**Se você já usava a partir da pasta:** rode antes `./integrar uninstall` nela. Os atalhos antigos
do seu usuário têm prioridade sobre os do pacote e continuariam abrindo a pasta.

**Ao remover o pacote:** rode antes `/usr/lib/arara-dock/integrar uninstall`; os arquivos criados
na sua conta não são apagados pelo `apt`. Depois de atualizar, registre o navegador de novo para
atualizar a cópia do host.

### Limitações conhecidas

Alguns itens de verificação em sessão real continuam abertos, como reconectar um monitor e tela
cheia em telas reais. Contadores, lixeira, arrastes, histórico da área de transferência e o
comportamento com dois monitores só foram conferidos em um servidor X aninhado. O histórico da área de
transferência guarda a senha copiada de um programa que não a marca como tal. O dock fica só em cima
ou embaixo, e a escala fracionária não foi testada. Veja o `PLANO.md` e as issues.

## English

First published version of Arara Dock, a standalone dock for GNOME on X11.

### What is in it

- Pinned and running applications, with grouped windows, progressive zoom and drag to reorder.
- A right click menu, scrolling to switch windows and a middle click to open another one.
- A mark on applications asking for attention, and the counters and progress they publish.
- Drag applications to pin them, files to open them and folders to keep them at hand; separators and a
  lock.
- A hover panel with a preview of each window (`previews`, on by default); Chrome, Chromium and
  Firefox tabs with the optional extension.
- An MPRIS media player with cover, progress and player selection. Synced lyrics are opt-in and off
  by default: when on, title, artist, album and duration are sent to `lrclib.net`.
- A CPU and memory monitor with alerts, the five heaviest processes and a system block.
- A network widget with current speed, today, week and month totals and graphs. The history stays on
  your computer. It can show bits and count every interface.
- A trash tile and, if you turn them on, a clock, battery, workspaces, show desktop and a clipboard
  history kept in memory only. Each tile can be turned off and reordered.
- Nine themes, your own themes in JSON files, light or dark with the system and an accent color.
- Per-monitor settings, corner radius, opacity and four hiding modes, one of them only for maximized
  windows.
- A `.deb` package, besides running straight from the project folder.

### Requirements

An X11 session (Wayland is not supported). The interface is in Brazilian Portuguese.

### Install

```sh
sudo apt install ./arara-dock_0.1.0_all.deb
arara-dock
```

To start at login, turn the option on in the preferences or run
`/usr/lib/arara-dock/integrar login`. For browser tabs, load the extension from
`/usr/lib/arara-dock/browser/` and register it with `/usr/lib/arara-dock/integrar Firefox` (or
`Chrome <ID>`, `Chromium <ID>`).

**If you were running it from the folder:** run `./integrar uninstall` there first. The old per-user
entries take precedence over the packaged one and would keep starting the folder.

**Before removing the package:** run `/usr/lib/arara-dock/integrar uninstall`; `apt` does not delete
the files created in your account. After an upgrade, register the browser again to refresh the host
copy.

### Known limitations

Some real-session checks are still open, such as reconnecting a monitor and fullscreen on real
screens. Counters, the trash, drags, the clipboard history and two monitor behavior were checked only on
a nested X server. The clipboard history keeps a password copied from a program that does not mark it
as one. The dock sits only at the top or bottom, and fractional scaling is untested. See `PLANO.md` and
the issues.
