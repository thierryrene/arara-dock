<div align="center">

<img src="docs/assets/logo.svg" alt="Logo do Arara Dock: uma arara-vermelha pousada numa barra de vidro" width="140">

# Arara Dock

**Um dock independente para GNOME em X11, com janelas, música, uso do sistema e consumo de rede em uma só barra de vidro.**

O nome vem da arara, a ave colorida e barulhenta que ninguém deixa de notar. O projeto nasceu no Brasil.

[![CI](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml/badge.svg)](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)
![Plataforma: GNOME em X11](https://img.shields.io/badge/plataforma-GNOME%20%C2%B7%20X11-4a86cf)
![Python 3.8 ou mais recente](https://img.shields.io/badge/python-3.8%2B-3776ab)
![Testes: unidade, componentes, gráficos](https://img.shields.io/badge/testes-unidade%20%C2%B7%20componentes%20%C2%B7%20gr%C3%A1ficos-5b8c5a)

[Recursos](#recursos) • [Instalar](#instalar) • [Configurar](#configurar) • [Comparação com o Plank](#comparação-com-o-plank) • [Arquitetura](#arquitetura) • [Próximos passos](#próximos-passos)

**Português do Brasil** • [English](README.en.md)

<img src="docs/arara.png" alt="Arara Dock no tema Noite: seis aplicativos, player de música, anéis de CPU e RAM, velocidade da rede com o consumo de hoje, da semana e do mês, e botão de preferências" width="100%">

</div>

> As imagens desta página são renderizações dos widgets GTK reais sobre um fundo ilustrado, feitas pela suíte de testes. Faixas, letras, guias, players e nomes de processos são fictícios, e as janelas das prévias são janelas de teste. Os números do painel de rede também são inventados. As outras leituras são da máquina que rodou os testes, e os totais de consumo na barra cobrem só essa execução.

## Por que existe

O Arara Dock nasceu porque o [Plank](https://launchpad.net/plank), o dock que o inspirou, deixou de receber atualizações. A última versão do Plank é a 0.11.89, de [19 de agosto de 2019](https://raw.githubusercontent.com/ricotz/plank/master/NEWS), e o commit mais recente no [repositório do GitHub](https://github.com/ricotz/plank/commits/master/) é de 21 de dezembro de 2023 (consultas feitas em 28 de dezembro de 2026). Não encontramos um anúncio oficial de encerramento: "sem manutenção" descreve essa atividade.

Criar um fork era uma opção, e o [Plank Reloaded](https://github.com/zquestz/plank-reloaded) já faz isso bem: está ativo e também é voltado ao X11. O Arara Dock segue outro caminho, com uma base de código nova e pequena, construída em torno de três ideias:

- **Encontrar uma janela ou guia** sem perder o foco só porque o ponteiro passou por ali.
- **Música, uso do sistema e consumo de rede de relance**, sem ocupar espaço quando desligados.
- **Privacidade**: sem telemetria, sem leitura de perfis do navegador e com prévias de janelas que ficam no seu computador e podem ser desligadas.

## Situação atual

O Arara Dock funciona e é usado em uma área de trabalho real, mas ainda é novo. Antes de instalar, saiba que:

| Tema | Hoje |
| --- | --- |
| Versões | Nenhuma publicada ainda. O dock roda a partir do branch `main`. O que falta está no marco [First public release](https://github.com/thierryrene/arara-dock/milestone/5). |
| Servidor gráfico | Só X11. Não há backend Wayland, e o dock encerra com um aviso se a sessão não for X11. |
| Testado em | Ubuntu 20.04 com GNOME, GTK 3.24 e Python 3.8. A integração contínua também roda os testes que dispensam tela no Ubuntu 24.04 com Python 3.12. O dock em si não foi testado em outras versões e distribuições. |
| Idioma da interface | Só português do Brasil. |
| Extensão do navegador | Não publicada em lojas. É carregada manualmente e foi testada com um navegador simulado, não com navegadores reais. |
| Escala fracionária | Não testada. |
| Prévias de janelas | Novas. Conferidas com janelas de teste em um servidor X aninhado, ainda não com janelas reais aceleradas por GPU. Precisam de um compositor, que o GNOME sempre tem. |
| Widget de rede e letra da música | Novos. Conferidos em um servidor X aninhado. A letra ainda não foi testada com um player real, nem os totais ao longo de um mês inteiro. |
| Verificação em sessão real | Vários itens de aceite [continuam abertos](PLANO.md), como reconectar um monitor e usar tela cheia em telas reais. Eles são acompanhados nas [issues](https://github.com/thierryrene/arara-dock/issues). |

## Recursos

### Aplicativos e janelas

- Clique para abrir, focar ou minimizar. Com várias janelas, o clique abre uma lista para escolher.
- Fixe aplicativos buscando pelo nome ou ID, com ou sem acentos. Arraste os ícones no dock para reordenar.
- Um ponto indica aplicativo aberto e um traço marca o ativo, sempre do lado da borda da tela.
- Aplicativos web instalados pelo Chrome mantêm o próprio ícone, separados do navegador.
- Um segundo clique em um aplicativo lento não abre outra cópia.
- Se preferir, veja só as janelas do espaço de trabalho atual.

![A barra do dock sozinha, sem fundo: aplicativos, player de música, CPU e RAM, rede e preferências](docs/dock.png)

### Painel ao passar o mouse

Pare o ponteiro sobre um aplicativo aberto e um painel mostra **um cartão por janela, com miniatura ao vivo e título**, sem roubar o foco. Clique em um cartão para ir até a janela, ou no painel para usar o teclado: setas, Enter e Esc. A busca aparece com mais de quatro janelas ou sempre que houver guias.

<img src="docs/previews-grid.png" alt="Painel com seis janelas e campo de busca: quatro cartões mostram miniaturas, um mostra o ícone do aplicativo com a palavra Minimizada e outro, o ícone com as palavras Em outro espaço" width="100%">

<table>
<tr>
<td align="center" width="55%"><img src="docs/previews.png" alt="Painel de janelas com dois cartões, cada um com a miniatura acima do título; as janelas de teste são uma toda vermelha e outra toda azul" width="270"></td>
<td align="center" width="45%"><img src="docs/tabs.png" alt="Painel de guias com busca e doze guias simuladas de dois perfis, em lista de texto" width="220"></td>
</tr>
<tr>
<td align="center"><b>Miniaturas ao vivo</b><br>Atualizadas a cada segundo com o painel aberto.</td>
<td align="center"><b>Guias do navegador</b><br>Lista de texto, com a extensão opcional.</td>
</tr>
</table>

O cartão mostra o ícone do aplicativo no lugar da miniatura quando a janela está minimizada (**Minimizada**), em outro espaço de trabalho (**Em outro espaço**) ou não pôde ser lida (**Sem prévia**). Se preferir a lista simples de títulos, desligue **Prévia das janelas no painel** nas preferências. O que as prévias leem, e por quanto tempo, está em [Privacidade](#privacidade).

Com a [extensão opcional](#guias-do-navegador-opcional), o mesmo painel lista e ativa guias do navegador, agrupadas por janela e perfil, e indica quais estão tocando áudio. As guias aparecem sempre em lista de texto, sem miniaturas.

### Música, com letra opcional

<table>
<tr>
<td align="center" width="50%"><img src="docs/player.png" alt="Painel do player com capa, barra de progresso e controles" width="220"></td>
<td align="center" width="50%"><img src="docs/player-lyrics.png" alt="O mesmo painel com a letra abaixo dos controles: a linha de teste atual em negrito e as linhas em volta esmaecidas" width="220"></td>
</tr>
<tr>
<td align="center"><b>Player</b><br>Funciona com players compatíveis com MPRIS. Escolha a fonte quando houver várias e avance quando o player permitir.</td>
<td align="center"><b>Letra</b><br>Desligada por padrão. A letra sincronizada acompanha a reprodução.</td>
</tr>
</table>

As letras vêm do [LRCLIB](https://lrclib.net), um banco de letras aberto. Ligue **Mostrar letra da música (LRCLIB)** na aba **Widgets** das preferências. Quando só existe a letra simples, o painel a mostra como texto rolável. Para faixas instrumentais ou não encontradas, mostra um aviso curto. O recurso [envia dados da faixa a esse site](#privacidade): leia sobre isso antes de ligar.

As letras do próprio Spotify não são usadas, porque ele não oferece uma API pública para isso. Não há botão de curtir nem ligação com a sua conta do Spotify.

O dock lê as informações de reprodução pelo MPRIS e nunca captura áudio.

### Uso do sistema

<div align="center"><img src="docs/monitor.png" alt="Painel de desempenho em duas colunas: histórico de CPU e RAM, swap, pressão de memória e núcleos lógicos à esquerda; os cinco processos mais pesados e carga, tempo ligado, temperatura, disco, rede e bateria à direita" width="640"></div>

Os anéis na barra mostram CPU e RAM. O painel acrescenta as últimas 60 amostras, os núcleos lógicos, a swap e a pressão de memória (PSI).

A coluna da direita do painel de desempenho responde "o que está pesando nesta máquina?":

- **Cinco processos mais pesados**, agrupados por nome: `chrome ×54` é uma linha só. A ordem é por CPU, como parte da máquina toda, e depois por memória.
- **Sistema:** carga média, tempo ligado, temperatura da CPU, espaço em disco em `/`, velocidade da rede e bateria. A linha some quando a máquina não fornece o dado.

Dois limites a considerar. Os nomes são os curtos, guardados pelo kernel, com até 15 caracteres. A memória é a soma da memória residente de cada processo: páginas compartilhadas contam uma vez por processo, e o total de um navegador parece maior do que é. A CPU mostra um traço até haver duas leituras para comparar, cerca de um segundo depois de abrir o painel.

Os alertas são opcionais. Eles disparam após três amostras seguidas com 95% de CPU ou 90% de RAM e só rearmam dez pontos abaixo do limite.

### Rede

<img src="docs/network.png" align="right" width="300" alt="Painel de rede: gráficos de download e upload, velocidade atual e pico, totais de hoje, desta semana e deste mês, interfaces contadas e data de início dos registros">

Um bloco no dock mostra velocidade e consumo, sem precisar abrir o painel:

- **Velocidade**, à esquerda: download (↓) e upload (↑).
- **Consumo**, à direita, em três linhas pequenas: **H** de hoje, **S** desta semana e **M** deste mês. Cada uma soma download e upload. Pare o ponteiro sobre o bloco para ver o que as letras significam.

Para caber, o bloco abrevia as unidades: `460K/s` são 460 KiB/s e `1,2G` são 1,2 GiB. Os totais começam em MiB, então um tráfego muito pequeno aparece como `0M`.

Clique no bloco para ver os detalhes:

- **Os últimos 60 segundos** em dois gráficos na mesma escala, com a velocidade atual e o pico.
- **Totais** de hoje, desta semana (a partir de segunda-feira) e deste mês, com download e upload separados.
- **O que é contado:** as interfaces incluídas e a data de início dos registros.

Quando a máquina tem interfaces físicas, só elas são contadas. Assim, o tráfego que passa por contêineres, pontes e túneis de VPN não é somado duas vezes.

Os totais são a contagem do próprio dock, não a da sua operadora. Se o dock ficou fechado por um tempo, o tráfego desse período entra no dia atual quando ele volta a abrir. Isso só vale até o computador reiniciar: o que passar entre a reinicialização e a abertura do dock não é contado.

O bloco vem ligado. Para tirá-lo, desligue **Rede: velocidade e consumo** na aba **Widgets**.

<br clear="both">

### Temas e vidro

<img src="docs/assets/themes.svg" alt="Amostras de cor dos cinco temas: Noite, Oceano, Vidro, Ameixa e Neve" width="100%">

São cinco temas: **Noite** (o padrão), **Oceano**, **Vidro**, **Ameixa** e **Neve**. Cada um combina com quatro níveis de opacidade, quatro raios de canto, três tamanhos de ícone e ampliação de até 150%. Os ícones ocupam espaços fixos, então o zoom não empurra a barra.

![Arara Dock no tema Vidro sobre uma paisagem ilustrada](docs/vidro.png)

O vidro é transparência real desenhada com Cairo. Ele não desfoca o que está atrás, porque isso exigiria capturar a tela o tempo todo. Para uso diário sobre janelas claras, prefira 90% de opacidade: abaixo disso, o texto pequeno do Vidro pode perder contraste.

### Um perfil por monitor

Tema, opacidade, cantos, posição, tamanho, zoom e ocultação são lembrados para cada monitor físico, mesmo que ele mude de posição na lista ou vire o principal. Há um dock por vez, e você escolhe em qual monitor ele fica.

### Não atrapalha

| Modo de ocultação | O que acontece |
| --- | --- |
| **Nunca** | O dock reserva o próprio espaço, e janelas maximizadas não passam por baixo dele: param a 6 px da barra. A exceção é quando há outro monitor entre o dock e a borda da tela inteira. |
| **Quando sobreposto** | Ele se esconde quando qualquer janela visível do espaço atual o cobre. |
| **Automaticamente** | Ele fica escondido até você levar o ponteiro ao meio da borda escolhida. |

Uma opção separada esconde o dock em tela cheia. Também é possível desligar todas as animações. Os painéis abrem a 10 px da barra, nas duas bordas.

## Privacidade

- **Sem telemetria** e sem captura da tela para o efeito de vidro.
- **As prévias leem o conteúdo de outras janelas.** Para desenhar as miniaturas, o dock lê as janelas do aplicativo cujo painel está aberto. Isso acontece no seu computador e só enquanto esse painel está aberto: uma vez ao abrir, depois uma vez por segundo, e de novo se a lista de janelas mudar. Cada leitura é reduzida na hora. Só a cópia pequena fica guardada, em memória, e é descartada quando o painel fecha. Nada é gravado em disco nem enviado a lugar nenhum.
- **Janelas privadas do navegador aparecem nas miniaturas como qualquer outra.** O X11 não informa ao dock quais são privadas. As prévias vêm ligadas; para não usá-las, desligue **Prévia das janelas no painel** na aba **Interação**.
- **Só o nome dos processos.** Com o painel de desempenho aberto, o dock lê o nome e os contadores de CPU e memória de cada processo, nunca a linha de comando.
- **Os totais de rede ficam neste computador.** O widget de rede grava os bytes recebidos e enviados por dia em `~/.local/share/arara-dock/traffic.json`, um arquivo que só o seu usuário pode ler, por cerca de 400 dias. Ele registra quantidades, nunca sites nem programas, e não é enviado a lugar nenhum.
- **Duas conexões externas possíveis, ambas desligadas por padrão.** Nenhuma segue redirecionamentos, e o que elas trazem fica só em memória. Cada servidor também recebe seu IP.
  - **Capas do Spotify:** o dock busca imagens só em `i.scdn.co` e `i.spotifycdn.com`, que recebem o identificador da imagem.
  - **Letra:** com o painel do player aberto, o dock envia título, artista, álbum e duração da faixa atual para `lrclib.net`, uma vez por faixa. Isso vale para qualquer player selecionado, não só o Spotify. Com o painel fechado, nada é enviado.
- **Guias só com autorização.** A extensão envia títulos, IDs de guia e janela e indicadores de atividade e áudio, nunca o campo de endereço. Guias privadas ficam de fora, e o Arara Dock não armazena nada disso.
- **Preferências locais.** Elas ficam em um arquivo que só o seu usuário pode ler.

O título de uma janela ou guia pode ser pessoal. Desligue **Exibir títulos de janelas e guias** para escondê-los. Isso não esconde as miniaturas, que têm a própria opção.

## Instalar

**Requisitos:** sessão X11 com D-Bus, Python 3.8 ou mais recente, PyGObject, Cairo, GTK 3, GdkPixbuf e Wnck 3. Nenhum pacote do pip. No Ubuntu 20.04:

```sh
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 gir1.2-wnck-3.0
```

**Execute** a partir da pasta do projeto, sem sudo:

```sh
git clone https://github.com/thierryrene/arara-dock.git
cd arara-dock
./arara-dock
```

O comando é `arara-dock`, nunca só `arara`: esse nome já é de uma ferramenta de automação para TeX, sem relação com este projeto.

Antes, encerre um Plank que esteja na mesma borda. Abrir o Arara Dock com ele já em execução mostra as preferências.

**Integre à sua conta**, se gostar:

| Comando | Efeito |
| --- | --- |
| `./integrar menu` | Adiciona o Arara Dock ao menu de aplicativos |
| `./integrar login` | Inicia o dock ao entrar no sistema |
| `./integrar no-login` | Deixa de iniciar ao entrar |
| `./integrar uninstall` | Remove o atalho, a inicialização e os hosts do navegador |

Os atalhos apontam para a pasta atual; se movê-la, rode o comando de novo. Antes de desinstalar, remova a extensão do navegador e use **Encerrar Arara Dock** nas preferências. A desinstalação mantém a pasta do projeto, as suas preferências e o histórico de rede em `~/.local/share/arara-dock`; apague-os à mão se não quiser guardá-los.

## Configurar

Clique no botão com dois controles na ponta do dock. Nada é salvo até você clicar em **Aplicar**, e **Desfazer alterações** descarta as edições pendentes. A exceção é reordenar arrastando no próprio dock: isso é salvo na hora.

<table>
<tr>
<td width="50%"><img src="docs/settings.png" alt="Aba Aparência com prévia e opções de monitor, tema, posição, tamanho, cantos, opacidade, zoom e ocultação"></td>
<td width="50%"><img src="docs/apps.png" alt="Aba Aplicativos com busca e lista de aplicativos fixados"></td>
</tr>
<tr>
<td align="center"><b>Aparência</b>, com prévia antes de aplicar</td>
<td align="center"><b>Aplicativos</b>, para buscar, fixar e reordenar</td>
</tr>
</table>

<details>
<summary><b>Referência do arquivo de preferências</b></summary>

As preferências ficam em `~/.config/arara-dock/settings.json`, ou em `$XDG_CONFIG_HOME`, se definido. Encerre o dock antes de editar o arquivo à mão.

| Chave | Valores | Padrão |
| --- | --- | --- |
| `theme` | `noite`, `oceano`, `vidro`, `ameixa`, `neve` | `noite` |
| `edge` | `top` (em cima), `bottom` (embaixo) | `top` |
| `size` | 32, 42, 52 | 42 |
| `zoom` | 100, 115, 130, 150 | 130 |
| `opacity` | 65, 80, 90, 98 | 90 |
| `corners` | 4, 12, 20, 28 | 12 |
| `hide` | `none`, `smart`, `auto` | `none` |
| `delay` | 150, 350, 600, 1000 (ms até abrir o painel) | 350 |
| `monitor` | -1 para o monitor principal, ou o índice dele | -1 |
| `previews` | true, false (miniaturas das janelas no painel) | true |
| `network` | true, false (widget de rede e histórico de tráfego) | true |
| `lyrics` | true, false (letra de `lrclib.net` no painel do player) | false |
| `fullscreen`, `animations`, `hover`, `titles`, `media`, `metrics` | true, false | true |
| `workspace`, `tabs`, `alerts`, `remote` | true, false | false |
| `pins` | lista de IDs `.desktop`; vazia, nenhum aplicativo fixado | até seis favoritos do GNOME |
| `profiles` | valores por monitor, mantidos pela janela de preferências | vazio |

Se o arquivo estiver danificado ou tiver opções desconhecidas, o dock abre mesmo assim. Ele mantém o que entendeu, usa o padrão no restante, avisa e guarda o original em `settings.json.bak`. Uma lista de aplicativos fixados sem nada aproveitável volta aos fixados padrão.

O histórico de rede é outro arquivo, `~/.local/share/arara-dock/traffic.json`, ou em `$XDG_DATA_HOME`. Se ele estiver danificado, vale a mesma regra: os dias bons são mantidos e o original vai para `traffic.json.bak`.

</details>

### Guias do navegador (opcional)

Sem a extensão, o painel continua mostrando janelas. Para listar guias no Chrome, Chromium ou Firefox, carregue a extensão da pasta `browser/` e registre a ponte local, seguindo o [guia de conexão](docs/GUIAS.md). A extensão pede as permissões de guias, mensagens nativas e alarmes. Snap, Flatpak ou políticas corporativas podem bloquear as mensagens nativas.

## Comparação com o Plank

A comparação é com o Plank original, versão 0.11.89 mais os commits de 2023. O Plank faz várias coisas que o Arara Dock não faz.

| | Arara Dock | Plank |
| --- | --- | --- |
| Wayland | Não | Não |
| Escrito em | Python, GTK 3 | Vala, GTK 3 |
| Bordas da tela | Em cima, embaixo | Em cima, embaixo, esquerda, direita |
| Vários docks ao mesmo tempo | Não | Sim |
| Tamanho dos ícones | 32, 42 ou 52 px | 24 a 128 px |
| Ampliação | Até 150% | Até 200% |
| Modos de ocultação | 3, mais tela cheia | 6 |
| Ao passar o mouse | Painel com miniaturas das janelas e, opcionalmente, guias | Dica com o nome |
| Menu do botão direito com ações do aplicativo | Não | Sim |
| Player de música no dock | Incluído (MPRIS), com letra opcional | Não está entre os docklets incluídos |
| CPU e RAM | Anéis, histórico, núcleos, swap, PSI, alertas e os cinco processos mais pesados | Docklet de monitor de CPU |
| Rede | Velocidade e consumo por dia, semana e mês no dock, com gráficos no painel | Não está entre os docklets incluídos |
| Extensível com docklets | Não | Sim, sete incluídos |
| Ajustes por monitor | Sim, em um só dock | Por meio de docks separados |
| Idiomas da interface | Português do Brasil | Cerca de 60 traduções |
| Licença | MIT | GPL-3.0 |

Precisa de docklets, bordas laterais ou traduções no X11? O [Plank Reloaded](https://github.com/zquestz/plank-reloaded) provavelmente é a melhor escolha.

## Desempenho

Medianas de três rodadas de 10 segundos em 27 de dezembro de 2026, em um servidor X aninhado, com a configuração padrão, painéis fechados e sem interação:

| Estado | CPU (um núcleo) | RSS | PSS |
| --- | ---: | ---: | ---: |
| Repouso | 0,1% | 50,0 MiB | 22,9 MiB |
| Player informando uma faixa | 0,2% | 59,0 MiB | 25,7 MiB |

**Isolado, o Plank é mais leve.** Em uma rodada anterior única, de 5 segundos, o Plank em repouso usou 17,2 MiB de PSS e o Arara Dock, 28,8 MiB. Em uma leitura de 20 segundos na sessão real, com os dois abertos, ficaram na mesma faixa: 21,9 e 22,0 MiB. É uma amostra pequena demais para apontar um vencedor.

**As prévias de janelas, a lista de processos, a letra e o widget de rede vieram depois dessas rodadas.** Os três primeiros não trabalham com o painel fechado. Com os painéis abertos, no servidor aninhado, ler e reduzir uma janela de 1366x740 levou cerca de 5 a 9 ms (mediana), e uma varredura de cerca de 490 processos, 9 a 10 ms. Cada janela é lida uma vez por segundo, e os processos também. Nenhum desses custos foi medido em uma sessão real com janelas grandes em alta resolução.

**O widget de rede é o único acréscimo que trabalha o tempo todo.** Ele lê `/proc/net/dev` uma vez por segundo, no mesmo ritmo dos outros widgets, e só redesenha quando o texto muda. Os totais exibidos vêm da memória, não do arquivo de histórico, que é gravado no máximo uma vez por minuto. No servidor aninhado, a configuração padrão em repouso fica em cerca de 0,3 a 0,4% de CPU e 6 trocas de contexto voluntárias por segundo. Uma rodada anterior sem o widget deu 0,2% e 5, diferença que está dentro da variação entre rodadas.

**Na área de trabalho do dono**, com todos os widgets ligados e todos os painéis fechados, a última leitura, de 30 segundos em 28 de dezembro de 2026, deu 0,33% de um núcleo de CPU e 42 MiB de memória (PSS). É uma única amostra curta.

Os números cobrem só o processo do dock, não o compositor, a GPU ou a bateria. Valores de CPU tão baixos estão no limite da resolução do contador. O uso por horas ainda não foi medido. O [estudo técnico](docs/ESTUDO.md) traz o método, todas as tabelas e um vazamento de memória encontrado e corrigido no caminho.

## Arquitetura

Python e GTK, sem WebView e sem servidor. O núcleo não depende do GTK, então a maior parte das regras é testada sem tela.

```mermaid
flowchart LR
    X11["Janelas X11 (Wnck)"] --> apps
    MPRIS["Players (MPRIS)"] --> media
    PIXELS["Conteúdo das janelas (libX11)"] --> preview --> overview
    PROC["/proc e /sys"] --> core
    core <--> HISTORY["traffic.json"]
    LRCLIB["lrclib.net (opcional)"] --> lyrics --> widgets
    EXT["Extensão do navegador"] --> HOST["browser/host"] --> tabs
    tabs --> overview --> apps
    media --> widgets
    core --> widgets
    apps --> dock
    widgets --> dock
    settings --> dock
    glass --> dock
    dock --> xstrut --> WM["Espaço reservado na tela"]
```

| Módulo | Responsabilidade |
| --- | --- |
| [`core.py`](araradock/core.py) | Associação de janelas, métricas, lista de processos, histórico de rede, preferências e geometria, sem GTK |
| [`dock.py`](araradock/dock.py) | Janela principal, posição, ocultação e ciclo de vida do aplicativo |
| [`apps.py`](araradock/apps.py) | Lançadores, acompanhamento de janelas, zoom e arraste |
| [`overview.py`](araradock/overview.py) | Painel com um cartão por janela, ou a lista de texto com guias |
| [`preview.py`](araradock/preview.py) | Miniaturas das janelas lidas pela libX11, reduzidas na hora e nunca gravadas |
| [`widgets.py`](araradock/widgets.py) | Widgets de música, desempenho e rede e seus painéis |
| [`media.py`](araradock/media.py), [`covers.py`](araradock/covers.py) | Players MPRIS e capas opcionais dos servidores conhecidos |
| [`lyrics.py`](araradock/lyrics.py) | Letra opcional de `lrclib.net`, mantida só em memória |
| [`tabs.py`](araradock/tabs.py), [`browser/`](browser) | Consulta de guias por D-Bus, ponte nativa e extensões |
| [`glass.py`](araradock/glass.py), [`theme.css`](araradock/theme.css) | Materiais, sombra e ícones em Cairo, e estilos GTK |
| [`settings.py`](araradock/settings.py) | Janela de preferências e perfis por monitor |
| [`xstrut.py`](araradock/xstrut.py) | Reserva de espaço na tela pela libX11 |
| [`integrate.py`](araradock/integrate.py) | Menu, inicialização, registro do navegador e remoção |

## Testes

| Suíte | Comando | Precisa de |
| --- | --- | --- |
| Unidade, 76 testes | `/usr/bin/python3 -m unittest -v` | Nenhuma tela |
| Protocolo da extensão | `node tests/browser-unit.js` | Node.js |
| Componentes, 105 testes, cerca de 100 segundos | `ARARA_COMPONENTS=yes ./tests/check-ui.sh` | Servidor X isolado |
| Gráfica | `./tests/check-ui.sh` | Servidor X isolado; Mutter para o ensaio completo |
| Benchmark | `ARARA_ONLY=yes ARARA_BENCH=yes ./tests/check-ui.sh` | Servidor X isolado |

O [GitHub Actions](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml) roda os testes de unidade, o teste de protocolo da extensão e uma compilação para bytecode a cada pull request e a cada push no `main`. As suítes que precisam de um servidor X só rodam à mão.

As suítes de componentes e gráfica não tocam na sua área de trabalho. Usam uma pasta pessoal temporária, um D-Bus privado e um servidor X isolado: `xvfb-run`, se instalado; depois o servidor aninhado indicado em `ARARA_DISPLAY`; por fim, uma janela própria do Xephyr. Rode uma por vez em cada display.

Contagens de 28 de dezembro de 2026. Três verificações sensíveis a tempo falharam uma vez cada em muitas execuções. Uma já foi corrigida, e as outras duas estão em observação. Se uma falhar aí, rode a suíte de novo e conte qual foi nas [issues](https://github.com/thierryrene/arara-dock/issues).

`/usr/bin/python3 tools/package.py` gera um pacote portátil em `dist/arara-dock-x11.zip`, sem preferências pessoais.

## Próximos passos

Os itens abertos estão na [página de issues](https://github.com/thierryrene/arara-dock/issues), em dois marcos: [First public release](https://github.com/thierryrene/arara-dock/milestone/5) (primeira versão pública) e [Wayland](https://github.com/thierryrene/arara-dock/milestone/6). Em ordem de prioridade:

1. **Concluir a verificação em sessões reais:** prévias de janelas aceleradas por GPU e o custo com muitas janelas grandes, vários monitores, escala fracionária, papéis de parede claros, letra com players reais, um mês inteiro de totais de rede e uso prolongado.
2. **Testar a extensão em navegadores reais**, inclusive em pacotes Snap, e depois publicá-la.
3. **Traduzir a interface**, que só existe em português do Brasil.
4. **Avaliar outros provedores de guias**, como editores de código, só onde for possível listar e ativar guias de forma confiável.

Wayland exigiria um backend próprio e não é uma promessa. O [plano de produto](PLANO.md) traz os itens abertos e o histórico de correções, e o [changelog](CHANGELOG.md) (em inglês) lista o que mudou. Problemas e ideias vão para as [issues](https://github.com/thierryrene/arara-dock/issues/new/choose).

## Contribuir

Relatos de outras distribuições, monitores e players são especialmente úteis, assim como ajuda para traduzir a interface. As [issues abertas](https://github.com/thierryrene/arara-dock/issues) mostram o que está pendente. Comece pelo [CONTRIBUTING.md](CONTRIBUTING.md). Para vulnerabilidades, veja o [SECURITY.md](SECURITY.md). Os dois estão em inglês.

## Licença

O Arara Dock é distribuído sob a [Licença MIT](LICENSE).

## Agradecimentos

- [Plank](https://launchpad.net/plank), a inspiração, e [Plank Reloaded](https://github.com/zquestz/plank-reloaded), que o mantém vivo. Os dois foram estudados como referência. O Arara Dock é uma base de código nova, não um fork, e não copia código, temas nem preferências deles.
- Os projetos GTK, PyGObject, Wnck e Cairo, que fazem o trabalho pesado.
