# Arara Dock v0.1.0

*English version below.*

## Português

Primeira versão publicada do Arara Dock, um dock independente para GNOME em X11. Ela exige uma sessão X11: o Wayland não é suportado.

### O que vem nela

- **Aplicativos e janelas:** fixados e em execução, janelas agrupadas, zoom progressivo, menu do botão direito, rolagem para trocar de janela e clique do meio para abrir outra.
- **Avisos:** marca nos aplicativos que pedem atenção, contadores e progresso publicados por eles, e ícones que saltam ao abrir e ao pedir atenção.
- **Arrastar e soltar:** aplicativos para fixar, arquivos para abrir e pastas para ter à mão, com separadores e trava.
- **Painel ao passar o mouse:** prévia de cada janela, destaque dela na tela e fechar pelo × ou pela tecla Delete. Guias do Chrome, Chromium e Firefox com a extensão opcional.
- **Música:** player MPRIS com capa, progresso e troca de player. A letra sincronizada vem desligada; quando ligada, título, artista, álbum e duração são enviados ao `lrclib.net`.
- **Sistema e rede:** CPU e memória com alertas opcionais, os cinco processos mais pesados, velocidade da rede e totais do dia, da semana e do mês. O histórico fica só no seu computador.
- **Outros blocos:** lixeira e, se você ligar, relógio, bateria, espaços de trabalho, mostrar a área de trabalho e histórico da área de transferência, só em memória. Cada bloco pode ser desligado e reordenado.
- **Dez temas**, entre eles o Transparente, sem barra: os ícones ficam direto sobre a área de trabalho, e cada bloco tem a própria placa. Também há temas próprios em JSON, claro ou escuro conforme o sistema e cor de destaque.
- **Posição:** em cima, embaixo, à esquerda ou à direita, com ajustes por monitor e quatro modos de ocultação.
- **Idiomas:** português do Brasil e inglês.

### Instalar

Baixe o `.deb` e o `SHA256SUMS` desta página e, na pasta dos downloads:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.1.0_all.deb
arara-dock
```

O primeiro comando confere o arquivo baixado: se ele apontar falha, não instale e baixe de novo. O `apt` instala as dependências, todas do próprio Ubuntu, e o pacote compila os módulos para o Python da sua máquina, para o dock abrir mais rápido.

- **Iniciar ao entrar no sistema:** ligue a opção nas preferências ou rode `/usr/lib/arara-dock/integrar login`.
- **Guias do navegador:** carregue a extensão de `/usr/lib/arara-dock/browser/`, registre-a com `/usr/lib/arara-dock/integrar Firefox` (ou `Chrome <ID>`, `Chromium <ID>`) e siga o [guia de conexão](https://github.com/thierryrene/arara-dock/blob/main/docs/GUIAS.md).
- **Se você já usava a partir da pasta do projeto:** rode antes `./integrar uninstall` nela. Os atalhos antigos têm prioridade sobre os do pacote e continuariam abrindo a pasta.
- **Depois de atualizar o pacote:** encerre o dock e abra-o de novo. Se usa a extensão, registre o navegador outra vez.
- **Antes de remover o pacote:** rode `/usr/lib/arara-dock/integrar uninstall`. O `apt` não apaga o que foi criado na sua conta.

O zip é a pasta do projeto, para rodar sem instalar. Ele não instala as dependências.

### O que foi testado

- **Este pacote**, pela integração contínua, em contêineres limpos do Ubuntu 20.04, 22.04 e 24.04: instalar com o `apt`, abrir o dock por dez segundos em um servidor X virtual, atualizar e remover sem deixar arquivos do pacote.
- **O dock em uso diário:** só no Ubuntu 20.04 com GNOME, a partir da pasta do projeto.

### O que não foi verificado

- **O pacote** em um computador com uma sessão GNOME em uso, a atualização da versão do Ubuntu com ele instalado, uma sessão real do Ubuntu 22.04 ou 24.04, o Debian e outras distribuições.
- **Só conferidos em um servidor X aninhado:** contadores, lixeira, arrastes, histórico da área de transferência, ícones que saltam, destaque da janela, bordas laterais, tema Transparente, interface em inglês e o comportamento com dois monitores.
- **Em telas reais:** reconectar um monitor, tela cheia e prévias de janelas aceleradas por GPU. A escala fracionária não foi testada.
- **A extensão** em navegadores reais. Ela não está em nenhuma loja.

O histórico da área de transferência guarda a senha copiada de um programa que não a marca como tal. Os itens em aberto estão no [plano](https://github.com/thierryrene/arara-dock/blob/main/PLANO.md) e nas [issues](https://github.com/thierryrene/arara-dock/issues).

## English

First published version of Arara Dock, a standalone dock for GNOME on X11. It requires an X11 session: Wayland is not supported.

### What is in it

- **Apps and windows:** pinned and running apps, grouped windows, progressive zoom, a right-click menu, scrolling to switch windows and a middle click to open another one.
- **Notices:** a mark on apps asking for attention, the counters and progress they publish, and icons that bounce when opening and when asking for attention.
- **Drag and drop:** apps to pin them, files to open them and folders to keep them at hand, with separators and a lock.
- **Hover panel:** a preview of each window, a highlight of it on the screen and closing with the × or the Delete key. Chrome, Chromium and Firefox tabs with the optional extension.
- **Music:** an MPRIS player with cover, progress and player selection. Synced lyrics are off by default; when on, title, artist, album and duration are sent to `lrclib.net`.
- **System and network:** CPU and memory with optional alerts, the five heaviest processes, network speed and totals for today, this week and this month. The history stays on your computer.
- **Other tiles:** the trash and, if you turn them on, a clock, battery, workspaces, show desktop and a clipboard history kept in memory only. Each tile can be turned off and reordered.
- **Ten themes**, among them Transparent, which has no bar: the icons stand right on the desktop, and each tile has a plate of its own. There are also your own themes in JSON, light or dark with the system and an accent color.
- **Position:** top, bottom, left or right, with settings per monitor and four hiding modes.
- **Languages:** Brazilian Portuguese and English.

### Install

Download the `.deb` and `SHA256SUMS` from this page and, in the downloads folder:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.1.0_all.deb
arara-dock
```

The first command checks the downloaded file: if it reports a failure, do not install it and download it again. `apt` installs the dependencies, all from Ubuntu itself, and the package compiles its modules for the Python of your machine, so that the dock opens faster.

- **Starting at login:** turn the option on in the preferences or run `/usr/lib/arara-dock/integrar login`.
- **Browser tabs:** load the extension from `/usr/lib/arara-dock/browser/`, register it with `/usr/lib/arara-dock/integrar Firefox` (or `Chrome <ID>`, `Chromium <ID>`) and follow the [connection guide](https://github.com/thierryrene/arara-dock/blob/main/docs/GUIAS.md) (in Portuguese).
- **If you were running it from the project folder:** run `./integrar uninstall` there first. The old entries take precedence over the packaged ones and would keep starting the folder.
- **After upgrading the package:** quit the dock and open it again. If you use the extension, register the browser once more.
- **Before removing the package:** run `/usr/lib/arara-dock/integrar uninstall`. `apt` does not delete what was created in your account.

The zip is the project folder, to run without installing. It does not install the dependencies.

### What was tested

- **This package**, by continuous integration, in clean containers of Ubuntu 20.04, 22.04 and 24.04: installing with `apt`, opening the dock for ten seconds on a virtual X server, upgrading and removing without leaving files of the package.
- **The dock in daily use:** only on Ubuntu 20.04 with GNOME, from the project folder.

### What was not verified

- **The package** on a computer with a GNOME session in use, an upgrade of Ubuntu itself with it installed, a real session of Ubuntu 22.04 or 24.04, Debian and other distributions.
- **Checked only on a nested X server:** counters, the trash, drags, the clipboard history, bouncing icons, the window highlight, the side edges, the Transparent theme, the English interface and the behavior with two monitors.
- **On real screens:** reconnecting a monitor, full screen and previews of GPU accelerated windows. Fractional scaling was not tested.
- **The extension** in real browsers. It is not in any store.

The clipboard history keeps a password copied from a program that does not mark it as one. The open items are in the [plan](https://github.com/thierryrene/arara-dock/blob/main/PLANO.md) (in Portuguese) and in the [issues](https://github.com/thierryrene/arara-dock/issues).
