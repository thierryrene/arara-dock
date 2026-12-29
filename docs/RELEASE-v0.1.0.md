# Arara Dock v0.1.0

*English version below.*

## Português

Primeira versão publicada do Arara Dock, um dock independente para GNOME em X11. Ela exige uma sessão X11: o Wayland não é suportado.

### O que vem nela

- **Aplicativos e janelas:** fixados e em execução, janelas agrupadas, zoom progressivo, menu do botão direito, rolagem para trocar de janela e clique do meio para abrir outra.
- **Avisos:** marca nos aplicativos que pedem atenção, contadores e progresso publicados por eles, e ícones que saltam ao abrir e ao pedir atenção.
- **Arrastar e soltar:** aplicativos para fixar, arquivos para abrir e pastas para ter à mão, com separadores e trava.
- **Painel ao passar o mouse:** prévia de cada janela, destaque dela na tela e fechar pelo × ou pela tecla Delete. Guias do Chrome, Chromium e Firefox com a extensão opcional.
- **Música:** player MPRIS com capa, progresso e troca de player. A letra sincronizada vem desligada; quando ligada, título, artista, álbum e duração são enviados ao `lrclib.net`. As capas do Spotify também são opcionais e vêm desligadas: quando ligadas, são baixadas dos servidores de imagens do Spotify.
- **Sistema e rede:** CPU e memória com alertas opcionais, os cinco processos mais pesados, velocidade da rede e totais do dia, da semana e do mês. O histórico fica só no seu computador.
- **Outros blocos:** lixeira e, se você ligar, relógio, bateria, espaços de trabalho, mostrar a área de trabalho e histórico da área de transferência, só em memória. Cada bloco pode ser desligado e reordenado.
- **Dez temas**, entre eles o Transparente, que tira o corpo, a borda e a sombra da barra: os ícones, as pastas fixadas e o botão de preferências ficam direto sobre a área de trabalho, e cada um dos outros blocos tem a própria placa. Você também pode criar temas em JSON, alternar entre claro e escuro com o sistema e escolher a cor de destaque.
- **Posição:** em cima, embaixo, à esquerda ou à direita, com ajustes por monitor e quatro modos de ocultação.
- **Idiomas:** português do Brasil e inglês.

### Instalar

Baixe o `.deb` e o `SHA256SUMS` desta página e, na pasta dos downloads:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.1.0_all.deb
arara-dock
```

O primeiro comando confere o arquivo baixado. Se ele apontar falha, não instale o pacote: baixe-o de novo. O `apt` instala as dependências, todas do próprio Ubuntu, e o pacote compila os módulos para o Python da sua máquina, para o dock abrir mais rápido.

O dock também está no menu de aplicativos, como **Arara Dock**. Aberto pelo terminal, ele fecha junto com o terminal. Para encerrá-lo, clique no botão com dois controles na ponta do dock, que abre as preferências, e use **Encerrar Arara Dock**.

- **Iniciar ao entrar no sistema:** ligue a opção nas preferências ou rode `/usr/lib/arara-dock/integrar login`.
- **Guias do navegador:** carregue a extensão de `/usr/lib/arara-dock/browser/`, registre-a com `/usr/lib/arara-dock/integrar Firefox` (ou `Chrome <ID>`, `Chromium <ID>`) e siga o [guia de conexão](https://github.com/thierryrene/arara-dock/blob/main/docs/GUIAS.md).
- **Se você já usava a partir da pasta do projeto:** rode antes `./integrar uninstall` nela. Os atalhos antigos têm prioridade sobre os do pacote e continuariam abrindo o dock a partir da pasta.
- **Depois de atualizar o pacote:** encerre o dock com **Encerrar Arara Dock**, nas preferências, e abra-o de novo. Se usa a extensão, registre o navegador outra vez.
- **Antes de remover o pacote:** encerre o dock e rode `/usr/lib/arara-dock/integrar uninstall`, que apaga o atalho do menu, a inicialização automática e os hosts do navegador (o registro da extensão) criados na sua conta; o `apt` não faz isso. Depois, rode `sudo apt remove arara-dock`. As preferências e os seus temas em `~/.config/arara-dock` e o histórico de rede em `~/.local/share/arara-dock` ficam: apague-os à mão se não quiser guardá-los.

O `arara-dock-x11.zip` é a pasta do projeto, para rodar sem instalar: extraia-o e rode `./arara-dock` na pasta `arara-dock`. Ele não instala as dependências, que estão no [README](https://github.com/thierryrene/arara-dock/blob/main/README.md#instalar).

### O que foi testado

- **O pacote `.deb`**, pela integração contínua, em contêineres limpos do Ubuntu 20.04, 22.04 e 24.04: instalar com o `apt`, abrir o dock por dez segundos em um servidor X virtual, atualizar e remover sem deixar arquivos do pacote.
- **O dock em uma sessão GNOME real:** só no Ubuntu 20.04, a partir da pasta do projeto, desde 27 de dezembro de 2026. O uso diário e prolongado ainda está sendo validado.

### O que não foi verificado

- **O pacote `.deb`** em um computador com uma sessão GNOME em uso, a atualização da versão do Ubuntu com ele instalado, uma sessão real do Ubuntu 22.04 ou 24.04, o Debian e outras distribuições.
- **O `arara-dock-x11.zip`:** a integração contínua o monta e calcula a soma SHA-256, mas não o abre nem o executa.
- **Só conferidos em um servidor X aninhado, com janelas e dados de teste:** menu do botão direito, rolagem e clique do meio, pedidos de atenção, contadores e progresso, ícones que saltam, arrastes, prévias e destaque das janelas, troca entre dois players, letra da música, lista de processos, widget de rede, lixeira, pastas fixadas, histórico da área de transferência e os outros blocos opcionais, temas em arquivo, claro ou escuro conforme o sistema, tema Transparente, ocultação com janela maximizada, bordas laterais, interface em inglês e o comportamento com dois monitores. A letra não foi testada com um player real, nem os totais de rede ao longo de um mês inteiro.
- **Em telas reais:** reconectar um monitor, tela cheia e prévias de janelas aceleradas por GPU. A escala fracionária não foi testada.
- **A extensão** em navegadores reais. Ela não está em nenhuma loja.

O histórico da área de transferência guarda a senha copiada de um programa que não a marca como tal. Os itens em aberto estão no [plano](https://github.com/thierryrene/arara-dock/blob/main/PLANO.md); parte deles também está nas [issues](https://github.com/thierryrene/arara-dock/issues).

## English

First published version of Arara Dock, a standalone dock for GNOME on X11. It requires an X11 session: Wayland is not supported.

### What is in it

- **Apps and windows:** pinned and running apps, grouped windows, progressive zoom, a right-click menu, scrolling to switch windows and a middle click to open another one.
- **Notices:** a mark on apps asking for attention, the counters and progress they publish, and icons that bounce when opening and when asking for attention.
- **Drag and drop:** apps to pin them, files to open them and folders to keep them at hand, with separators and a lock.
- **Hover panel:** a preview of each window, a highlight of it on the screen and closing with the × or the Delete key. Chrome, Chromium and Firefox tabs with the optional extension.
- **Music:** an MPRIS player with cover, progress and player selection. Synced lyrics are off by default; when on, title, artist, album and duration are sent to `lrclib.net`. Spotify covers are optional and off by default too: when on, they are downloaded from Spotify's image servers.
- **System and network:** CPU and memory with optional alerts, the five heaviest processes, network speed and totals for today, this week and this month. The history stays on your computer.
- **Other tiles:** the trash and, if you turn them on, a clock, battery, workspaces, show desktop and a clipboard history kept in memory only. Each tile can be turned off and reordered.
- **Ten themes**, among them Transparent, which removes the body, the edge and the shadow of the bar: the icons, the pinned folders and the preferences button stand right on the desktop, and each of the other tiles has a plate of its own. You can also make your own themes in JSON, switch between light and dark with the system and choose an accent color.
- **Position:** top, bottom, left or right, with settings per monitor and four hiding modes.
- **Languages:** Brazilian Portuguese and English.

### Install

Download the `.deb` and `SHA256SUMS` from this page and, in the downloads folder:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.1.0_all.deb
arara-dock
```

The first command checks the downloaded file. If it reports a failure, do not install the package: download it again. `apt` installs the dependencies, all from Ubuntu itself, and the package compiles its modules for the Python of your machine, so that the dock opens faster.

The dock is also in the applications menu, as **Arara Dock**. Started from a terminal, it closes with that terminal. To quit it, click the button with two sliders at the end of the dock, which opens the preferences, and use **Quit Arara Dock**.

- **Starting at login:** turn the option on in the preferences or run `/usr/lib/arara-dock/integrar login`.
- **Browser tabs:** load the extension from `/usr/lib/arara-dock/browser/`, register it with `/usr/lib/arara-dock/integrar Firefox` (or `Chrome <ID>`, `Chromium <ID>`) and follow the [connection guide](https://github.com/thierryrene/arara-dock/blob/main/docs/GUIAS.md) (in Portuguese).
- **If you were running it from the project folder:** run `./integrar uninstall` there first. The old shortcuts take precedence over the packaged ones and would keep opening the dock from the folder.
- **After upgrading the package:** quit the dock with **Quit Arara Dock**, in the preferences, and open it again. If you use the extension, register the browser once more.
- **Before removing the package:** quit the dock and run `/usr/lib/arara-dock/integrar uninstall`, which deletes the menu entry, the login entry and the browser hosts (the registration of the extension) created in your account; `apt` does not do that. Then run `sudo apt remove arara-dock`. The settings and your themes in `~/.config/arara-dock` and the traffic history in `~/.local/share/arara-dock` stay: delete them by hand if you do not want to keep them.

`arara-dock-x11.zip` is the project folder, to run without installing: extract it and run `./arara-dock` in the `arara-dock` folder. It does not install the dependencies, which are in the [README](https://github.com/thierryrene/arara-dock/blob/main/README.en.md#install).

### What was tested

- **The `.deb` package**, by continuous integration, in clean containers of Ubuntu 20.04, 22.04 and 24.04: installing with `apt`, opening the dock for ten seconds on a virtual X server, upgrading and removing without leaving files of the package.
- **The dock on a real GNOME session:** only on Ubuntu 20.04, from the project folder, since 27 December 2026. Daily and prolonged use is still being validated.

### What was not verified

- **The `.deb` package** on a computer with a GNOME session in use, an upgrade of Ubuntu itself with it installed, a real session of Ubuntu 22.04 or 24.04, Debian and other distributions.
- **`arara-dock-x11.zip`:** continuous integration builds it and computes its SHA-256 sum, but does not open or run it.
- **Checked only on a nested X server, with test windows and data:** the right-click menu, scrolling and the middle click, requests for attention, counters and progress, bouncing icons, drags, window previews and the window highlight, switching between two players, lyrics, the process list, the network widget, the trash, pinned folders, the clipboard history and the other optional tiles, theme files, light or dark with the system, the Transparent theme, hiding from maximized windows, the side edges, the English interface and the behavior with two monitors. Lyrics were not tried with a real player, nor the network totals over a full month.
- **On real screens:** reconnecting a monitor, full screen and previews of GPU accelerated windows. Fractional scaling was not tested.
- **The extension** in real browsers. It is not in any store.

The clipboard history keeps a password copied from a program that does not mark it as one. The open items are in the [plan](https://github.com/thierryrene/arara-dock/blob/main/PLANO.md) (in Portuguese); some of them are also in the [issues](https://github.com/thierryrene/arara-dock/issues).
