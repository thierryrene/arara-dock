# Arara Dock v0.2.0

*English version below.*

## Português

O Arara Dock é um dock independente para GNOME em X11, com aplicativos, janelas, música, uso do sistema e rede em uma só barra. Ele exige uma sessão X11: o Wayland não é suportado. Esta versão traz um botão para a grade de aplicativos, painéis que seguem o tema e menos memória ocupada depois do uso.

### O que mudou desde a 0.1.0

- **Botão da grade de aplicativos.** Fica no início da barra e abre a grade do próprio GNOME, a mesma do atalho Super+A. No GNOME Shell 3.36 a 40, o dock pede a grade diretamente. Do 41 em diante, o GNOME Shell recusa esse pedido a programas comuns, e o dock aciona o atalho que você tem para mostrar os aplicativos; se não puder, abre a visão geral, a um passo da grade. O botão vem ligado, também para quem atualiza. Para mudá-lo de lugar ou removê-lo, abra a aba **Widgets** das preferências. [Mais detalhes](https://github.com/thierryrene/arara-dock/blob/main/README.md#grade-de-aplicativos).
- **Painéis no tema escolhido.** Os painéis de desempenho, rede, música, janelas, pastas, lixeira e área de transferência são claros nos temas Neve, Areia e Lavanda, escuros nos temas escuros e quase pretos no Transparente. Antes, eram sempre escuros.
- **Painéis opacos.** Eles não deixam mais ver o que está atrás, em nenhum tema. A opção **Opacidade do fundo** vale só para a barra ou, no Transparente, para as placas dos blocos.
- **Texto mais legível nos painéis,** como a letra da música, a dica do campo de busca e a linha selecionada. No tema Transparente, o menu do botão direito voltou a mostrar os separadores.
- **Menos memória ocupada depois do uso.** O dock devolve ao sistema a memória das prévias quando o último painel fecha, deixa no servidor X a imagem da janela em destaque, só enquanto o destaque dura, e gasta menos com capas e letras no player: as capas grandes, ou que não são PNG nem JPEG, são decodificadas em um processo separado, que termina logo depois. Em um teste com três janelas de 1920x1080 e dez usos do painel de janelas, ele terminou com cerca de 35 MiB, e não 53 <!-- TODO-0.2.0 -->.
- **Limites para as capas.** As que têm mais de 36 milhões de pixels (6000x6000) não são mais exibidas, nem as que levam mais de 10 segundos para decodificar no processo separado.
- **Novo nome do zip:** `arara-dock-0.2.0-x11.zip`, agora com a versão. Na 0.1.0, era `arara-dock-x11.zip`.

A lista completa está no [histórico de mudanças](https://github.com/thierryrene/arara-dock/blob/main/CHANGELOG.md) (em inglês).

### Instalar ou atualizar

Baixe o `arara-dock_0.2.0_all.deb` e o `SHA256SUMS` desta página. Se a pasta dos downloads ainda tem o `SHA256SUMS` da 0.1.0, apague-o antes: o navegador salvaria o novo com outro nome, e a conferência usaria o antigo. Depois, abra um terminal nessa pasta e rode:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.2.0_all.deb
```

O primeiro comando confere o arquivo baixado e deve citar `arara-dock_0.2.0_all.deb`. Se ele apontar falha, não instale o pacote: baixe-o de novo. O segundo instala o dock ou, se você já tem a 0.1.0, põe a versão nova no lugar dela. As preferências, os seus temas e o histórico de rede continuam como estão.

O pacote recomenda a `libxtst6`, que o `apt` instala junto, a não ser que esteja configurado para não instalar pacotes recomendados. Só o botão da grade a usa, no GNOME Shell 41 ou mais novo: sem ela, o clique abre só a visão geral. Se ela faltar, rode `sudo apt install libxtst6`.

**Se é a sua primeira vez,** abra o **Arara Dock** pelo menu de aplicativos. O [README](https://github.com/thierryrene/arara-dock/blob/main/README.md#pacote-deb) explica como iniciar o dock ao entrar no sistema, listar as guias do navegador, remover o pacote e trocar a pasta do projeto pelo pacote.

**Se está atualizando,** o dock aberto continua na versão antiga até ser reiniciado:

1. Clique no botão com dois controles, na ponta do dock, para abrir as preferências, e use **Encerrar Arara Dock**.
2. Abra o **Arara Dock** de novo pelo menu de aplicativos. O comando `arara-dock --version` deve responder `Arara Dock 0.2.0`.
3. Só se você usa a extensão de guias, registre o navegador outra vez, porque a sua conta guarda uma cópia da ponte entre ele e o dock. No Firefox, rode `/usr/lib/arara-dock/integrar Firefox`. No Chrome, rode `/usr/lib/arara-dock/integrar Chrome ID_DA_EXTENSAO`, com o identificador de 32 letras que aparece em `chrome://extensions`; no Chromium, troque `Chrome` por `Chromium`.

**O zip** é a pasta do projeto, para rodar sem instalar: extraia-o e rode `./arara-dock` na pasta `arara-dock`. Ele não instala as dependências, que estão no [README](https://github.com/thierryrene/arara-dock/blob/main/README.md#instalar), nem a `libxtst6`. Para atualizar, encerre o dock e ponha a pasta nova no lugar da antiga: os atalhos criados com `./integrar` apontam para ela.

### Se você criou um tema

Os seus arquivos em `~/.config/arara-dock/themes/` continuam funcionando, mas os painéis podem mudar de aparência:

- **A chave `panel`, que é opcional, agora indica um tema do mesmo tipo,** claro ou escuro, para os painéis usarem as cores dele. O que conta são as cores do tema, mesmo que `mode` diga outra coisa. Sem a chave, os painéis usam as cores do próprio tema. Antes, em um tema claro, usavam as do Noite.
- **Um tema claro que indicava um escuro,** como `"panel": "noite"`, passa a ter painéis claros. A chave é ignorada sem aviso, e você pode apagá-la. Não há mais como ter painéis escuros com um tema claro.
- **O texto dos painéis usa a cor `text` do tema.** Antes, era sempre claro.
- **Se esse texto não tiver contraste de 4,5:1 com `body` e `rim`,** o dock ajusta só os painéis: troca a cor do texto ou usa uma única cor de fundo. A barra continua como está no arquivo. Aberto pelo terminal, o dock avisa que o contraste é baixo; para escolher você mesmo as cores dos painéis, ajuste `text`, `body` ou `rim`.

### O que foi testado

- **O pacote `.deb`**, pela integração contínua, em contêineres limpos do Ubuntu 20.04, 22.04 e 24.04: instalar com o `apt`, sem os pacotes recomendados, abrir o dock por dez segundos em um servidor X virtual, atualizar e remover sem deixar arquivos do pacote. A atualização testada é para uma cópia do mesmo pacote com outro número de versão.
- **O botão da grade**, em um servidor X aninhado, isto é, uma tela de teste dentro de uma janela: com um substituto do GNOME Shell que aceita ou recusa o pedido, e com o gerenciador de janelas do GNOME recebendo um atalho enviado pelo clique.
- **Os painéis**, no mesmo tipo de servidor e com dados inventados: o contraste do texto e dos símbolos, medido nos dez temas e em dois arquivos de teste, um com cores difíceis de ler e outro com o `mode` trocado.
- **As capas do player**, em testes automáticos com imagens inventadas e sem usar a rede: capas grandes, acima do limite de pixels e em outros formatos, e um processo separado que falha ou demora, simulado.
- **A memória**, também em um servidor aninhado, com janelas de teste.

### O que não foi verificado

- **O botão da grade em uma sessão real do GNOME Shell,** de qualquer versão. Se ele não funcionar na sua, conte nas [issues](https://github.com/thierryrene/arara-dock/issues) a versão do GNOME e do Ubuntu.
- **Os painéis novos em uma sessão real,** e quanta memória se poupa no uso diário.
- **A atualização da 0.1.0 para a 0.2.0** em um computador em uso.
- **O zip:** a integração contínua o monta duas vezes e confere que as cópias são idênticas, mas não o abre nem o executa.
- **O que a 0.1.0 já listava** como não verificado continua assim: veja as [notas da 0.1.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.1.0).

## English

Arara Dock is a standalone dock for GNOME on X11, with apps, windows, music, system load and network in a single bar. It requires an X11 session: Wayland is not supported. This version brings a button for the applications grid, panels that follow the theme and less memory held after use.

### What changed since 0.1.0

- **Applications grid button.** It sits at the start of the bar and opens the grid of GNOME itself, the same one as Super+A. On GNOME Shell 3.36 to 40, the dock asks for the grid directly. From 41 on, GNOME Shell refuses that request from ordinary programs, and the dock presses the shortcut you have for showing the applications; if it cannot, it opens the overview, one step away from the grid. The button is on by default, also after an upgrade. To move or remove it, open the **Widgets** tab of the preferences. [More details](https://github.com/thierryrene/arara-dock/blob/main/README.en.md#applications-grid).
- **Panels in the chosen theme.** The performance, network, music, windows, folders, trash and clipboard panels are light in the Snow, Sand and Lavender themes, dark in the dark themes and nearly black in Transparent. Before, they were always dark.
- **Solid panels.** They no longer let what is behind them show through, in any theme. The **Background opacity** option applies only to the bar or, in Transparent, to the plates of the tiles.
- **Text that is easier to read in the panels,** such as the lyrics, the hint of the search field and the selected row. In the Transparent theme, the right-click menu shows its separators again.
- **Less memory held after use.** The dock gives the memory of the previews back to the system when the last panel closes, leaves the picture of the highlighted window in the X server, only while the highlight lasts, and spends less on covers and lyrics in the player: covers that are large, or neither PNG nor JPEG, are decoded in a separate process that ends right after. In a test with three 1920x1080 windows and ten uses of the window panel, it ended with about 35 MiB instead of 53 <!-- TODO-0.2.0 -->.
- **Limits for covers.** Those of more than 36 million pixels (6000x6000) are no longer shown, nor are those that take more than 10 seconds to decode in the separate process.
- **New name of the zip:** `arara-dock-0.2.0-x11.zip`, now with the version. In 0.1.0 it was `arara-dock-x11.zip`.

The full list is in the [changelog](https://github.com/thierryrene/arara-dock/blob/main/CHANGELOG.md).

### Install or upgrade

Download `arara-dock_0.2.0_all.deb` and `SHA256SUMS` from this page. If your downloads folder still has the `SHA256SUMS` of 0.1.0, delete it first: the browser would save the new one under another name, and the check would use the old one. Then open a terminal in that folder and run:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.2.0_all.deb
```

The first command checks the downloaded file and should name `arara-dock_0.2.0_all.deb`. If it reports a failure, do not install the package: download it again. The second one installs the dock or, if you already have 0.1.0, puts the new version in its place. Your settings, your themes and the traffic history stay as they are.

The package recommends `libxtst6`, which `apt` installs with it, unless it is set not to install recommended packages. Only the grid button uses it, on GNOME Shell 41 or later: without it, the click opens only the overview. If it is missing, run `sudo apt install libxtst6`.

**If this is your first time,** open **Arara Dock** from the applications menu. The [README](https://github.com/thierryrene/arara-dock/blob/main/README.en.md#the-deb-package) explains how to start the dock at login, list browser tabs, remove the package and move from the project folder to the package.

**If you are upgrading,** the dock that is open stays on the old version until it is restarted:

1. Click the button with two sliders, at the end of the dock, to open the preferences, and use **Quit Arara Dock**.
2. Open **Arara Dock** again from the applications menu. The command `arara-dock --version` should answer `Arara Dock 0.2.0`.
3. Only if you use the tabs extension, register the browser once more, because your account keeps a copy of the bridge between it and the dock. For Firefox, run `/usr/lib/arara-dock/integrar Firefox`. For Chrome, run `/usr/lib/arara-dock/integrar Chrome EXTENSION_ID`, with the 32-letter identifier shown in `chrome://extensions`; for Chromium, replace `Chrome` with `Chromium`.

**The zip** is the project folder, to run without installing: extract it and run `./arara-dock` in the `arara-dock` folder. It does not install the dependencies, which are in the [README](https://github.com/thierryrene/arara-dock/blob/main/README.en.md#install), or `libxtst6`. To upgrade, quit the dock and put the new folder in the place of the old one: the shortcuts created with `./integrar` point to it.

### If you made a theme

Your files in `~/.config/arara-dock/themes/` keep working, but the panels may look different:

- **The `panel` key, which is optional, now names a theme of the same kind,** light or dark, whose colors the panels use. What counts is the colors of the theme, even if `mode` says otherwise. Without the key, the panels use the colors of the theme itself. Before, in a light theme, they used those of Night.
- **A light theme that named a dark one,** as in `"panel": "noite"`, now gets light panels. The key is ignored without a warning, and you can delete it. There is no longer a way to have dark panels with a light theme.
- **The text of the panels uses the `text` color of the theme.** Before, it was always light.
- **If that text does not have a contrast of 4.5:1 with `body` and `rim`,** the dock adjusts the panels only: it changes the text color or uses a single background color. The bar stays as the file says. When started from a terminal, the dock warns that the contrast is low; to choose the colors of the panels yourself, adjust `text`, `body` or `rim`.

### What was tested

- **The `.deb` package**, by continuous integration, in clean containers of Ubuntu 20.04, 22.04 and 24.04: installing with `apt`, without the recommended packages, opening the dock for ten seconds on a virtual X server, upgrading and removing without leaving files of the package. The upgrade tested is to a copy of the same package with another version number.
- **The grid button**, on a nested X server, that is, a test screen inside a window: with a stand-in for GNOME Shell that accepts or refuses the request, and with the window manager of GNOME receiving a shortcut sent by the click.
- **The panels**, on the same kind of server and with made-up data: the contrast of the text and the symbols, measured in the ten themes and in two test files, one with colors that are hard to read and one with the wrong `mode`.
- **The covers of the player**, in automated tests with made-up images and without using the network: covers that are large, over the pixel limit and in other formats, and a separate process that fails or takes too long, simulated.
- **The memory**, also on a nested server, with test windows.

### What was not verified

- **The grid button on a real session of GNOME Shell,** of any version. If it does not work on yours, tell us the versions of GNOME and Ubuntu in the [issues](https://github.com/thierryrene/arara-dock/issues).
- **The new panels on a real session,** and how much memory is saved in daily use.
- **The upgrade from 0.1.0 to 0.2.0** on a computer in use.
- **The zip:** continuous integration builds it twice and checks that the copies are identical, but does not open or run it.
- **What 0.1.0 already listed** as not verified stays so: see the [notes of 0.1.0](https://github.com/thierryrene/arara-dock/releases/tag/v0.1.0).
