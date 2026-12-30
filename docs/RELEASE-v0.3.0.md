# Arara Dock v0.3.0

*English version below.*

## Português

![A barra do dock sozinha, sem fundo: grade de aplicativos, aplicativos, player de música, CPU e RAM, rede, lixeira e preferências](https://raw.githubusercontent.com/thierryrene/arara-dock/v0.3.0/docs/dock.png)

O Arara Dock é um dock independente para GNOME em X11, com aplicativos, janelas, música, uso do sistema e rede em uma só barra. Ele exige uma sessão X11: o Wayland não é suportado. Esta versão traz ícones novos para os botões do próprio dock e corrige as dicas que saíam da tela.

### O que mudou desde a 0.2.0

- **Ícones novos, em cores.** A grade de aplicativos, a área de trabalho, o histórico da área de transferência, a lixeira e as preferências agora têm o tamanho dos aplicativos, ficam na mesma linha e crescem sob o ponteiro do mesmo jeito. Antes, todos menos o das preferências eram símbolos pequenos, de uma cor só. A lixeira cheia mostra papéis.
- **Sem placa no tema Transparente.** Esses botões ficam direto sobre a área de trabalho, como os aplicativos.
- **Barra um pouco mais comprida.** Cada um deles ocupa agora o espaço de um aplicativo. Com os cinco ligados e o tamanho padrão, são cerca de 50 pixels a mais.
- **Dicas inteiras com o dock embaixo.** A dica cobria o ícone sob o ponteiro e saía da tela. Agora, nas quatro bordas, ela abre fora da barra.
- **Dicas que não cobrem o painel.** Com **Mostrar painel ao passar o mouse** desligado, a dica de um aplicativo com várias janelas podia ficar por cima do painel que as lista.
- **Menos memória logo depois de abrir, com o histórico da área de transferência e a área de trabalho ligados:** 47,5 MiB em vez de 52,0 (PSS), em uma rodada de cada versão em um servidor X aninhado, isto é, uma tela de teste dentro de uma janela. Os ícones antigos desses dois botões faziam o dock carregar uma biblioteca de SVG. O player e alguns painéis ainda a carregam quando aparecem.

A lista completa está no [histórico de mudanças](https://github.com/thierryrene/arara-dock/blob/main/CHANGELOG.md) (em inglês). Se você vem da 0.1.0, leia também as [notas da 0.2.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.2.0): elas explicam o botão da grade, os painéis nas cores do tema e o que muda em um tema criado por você.

### Instalar ou atualizar

Baixe o `arara-dock_0.3.0_all.deb` e o `SHA256SUMS` desta página. Se a pasta dos downloads ainda tem o `SHA256SUMS` de outra versão, apague-o antes: o navegador salvaria o novo com outro nome, e a conferência usaria o antigo. Depois, abra um terminal nessa pasta e rode:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.3.0_all.deb
```

O primeiro comando confere o arquivo baixado e deve citar `arara-dock_0.3.0_all.deb`. Se ele apontar falha, não instale o pacote: baixe-o de novo. O segundo instala o dock ou, se você já tem uma versão anterior, põe a nova no lugar dela. As preferências, os seus temas e o histórico de rede continuam como estão.

O pacote recomenda a `libxtst6`, que o `apt` instala junto, a não ser que esteja configurado para não instalar pacotes recomendados. Só o botão da grade a usa, no GNOME Shell 41 ou mais novo: sem ela, o clique abre só a visão geral. Se ela faltar, rode `sudo apt install libxtst6`.

**Se é a sua primeira vez,** abra o **Arara Dock** pelo menu de aplicativos. O [README](https://github.com/thierryrene/arara-dock/blob/main/README.md#pacote-deb) explica como iniciar o dock ao entrar no sistema, listar as guias do navegador, remover o pacote e trocar a pasta do projeto pelo pacote.

**Se está atualizando,** o dock aberto continua na versão antiga até ser reiniciado:

1. Clique no botão com dois controles, na ponta do dock, para abrir as preferências, e use **Encerrar Arara Dock**.
2. Abra o **Arara Dock** de novo pelo menu de aplicativos. O comando `arara-dock --version` deve responder `Arara Dock 0.3.0`.
3. Se você usa a extensão de guias, não precisa registrar o navegador outra vez: a ponte entre ele e o dock não mudou desde a 0.1.0.

**O zip** é a pasta do projeto, para rodar sem instalar: extraia-o e rode `./arara-dock` na pasta `arara-dock`. Ele não instala as dependências, que estão no [README](https://github.com/thierryrene/arara-dock/blob/main/README.md#instalar), nem a `libxtst6`. Para atualizar, encerre o dock e ponha a pasta nova no lugar da antiga: os atalhos criados com `./integrar` apontam para ela.

### O que foi testado

- **O pacote `.deb`**, pela integração contínua, em contêineres limpos do Ubuntu 20.04, 22.04 e 24.04: instalar com o `apt`, sem os pacotes recomendados, abrir o dock por dez segundos em um servidor X virtual, atualizar e remover sem deixar arquivos do pacote. A atualização testada é para uma cópia do mesmo pacote com outro número de versão.
- **Os ícones novos**, em um servidor X aninhado: tamanho e alinhamento nas quatro bordas e nos três tamanhos, zoom sob o ponteiro e contraste sobre branco, sobre preto e nos dez temas.
- **As dicas**, no mesmo tipo de servidor, nas quatro bordas.
- **A memória da 0.2.0 em uso real**, que as notas dela davam como não medida: depois de 32 horas em uma sessão do Ubuntu 20.04, eram 28 MiB (PSS) e mais 7 na área de troca.

### O que não foi verificado

- **Os ícones novos sobre papéis de parede variados** e em telas de alta densidade.
- **A atualização da 0.2.0 para a 0.3.0** em um computador em uso.
- **O zip:** a integração contínua o monta duas vezes e confere que as cópias são idênticas, mas não o extrai nem o executa.
- **O que as versões anteriores já listavam** continua assim, menos a memória em uso real. O principal é o botão da grade em uma sessão real do GNOME Shell. Veja as notas da [0.1.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.1.0) e da [0.2.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.2.0). Se algo não funcionar no seu computador, conte nas [issues](https://github.com/thierryrene/arara-dock/issues).

## English

![The bar in English, with every tile on, starting with the applications grid: the letters of the network totals are T, W and M, and the date is Sat 26 Dec](https://raw.githubusercontent.com/thierryrene/arara-dock/v0.3.0/docs/bar-en.png)

Arara Dock is a standalone dock for GNOME on X11, with apps, windows, music, system load and network in a single bar. It requires an X11 session: Wayland is not supported. This version brings new icons for the buttons of the dock itself and fixes the tooltips that ran off the screen.

### What changed since 0.2.0

- **New icons, in color.** The applications grid, show desktop, the clipboard history, the trash and the preferences are now as large as the apps, stand in line with them and grow under the pointer in the same way. Before, all but the one of the preferences were small symbols of a single color. A full trash shows papers.
- **No plate in the Transparent theme.** These buttons stand right on the desktop, like the apps.
- **A slightly longer bar.** Each of them now takes the room of an app. With all five on and the default size, that is about 50 pixels more.
- **Whole tooltips with the dock at the bottom.** The tooltip covered the icon under the pointer and ran off the screen. Now, on the four edges, it opens clear of the bar.
- **Tooltips that do not cover the panel.** With **Show panel on hover** off, the tooltip of an app with several windows could stay over the panel that lists them.
- **Less memory right after the start, with the clipboard history and show desktop on:** 47.5 MiB instead of 52.0 (PSS), in one run of each version on a nested X server, that is, a test screen inside a window. The old icons of these two buttons made the dock load an SVG library. The player and some panels still load it when they appear.

The full list is in the [changelog](https://github.com/thierryrene/arara-dock/blob/main/CHANGELOG.md). If you come from 0.1.0, read the [notes of 0.2.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.2.0) too: they explain the grid button, the panels in the colors of the theme and what changes in a theme of your own.

### Install or upgrade

Download `arara-dock_0.3.0_all.deb` and `SHA256SUMS` from this page. If your downloads folder still has the `SHA256SUMS` of another version, delete it first: the browser would save the new one under another name, and the check would use the old one. Then open a terminal in that folder and run:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.3.0_all.deb
```

The first command checks the downloaded file and should name `arara-dock_0.3.0_all.deb`. If it reports a failure, do not install the package: download it again. The second one installs the dock or, if you already have an earlier version, puts the new one in its place. Your settings, your themes and the traffic history stay as they are.

The package recommends `libxtst6`, which `apt` installs with it, unless it is set not to install recommended packages. Only the grid button uses it, on GNOME Shell 41 or later: without it, the click opens only the overview. If it is missing, run `sudo apt install libxtst6`.

**If this is your first time,** open **Arara Dock** from the applications menu. The [README](https://github.com/thierryrene/arara-dock/blob/main/README.en.md#the-deb-package) explains how to start the dock at login, list browser tabs, remove the package and move from the project folder to the package.

**If you are upgrading,** the dock that is open stays on the old version until it is restarted:

1. Click the button with two sliders, at the end of the dock, to open the preferences, and use **Quit Arara Dock**.
2. Open **Arara Dock** again from the applications menu. The command `arara-dock --version` should answer `Arara Dock 0.3.0`.
3. If you use the tabs extension, there is no need to register the browser again: the bridge between it and the dock has not changed since 0.1.0.

**The zip** is the project folder, to run without installing: extract it and run `./arara-dock` in the `arara-dock` folder. It does not install the dependencies, which are in the [README](https://github.com/thierryrene/arara-dock/blob/main/README.en.md#install), or `libxtst6`. To upgrade, quit the dock and put the new folder in the place of the old one: the shortcuts created with `./integrar` point to it.

### What was tested

- **The `.deb` package**, by continuous integration, in clean containers of Ubuntu 20.04, 22.04 and 24.04: installing with `apt`, without the recommended packages, opening the dock for ten seconds on a virtual X server, upgrading and removing without leaving files of the package. The upgrade tested is to a copy of the same package with another version number.
- **The new icons**, on a nested X server: size and alignment on the four edges and at the three sizes, zoom under the pointer, and contrast over white, over black and in the ten themes.
- **The tooltips**, on the same kind of server, on the four edges.
- **The memory of 0.2.0 in real use**, which its notes gave as not measured: after 32 hours on a session of Ubuntu 20.04, it was 28 MiB (PSS) and 7 more in swap.

### What was not verified

- **The new icons over varied wallpapers** and on high density displays.
- **The upgrade from 0.2.0 to 0.3.0** on a computer in use.
- **The zip:** continuous integration builds it twice and checks that the copies are identical, but does not extract or run it.
- **What earlier versions already listed** stays so, except for the memory in real use. The main point is the grid button on a real session of GNOME Shell. See the notes of [0.1.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.1.0) and [0.2.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.2.0). If something does not work on your computer, tell us in the [issues](https://github.com/thierryrene/arara-dock/issues).
