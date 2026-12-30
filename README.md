<div align="center">

<img src="docs/assets/logo.svg" alt="Logo do Arara Dock: uma arara-vermelha pousada numa barra de vidro" width="140">

# Arara Dock

**Um dock independente para GNOME em X11, com janelas, música, uso do sistema e consumo de rede em uma só barra de vidro.**

[![CI](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml/badge.svg)](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)
![Plataforma: GNOME em X11](https://img.shields.io/badge/plataforma-GNOME%20%C2%B7%20X11-4a86cf)
![Python 3.8 ou mais recente](https://img.shields.io/badge/python-3.8%2B-3776ab)
![Testes: unidade, componentes, gráficos](https://img.shields.io/badge/testes-unidade%20%C2%B7%20componentes%20%C2%B7%20gr%C3%A1ficos-5b8c5a)

[Recursos](#recursos) • [Instalar](#instalar) • [Configurar](#configurar) • [Comparação com o Plank](#comparação-com-o-plank) • [Arquitetura](#arquitetura) • [Próximos passos](#próximos-passos)

**Português do Brasil** • [English](README.en.md)

<img src="docs/arara.png" alt="Arara Dock no tema Noite: botão da grade de aplicativos, seis aplicativos, player de música, anéis de CPU e RAM, velocidade da rede com o consumo de hoje, da semana e do mês, lixeira e botão de preferências" width="100%">

</div>

> As imagens desta página são renderizações dos widgets GTK reais sobre um fundo ilustrado, feitas com as ferramentas da suíte de testes. As exceções são a do destaque de janela e a do dock na lateral, capturadas em um servidor X aninhado com o gerenciador de janelas do GNOME. Faixas, letras, guias, players e nomes de processos são fictícios, e as janelas são ilustrações. Os números também são inventados: as leituras de CPU, memória, rede e bateria, os totais de consumo e os contadores sobre os ícones.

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
| Versões | A atual é a 0.3.0, de 30 de dezembro de 2026. As anteriores, 0.1.0 e 0.2.0, são do dia 29. As três estão na [página de releases](https://github.com/thierryrene/arara-dock/releases), cada uma com o [pacote `.deb`](#pacote-deb), o zip e as somas SHA-256. O que ainda falta está no [plano](PLANO.md); parte disso tem uma issue no marco [First public release](https://github.com/thierryrene/arara-dock/milestone/5). |
| Servidor gráfico | Só X11. Não há backend Wayland, e o dock encerra com um aviso se a sessão não for X11. |
| Testado em | Uma sessão real do Ubuntu 20.04 com GNOME, GTK 3.24 e Python 3.8, a partir da pasta do projeto, desde 27 de dezembro de 2026. O uso diário e prolongado ainda está sendo validado. A integração contínua também roda os testes que dispensam tela no Ubuntu 24.04 com Python 3.12, e instala o pacote e abre o dock por dez segundos em contêineres do Ubuntu 20.04, 22.04 e 24.04. O dock ainda não foi testado em uma sessão GNOME de outra versão ou distribuição. |
| Idioma da interface | Português do Brasil e [inglês](#idioma), conforme a sessão ou a sua escolha. O inglês é novo e ainda não foi usado em uma sessão real. |
| Extensão do navegador | Não publicada em lojas. É carregada manualmente e foi testada com um navegador simulado, não com navegadores reais. |
| Escala fracionária | Não testada. |
| Prévias de janelas | Novas. Conferidas com janelas de teste em um servidor X aninhado, ainda não com janelas reais aceleradas por GPU. Precisam de um compositor, que o GNOME sempre tem. |
| Widget de rede e letra da música | Novos. Conferidos em um servidor X aninhado. A letra ainda não foi testada com um player real, nem os totais ao longo de um mês inteiro. |
| Menu, contadores, arrastar e soltar, lixeira, pastas, área de transferência, temas em arquivo e ocultação com janela maximizada | Novos. Conferidos em um servidor X aninhado, com janelas de teste. Ainda não foram testados com aplicativos reais que publicam contadores, com a lixeira do GNOME (GVfs), com arrastes a partir de um gerenciador de arquivos, com um gerenciador de senhas nem com dois monitores físicos. |
| Ícones que saltam, destaque da janela, bordas laterais, interface em inglês e tema Transparente | Novos. Conferidos só em um servidor X aninhado, com janelas de teste e fundos desenhados. Faltam aplicativos reais, uma sessão real com o dock na lateral, dois monitores físicos, telas de alta densidade e papéis de parede reais. |
| Botão da grade de aplicativos, painéis que seguem o tema e menos memória retida depois do uso | Novos na 0.2.0. Conferidos em um servidor X aninhado, com um substituto do GNOME Shell no caso do botão, que ainda falta testar em uma sessão real, em cada versão. Depois de 32 horas em uma sessão real do Ubuntu 20.04, a 0.2.0 ocupava 28 MiB (PSS) e mais 7 na área de troca. |
| Ícones novos para os botões do próprio dock e dicas que abrem fora da barra | Novos na 0.3.0. Conferidos em um servidor X aninhado, nas quatro bordas, e os ícones também nos dez temas. Falta o uso diário, sobre papéis de parede reais. |
| [Blocos de volume, brilho, Não Perturbe e desligar](#blocos-do-sistema), e o [menu do ícone](#menu-do-ícone) que move janelas e abre arquivos recentes | Ainda sem versão: por enquanto, só na pasta do projeto. Conferidos em um servidor X aninhado, com dispositivos de som inventados, serviços simulados e dois monitores simulados. Faltam caixas de som e microfone reais, o PipeWire, uma tela de laptop, uma sessão GNOME de verdade e dois monitores físicos. |
| Verificação em sessão real | Vários itens de aceite [continuam abertos](PLANO.md), como reconectar um monitor e usar tela cheia em telas reais. Parte deles tem uma [issue](https://github.com/thierryrene/arara-dock/issues). |

## Recursos

### Aplicativos e janelas

- Clique para abrir, focar ou minimizar. Com várias janelas, o clique abre uma lista para escolher.
- Fixe aplicativos buscando pelo nome ou ID, com ou sem acentos, pelo menu do botão direito ou [arrastando-os até o dock](#arrastar-e-soltar). Arraste os ícones para reordenar.
- Um ponto indica aplicativo aberto e um traço marca o ativo, sempre do lado da borda da tela.
- Aplicativos web instalados pelo Chrome mantêm o próprio ícone, separados do navegador.
- Um segundo clique em um aplicativo lento não abre outra cópia.
- Se preferir, veja só as janelas do espaço de trabalho atual ou só as do monitor em que o dock está.

![A barra do dock sozinha, sem fundo: grade de aplicativos, aplicativos, player de música, CPU e RAM, rede, lixeira e preferências](docs/dock.png)

| Gesto no ícone | O que acontece |
| --- | --- |
| **Rolagem** | Percorre as janelas do aplicativo, começando pelas usadas mais recentemente. |
| **Clique do meio** | Abre mais uma janela. Um aplicativo que só aceita uma pode apenas voltar à frente. |
| **Botão direito** | Abre um menu com as ações do próprio aplicativo, a lista de janelas, [arquivos recentes e opções para movê-las](#menu-do-ícone), **Nova janela** (ou **Abrir**), **Fixar no dock** ou **Desafixar**, e **Fechar** (ou **Fechar todas**). |

O menu segue o tema GTK do sistema, não o tema do dock.

#### Menu do ícone

![Menu do botão direito de um ícone, com os submenus de arquivos recentes e de mover a janela](docs/icon-menu.png)

- **Mover janela para** (com várias, como em **Mover 3 janelas para**) leva as janelas do aplicativo a outro espaço de trabalho ou monitor, ou as deixa em **Todos os espaços**. Só aparecem destinos quando há mais de um.
- **No GNOME como vem instalado**, só o monitor principal tem espaços de trabalho. Para janelas em outro monitor, o menu oferece apenas os monitores. Testado em um Mutter aninhado, não no GNOME Shell.
- **Arquivos recentes** lista até cinco arquivos deste computador que o aplicativo abriu, do mais novo ao mais antigo. Um clique abre o arquivo com ele.
- **Só entra o que o aplicativo registra** na lista de arquivos recentes do GTK. A lista é lida quando o menu abre, e nada é guardado. Arquivos em pastas de rede ficam de fora.
- Para tirar o submenu, desligue **Arquivos recentes no menu do ícone**, na aba **Interação**. Ele também não aparece com os arquivos recentes desativados no sistema, em aplicativos web nem em terminais.

### Ícones que saltam

O ícone responde ao que acontece com o aplicativo, como na Dock do macOS:

- **Ao abrir pelo dock**, ele salta até a primeira janela nova aparecer, ou por cerca de 4,5 segundos. Vale para o clique, o clique do meio, o menu e um arquivo solto sobre o ícone.
- **Quando o aplicativo pede atenção**, ele salta três vezes. Um novo pedido faz o ícone saltar de novo.

O dock não muda de tamanho nem de lugar durante o salto, e nada roda depois que o ícone pousa. Para desligar, use **Ícones saltam ao abrir e ao pedir atenção**, na aba **Aparência**. Sem animações, nada salta, e as marcas continuam aparecendo.

Um aplicativo que demora mais do que isso para abrir para de saltar antes de a janela aparecer. Com a ampliação ligada e o ponteiro sobre o ícone, o salto é mais baixo.

### Avisos, contadores e progresso

- **Contorno âmbar no ícone:** uma janela do aplicativo pede atenção. A marca fica até você ir a essa janela. Se o dock estiver escondido, ele aparece por cerca de três segundos, a não ser que uma janela em tela cheia o esteja cobrindo.
- **Contador e barra de progresso:** aparecem quando o próprio aplicativo publica esses dados pela interface `LauncherEntry`, usada para mensagens não lidas e downloads, por exemplo. Acima de 99, o contador mostra `99+`. As marcas somem quando o aplicativo as retira ou encerra.

Os contadores vêm ligados. Para tirá-los, desligue **Contadores e progresso nos ícones** na aba **Interação**. O dock só escuta: não consulta nenhum serviço nem lê as suas notificações.

### Arrastar e soltar

| O que você solta | Onde | O que acontece |
| --- | --- | --- |
| Um aplicativo, vindo do menu ou do gerenciador de arquivos | No dock | Fica fixado no lugar em que caiu |
| Um arquivo | Sobre o ícone de um aplicativo | Abre com esse aplicativo |
| Uma pasta | Entre os ícones, ou sobre uma pasta fixada | Vira uma [pasta no dock](#pastas-no-dock) |
| Um arquivo ou uma pasta | Sobre a lixeira | Vai para a [lixeira](#outros-blocos-da-barra) |

Soltar um arquivo nunca o executa. Terminais, interpretadores e programas parecidos recusam o que for solto sobre eles, porque para eles um arquivo é código.

Para organizar os fixados em grupos, crie linhas divisórias com **Adicionar separador**, na aba **Aplicativos**, e arraste-as como os ícones. **Travar ícones**, na aba **Interação**, impede reordenar, fixar e desafixar no dock; os arquivos continuam podendo ser abertos com os aplicativos.

### Painel ao passar o mouse

Pare o ponteiro sobre um aplicativo aberto e um painel mostra **um cartão por janela, com ícone, título e miniatura ao vivo**, sem roubar o foco. Clique em um cartão para ir até a janela, no × dele para [fechá-la](#fechar-janelas-pelo-painel), ou no painel para usar o teclado: setas, Enter, Delete e Esc. A janela em uso tem o título em negrito e um ponto. Com um painel aberto, levar o ponteiro ao ícone vizinho troca de painel quase na hora. A busca aparece com mais de quatro janelas ou sempre que houver guias.

<img src="docs/previews-grid.png" alt="Painel com seis janelas, com a busca e a contagem no alto: quatro cartões mostram miniaturas, um mostra o ícone do aplicativo com a palavra Minimizada e outro, o ícone com as palavras Em outro espaço. O cartão sob o ponteiro está realçado e tem um × ao lado do título" width="100%">

<table>
<tr>
<td align="center" width="55%"><img src="docs/previews.png" alt="Painel de janelas com dois cartões, cada um com o ícone e o título acima da miniatura: a ilustração de uma praia e a de montanhas" width="285"></td>
<td align="center" width="45%"><img src="docs/tabs.png" alt="Painel de guias com busca e doze guias simuladas de dois perfis, em lista de texto" width="245"></td>
</tr>
<tr>
<td align="center"><b>Miniaturas ao vivo</b><br>Atualizadas a cada segundo com o painel aberto.</td>
<td align="center"><b>Guias do navegador</b><br>Lista de texto, com a extensão opcional.</td>
</tr>
</table>

O cartão mostra o ícone do aplicativo no lugar da miniatura quando a janela está minimizada (**Minimizada**), em outro espaço de trabalho (**Em outro espaço**) ou não pôde ser lida (**Sem prévia**). Se preferir a lista simples de títulos, desligue **Prévia das janelas no painel** nas preferências. O que as prévias leem, e por quanto tempo, está em [Privacidade](#privacidade).

#### Destaque da janela na tela

<img src="docs/highlight.png" alt="O dock no alto com o painel de três janelas aberto: o cartão Praia está sob o ponteiro, e a janela Praia aparece inteira na tela, com contorno azul, enquanto as outras janelas e o fundo ficam escurecidos" width="100%">

Pare o ponteiro sobre um cartão, ou escolha-o com as setas, e a janela aparece em destaque na tela: no lugar e no tamanho reais, mesmo que esteja atrás de outras, com um contorno em um tom claro da cor de destaque (azul-claro, se o tema não tiver uma) e o resto da tela escurecido. Nenhuma janela é movida, trazida para a frente ou recebe o foco.

- **O destaque some** quando o ponteiro sai dos cartões, quando você digita uma busca, clica em um cartão ou fecha o painel.
- **Ficam sem destaque** as janelas minimizadas, as de outro espaço de trabalho e as que estão quase todas atrás do painel e da barra. Nesses casos, a tela não escurece.
- **Precisa de um compositor**, que o GNOME sempre tem.

Para desligá-lo, use **Destacar a janela na tela ao passar pelo cartão**, na aba **Interação**.

#### Fechar janelas pelo painel

Use o **×** ao lado do título, que aparece no cartão sob o ponteiro ou escolhido com o teclado. Depois de clicar no painel, a tecla **Delete** fecha a janela selecionada, uma por toque: segurar a tecla não fecha as outras. Se o aplicativo perguntar algo antes de fechar, a pergunta aparece normalmente.

#### Guias do navegador no painel

Com a [extensão opcional](#guias-do-navegador-opcional), o mesmo painel lista e ativa guias do navegador, agrupadas por janela e perfil, e indica quais estão tocando áudio. As guias aparecem sempre em lista de texto, sem miniaturas.

### Música, com letra opcional

O bloco mostra a capa, o título e o artista. Com o ponteiro sobre ele, ou com o foco do teclado, os botões de anterior, tocar ou pausar e próxima ocupam o lugar do texto, e a dica diz a faixa. O clique abre o painel, e o **clique do meio** na capa toca ou pausa.

Sem nada tocando nem pausado, fica só o quadrado da capa, esmaecido. O painel oferece então os players abertos, parados, que aceitam começar. Para o bloco sumir nesse caso, desligue **Mídia: manter o bloco sem nada tocando**, na aba **Widgets**.

<table>
<tr>
<td align="center" width="50%"><img src="docs/player.png" alt="Painel do player com capa, barra de progresso e controles" width="250"></td>
<td align="center" width="50%"><img src="docs/player-lyrics.png" alt="O mesmo painel com a letra abaixo dos controles: a linha atual em negrito e as linhas em volta esmaecidas" width="250"></td>
</tr>
<tr>
<td align="center"><b>Player</b><br>Funciona com players compatíveis com MPRIS. Escolha a fonte quando houver várias e avance quando o player permitir.</td>
<td align="center"><b>Letra</b><br>Desligada por padrão. A letra sincronizada acompanha a reprodução.</td>
</tr>
</table>

As letras vêm do [LRCLIB](https://lrclib.net), um banco de letras aberto. Ligue **Mostrar letra da música (LRCLIB)** na aba **Widgets** das preferências. Quando só existe a letra simples, o painel a mostra como texto rolável. Para faixas instrumentais ou não encontradas, mostra um aviso curto. O recurso [envia dados da faixa a esse site](#privacidade): leia sobre isso antes de ligar.

As letras do próprio Spotify não são usadas, porque ele não oferece uma API pública para isso. Não há botão de curtir nem ligação com a sua conta do Spotify.

O dock lê as informações de reprodução pelo MPRIS e nunca captura áudio. Uma capa com mais de 36 milhões de pixels (6000x6000) não é exibida, nem uma que leve mais de 10 segundos para ser decodificada.

### Uso do sistema

<div align="center"><img src="docs/monitor.png" alt="Painel de desempenho em duas colunas: histórico de CPU e RAM, swap, pressão de memória e núcleos lógicos à esquerda; os cinco processos mais pesados e carga, tempo ligado, temperatura, disco, rede e bateria à direita" width="680"></div>

Os anéis na barra mostram CPU e RAM. O painel acrescenta as últimas 60 amostras, os núcleos lógicos, a swap e a pressão de memória (PSI).

A coluna da direita do painel de desempenho responde "o que está pesando nesta máquina?":

- **Cinco processos mais pesados**, agrupados por nome: `chrome ×54` é uma linha só. A ordem é por CPU, como parte da máquina toda, e depois por memória.
- **Sistema:** carga média, tempo ligado, temperatura da CPU, espaço em disco em `/`, velocidade da rede e bateria. A linha some quando a máquina não fornece o dado.

Dois limites a considerar. Os nomes são os curtos, guardados pelo kernel, com até 15 caracteres. A memória é a soma da memória residente de cada processo: páginas compartilhadas contam uma vez por processo, e o total de um navegador parece maior do que é. A CPU mostra um traço até haver duas leituras para comparar, cerca de um segundo depois de abrir o painel.

Os alertas são opcionais. Eles disparam após três amostras seguidas com 95% de CPU ou 90% de RAM e só rearmam dez pontos abaixo do limite.

### Rede

<img src="docs/network.png" align="right" width="330" alt="Painel de rede: gráficos de download e upload, velocidade atual e pico, totais de hoje, desta semana e deste mês, interfaces contadas e data de início dos registros">

Um bloco no dock mostra velocidade e consumo, sem precisar abrir o painel:

- **Velocidade**, à esquerda: download (↓) e upload (↑).
- **Consumo**, à direita, em três linhas pequenas: **H** de hoje, **S** desta semana e **M** deste mês. Cada uma soma download e upload. Pare o ponteiro sobre o bloco para ver o que as letras significam.

Para caber, o bloco abrevia as unidades: `460K/s` são 460 KiB/s e `1,2G` são 1,2 GiB. Os totais começam em MiB, então um tráfego muito pequeno aparece como `0M`.

Clique no bloco para ver os detalhes:

- **Os últimos 60 segundos** em dois gráficos na mesma escala, com a velocidade atual e o pico.
- **Totais** de hoje, desta semana (a partir de segunda-feira) e deste mês, com download e upload separados.
- **O que é contado:** as interfaces incluídas e a data de início dos registros.

Quando a máquina tem interfaces físicas, só elas são contadas. Assim, o tráfego que passa por contêineres, pontes e túneis de VPN não é somado duas vezes.

Duas opções na aba **Widgets** mudam esse comportamento:

- **Rede: unidades.** O padrão é bytes. **Bits (mb)** mostra `1.6 mb/s`, em base 1000, como alguns monitores da barra superior do GNOME. Divida por 8 para obter bytes.
- **Rede: interfaces contadas.** **Todas (inclui Docker)** conta todas as interfaces, menos a de loopback, e o tráfego entre contêineres passa a entrar na soma. Trocar a opção não apaga os totais: a contagem continua dali em diante com o novo conjunto.

Os totais são a contagem do próprio dock, não a da sua operadora. Se o dock ficou fechado por um tempo, o tráfego desse período entra no dia atual quando ele volta a abrir. Isso só vale até o computador reiniciar: o que passar entre a reinicialização e a abertura do dock não é contado.

O bloco vem ligado. Para tirá-lo, desligue **Rede: velocidade e consumo** na aba **Widgets**.

<br clear="both">

### Outros blocos da barra

![A barra no tema Mata com quase todos os blocos ligados: a grade de aplicativos, um ícone com contador e progresso, outro com o contorno âmbar de atenção, cinco pastas, o player sem nada tocando, CPU e RAM, rede, relógio, bateria, espaço de trabalho, área de trabalho, área de transferência e lixeira](docs/tiles.png)

Na aba **Widgets** você liga, desliga e põe em ordem cada bloco da barra. Um bloco desligado não é nem criado: não lê nada e não tem timer.

| Bloco | Padrão | O que faz |
| --- | --- | --- |
| **Grade de aplicativos do GNOME** | Ligado | Abre a [grade de aplicativos](#grade-de-aplicativos) do GNOME Shell. |
| **Pastas fixadas** | Ligado | Mostra as [pastas](#pastas-no-dock) que você fixar. Sem nenhuma, não ocupa espaço. |
| **Mídia**, **CPU e memória**, **Rede** | Ligados | Descritos acima. |
| **Relógio** | Desligado | Hora e data. Acompanha mudanças de hora e de fuso e a volta da suspensão. |
| **Bateria** | Desligado | Carga e estado, lidos uma vez por minuto. Fica oculto em computadores sem bateria. |
| **Volume e microfone** | Desligado | Ajusta [o som e o microfone](#volume-e-microfone). |
| **Brilho e Luz Noturna** | Desligado | Ajusta [o brilho e a Luz Noturna](#brilho-e-luz-noturna). |
| **Não Perturbe** | Desligado | Liga e desliga [os avisos na tela](#não-perturbe). |
| **Espaços de trabalho** | Desligado | Um número por espaço. Clique para ir até ele ou role para trocar. |
| **Mostrar a área de trabalho** | Desligado | Esconde as janelas e, no clique seguinte, traz todas de volta. |
| **Histórico da área de transferência** | Desligado | Guarda [os últimos textos copiados](#histórico-da-área-de-transferência). |
| **Lixeira** | Ligado | Mostra se há itens, e a dica diz quantos. |
| **Bloquear, suspender e desligar** | Desligado | Abre [as ações de sessão e energia](#bloquear-suspender-e-desligar). |

A grade, a área de trabalho, o histórico, a lixeira, o volume, o brilho, o Não Perturbe, a energia e as preferências têm ícones próprios, do tamanho dos aplicativos e com o mesmo zoom sob o ponteiro. A lixeira cheia mostra papéis.

Clique na **Lixeira** para abri-la, ou solte nela arquivos deste computador. No botão direito, **Esvaziar a lixeira…** sempre pede confirmação.

Se a tela for estreita demais para tudo, ou baixa demais com o dock na lateral, a lista de aplicativos encolhe primeiro e passa a rolar, sempre com espaço para três. Se ainda faltar lugar, os blocos também rolam. O botão de preferências continua sempre visível, assim como o da grade quando está no início da barra.

### Grade de aplicativos

O botão de nove quadrados coloridos, no início da barra, abre a grade de aplicativos do próprio GNOME, a mesma do atalho Super+A. Para mudá-lo de lugar, abra a aba **Widgets** e escolha **Entre os widgets** em **Grade: posição do botão**: ele passa a seguir a lista **Ordem na barra**, no fim da mesma página. Para removê-lo, desligue **Grade de aplicativos do GNOME**.

O caminho até a grade depende da versão do GNOME Shell:

| Sessão X11 | O que o clique faz |
| --- | --- |
| GNOME Shell 3.36 a 40 (Ubuntu 20.04) | Pede a grade diretamente ao GNOME Shell. |
| GNOME Shell 41 ou mais novo (Ubuntu 22.04 e 24.04) | O GNOME Shell recusa esse pedido a programas comuns. O dock então aciona o atalho que você tem para mostrar todos os aplicativos. |

O clique abre a visão geral, a um passo da grade, quando o atalho não pode ser enviado:

- o atalho está desativado;
- o atalho não tem Super, Ctrl nem Alt, e não é uma tecla de função ou de mídia;
- a tecla do atalho não existe no layout de teclado em uso (as letras de A a Z funcionam também em layouts como o grego e o russo);
- você está segurando Shift, Ctrl, Alt ou Super;
- falta a biblioteca libXtst, do pacote `libxtst6`, que o [`.deb`](#pacote-deb) recomenda.

Se nem a visão geral abrir, o dock mostra um aviso. Em outros ambientes, como KDE, XFCE e Budgie, o botão não aparece, e a opção fica desabilitada nas preferências.

O pedido ao GNOME Shell foi testado com um substituto dele, e o envio do atalho, com o gerenciador de janelas do GNOME em um servidor X aninhado. O botão ainda não foi testado em uma sessão real do GNOME Shell.

### Pastas no dock

<img src="docs/folder.png" align="right" width="250" alt="Painel da pasta usr: lista de subpastas, com o botão Abrir pasta embaixo">

Fixe até cinco pastas em **Fixar pasta…**, na aba **Aplicativos**, ou arrastando-as até o dock. O clique abre uma lista do conteúdo:

- **Pastas primeiro, depois arquivos**, sem os itens ocultos e com até 40 linhas.
- **Clique em uma subpasta** para entrar e no botão de voltar para sair.
- **Clique em um arquivo** para abri-lo com o aplicativo padrão.
- **Abrir pasta** mostra tudo no gerenciador de arquivos.

A pasta só é lida quando você a abre, e nada a acompanha depois disso. Se ela demorar a responder, como em uma rede fora do ar, o dock continua funcionando enquanto espera.

<br clear="both">

### Histórico da área de transferência

<img src="docs/clipboard.png" align="right" width="290" alt="Painel Área de transferência com três textos copiados, o aviso de que o histórico fica só na memória e o botão Limpar histórico">

Desligado por padrão. Quando ligado, guarda os 15 textos copiados mais recentes. Clique em um para copiá-lo de novo, ou em **Limpar histórico** para esvaziar a lista.

O histórico fica só na memória: some ao desligar o bloco ou encerrar o dock. Imagens, arquivos e textos acima de 64 KiB são ignorados. **Senhas só ficam de fora se o gerenciador de senhas as marcar como tal**; leia em [Privacidade](#privacidade) o que isso significa antes de ligar.

<br clear="both">

### Blocos do sistema

![A barra com os blocos de volume, brilho, Não Perturbe e energia, e os painéis deles](docs/system.png)

Os quatro vêm desligados. Ligue-os na aba **Widgets**. Eles não consultam nada de tempos em tempos: esperam por sinais ou pelo seu clique.

#### Volume e microfone

O ícone mostra o nível do som, se ele está mudo e se o microfone está sem som. **Role** sobre ele para mudar 5 pontos, ou use o **clique do meio** para silenciar. O clique abre um painel com volume e microfone, a escolha do dispositivo quando há mais de um e um atalho para as configurações de som. Um volume acima de 100%, ajustado em outro lugar, só diminui por aqui.

Precisa do PulseAudio, ou do PipeWire pelo lado compatível com PulseAudio, e das bibliotecas `libpulse.so.0` e `libpulse-mainloop-glib.so.0`. Sem elas, o bloco não aparece. Não há volume por aplicativo. Testado apenas com um servidor PulseAudio privado e dispositivos inventados, não com o PipeWire.

#### Brilho e Luz Noturna

O ícone indica quando a Luz Noturna está em uso, e a dica mostra o brilho. **Role** sobre ele para mudar o brilho em passos de 5 pontos, sem descer de 5%. O clique abre o brilho, a chave da **Luz Noturna** com o horário, **Desligar até amanhã** e um atalho para as configurações de tela. O clique do meio não faz nada.

Usa os serviços de configuração do GNOME. Só ajusta a tela que o próprio GNOME consegue ajustar, como a de um notebook, não monitores externos. Sem uma tela assim, o bloco cuida só da Luz Noturna, e a rolagem não muda o brilho. Testado apenas com serviços simulados.

#### Não Perturbe

O clique liga ou desliga os avisos do GNOME que aparecem na tela. É a mesma chave do **Não Perturbe** do sistema, e o ícone acompanha a mudança feita em outro lugar. A rolagem e o clique do meio não fazem nada.

Precisa do esquema de notificações do GNOME; sem ele, o bloco não aparece. Se um administrador travar a opção, o botão fica desabilitado.

#### Bloquear, suspender e desligar

O clique abre um painel com **Bloquear a tela**, **Suspender**, **Encerrar a sessão**, **Reiniciar** e **Desligar**. O foco começa em uma das duas primeiras, que agem na hora. Nas outras três, o GNOME pede confirmação, e o dock não pergunta de novo. A rolagem e o clique do meio não fazem nada.

Usa o GNOME e o `logind`. Uma ação sem o serviço dela não aparece, e uma que o sistema não permite fica desabilitada. Suspender pode pedir a senha, conforme o sistema. Testado apenas com serviços simulados.

### Temas e vidro

<img src="docs/assets/themes.svg" alt="Amostras de cor dos dez temas: Noite, Oceano, Neve, Vidro, Ameixa, Mata, Brasa, Areia, Lavanda e Transparente. A do Transparente não tem barra: mostra ícones direto sobre um fundo metade claro, metade escuro, e o nome em uma placa escura" width="100%">

São dez temas: os escuros **Noite** (o padrão), **Oceano**, **Vidro**, **Ameixa**, **Mata**, **Brasa** e **Transparente**, e os claros **Neve**, **Areia** e **Lavanda**. Cada um combina com quatro níveis de opacidade, quatro raios de canto, três tamanhos de ícone e ampliação de até 150%. Os ícones ocupam espaços fixos, então o zoom não empurra a barra.

Os painéis (desempenho, rede, música, janelas, pastas, lixeira, área de transferência, som, tela e energia) seguem o tema escolhido: claros nos temas claros, escuros nos escuros. Eles são sempre opacos, em qualquer tema e com qualquer opacidade, para o texto não se misturar com o que está atrás.

![Arara Dock no tema Vidro sobre uma paisagem ilustrada, com o botão da grade de aplicativos no início da barra](docs/vidro.png)

**Transparente** tira o corpo, a borda e a sombra da barra: os ícones ficam direto sobre a área de trabalho, só com a sombra suave deles. Cada bloco, como a música, a rede ou o relógio, tem a própria placa escura, para o texto continuar legível sobre fundos claros e escuros. As pastas fixadas e os botões do próprio dock (grade, volume, brilho, Não Perturbe, área de trabalho, histórico, lixeira, energia e preferências) ficam sem placa, como os aplicativos.

![A barra no tema Transparente sobre a mesma paisagem: a grade de aplicativos e cinco aplicativos flutuam sem fundo, um deles com contador e barra de progresso; o player, CPU e RAM, rede e relógio têm cada um a sua placa escura; a lixeira e o botão de preferências, à direita, também ficam sem placa](docs/transparente.png)

- **As marcas ganham uma linha escura em volta:** assim, o ponto do aplicativo aberto, o traço do ativo e o contorno âmbar de atenção aparecem sobre fundos claros e escuros.
- **Opacidade do fundo** e **Cantos da barra** valem para as placas. Com a opacidade em 65%, elas ficam com 70% de opacidade real; em 98%, com cerca de 90%. Com o dock na lateral, os cantos da placa do player não mudam.
- **Os painéis** são opacos, no mesmo tom quase preto das placas.
- **O espaço reservado na tela** é o mesmo dos outros temas.
- **Sem um compositor**, a barra aparece com um fundo comum.

Outras opções valem para todos os temas:

- **Claro ou escuro conforme o sistema.** Com **Seguir claro ou escuro do sistema**, você escolhe um tema para cada modo, e o dock troca junto com o sistema. Nesse modo, os dois temas valem para todos os monitores. O Transparente serve para os dois modos, porque não depende do que está atrás.
- **Cor de destaque.** Use a do tema ou escolha azul, turquesa, verde, laranja, rosa ou roxo. O dock clareia ou escurece a cor só o necessário para que ela apareça sobre o tema.

![A barra no tema claro Lavanda, com quase todos os blocos ligados, a começar pela grade de aplicativos](docs/theme-light.png)

O sistema informa o modo pela chave `color-scheme` do GNOME. Versões antigas, como a 3.36, não têm essa chave; nelas, o dock se guia pelo nome do tema GTK, como `Yaru-dark`.

<details>
<summary><b>Criar o seu tema</b></summary>

Um tema é um arquivo `.json` em `~/.config/arara-dock/themes/`. Ele aparece na lista de temas das preferências, e o dock o relê sempre que você salva. Exemplo:

```json
{
  "version": 1,
  "name": "Meu tema",
  "mode": "dark",
  "body": "#252f44",
  "rim": "#111728",
  "reflection": "#a9d3ff",
  "accent": "#ffb168"
}
```

| Chave | Valores | Se faltar |
| --- | --- | --- |
| `body`, `rim`, `reflection` | `#rrggbb`: as três cores do vidro (corpo, borda e reflexo) | As do Noite ou do Neve, com um aviso |
| `name` | Nome nas preferências, com até 32 caracteres | Nome do arquivo |
| `mode` | `dark` ou `light` | `dark` |
| `text` | `#rrggbb`: cor do texto da barra e dos painéis | Claro ou escuro, conforme `mode` |
| `accent` | `#rrggbb`: cor de destaque | As cores padrão do dock |
| `panel` | ID de outro tema do mesmo modo, claro ou escuro, para os painéis usarem as cores dele | O próprio tema |
| `transparency` | 0 a 0,35: parte da opacidade escolhida que o tema retira; com `floating`, reduz a opacidade máxima das placas | 0 |
| `shine` | 0 a 0,4: força do brilho | 0,12 |
| `floating` | `true` ou `false`: sem barra, com uma placa na cor de `body` atrás de cada bloco, menos as pastas fixadas e os botões do próprio dock | `false` |

Um valor inválido volta ao padrão e não impede o dock de abrir. Os problemas são escritos só no terminal, então rode `./arara-dock` por lá enquanto edita.

Um `panel` desconhecido ou de outro modo é ignorado sem aviso, e os painéis usam as cores do próprio tema. Assim, arquivos antigos de temas claros que indicavam um tema escuro continuam funcionando, agora com painéis claros.

Os painéis mostram `body` e `rim` por inteiro, mesmo em um tema com `floating`. Se o texto não tiver contraste de 4,5:1 com os dois, o terminal avisa e o dock ajusta só os painéis: troca a cor do texto ou usa uma única cor de fundo. A barra continua como está no arquivo. Para decidir se um painel é claro ou escuro, valem as cores do tema, mesmo que `mode` diga outra coisa.

</details>

O vidro é transparência real desenhada com Cairo. Ele não desfoca o que está atrás, porque isso exigiria capturar a tela o tempo todo. Para uso diário sobre janelas claras, prefira 90% de opacidade: abaixo disso, o texto pequeno da barra no Vidro pode perder contraste. Os painéis não mudam com essa opção.

### Em qualquer borda da tela

<img src="docs/side.png" alt="O dock em coluna na borda esquerda, com a grade de aplicativos no alto, aplicativos, CPU e RAM, rede, lixeira e preferências, e o painel de três janelas aberto ao lado dele" width="100%">

O dock fica em cima, embaixo, à esquerda ou à direita. Escolha em **Posição**, na aba **Aparência**. Nas laterais, ele vira uma coluna da largura de um ícone, e os painéis, os menus e as dicas abrem ao lado dela.

Para caber na coluna, alguns blocos mostram menos:

| Bloco | Na lateral |
| --- | --- |
| **Mídia** | Só a capa. A faixa aparece na dica, e os controles, no painel. |
| **CPU e memória** | Os números ficam abaixo dos anéis, nas cores deles: CPU em cima, RAM embaixo. |
| **Rede** | Só as velocidades. Os totais ficam no painel. |
| **Relógio** | A hora, o dia da semana e o dia do mês. |
| **Bateria** | A carga fica abaixo do ícone. |

O que não couber na altura da tela rola. A roda do mouse rola a coluna quando o ponteiro está entre os ícones ou sobre os outros blocos, porque sobre um ícone ela troca de janela. Em uma borda que dois monitores dividem, o dock não reserva espaço.

### Um perfil por monitor

Tema, opacidade, cantos, posição, tamanho, zoom e ocultação são lembrados para cada monitor físico, mesmo que ele mude de posição na lista ou vire o principal. Há um dock por vez, e você escolhe em qual monitor ele fica.

Com **Só janelas deste monitor**, na aba **Interação**, os indicadores, as listas e as prévias consideram só o monitor do dock. Uma janela que ocupa dois monitores conta naquele que mostra a maior parte dela.

### Não atrapalha

| Modo de ocultação | O que acontece |
| --- | --- |
| **Nunca** | O dock reserva o próprio espaço, e janelas maximizadas não passam por baixo dele: param a 6 px da barra. A exceção é quando há outro monitor entre o dock e a borda da tela inteira. |
| **Quando sobreposto** | Ele se esconde quando qualquer janela visível do espaço atual o cobre. |
| **Com janela maximizada** | Ele se esconde só enquanto uma janela maximizada ou em tela cheia o cobriria no monitor dele. Janelas que ocupam metade da tela não contam. Ele volta quando a janela sai do caminho ou quando você leva o ponteiro à borda. |
| **Automaticamente** | Ele fica escondido até você levar o ponteiro ao meio da borda escolhida. |

Só o modo **Nunca** reserva espaço. Uma opção separada esconde o dock em tela cheia. Os painéis abrem a 10 px da barra, em qualquer borda.

### Movimento

O que muda no dock vai até o lugar novo, em vez de saltar para ele:

- **Ícones e blocos** deslizam quando um aplicativo abre ou fecha, quando você reordena os fixados ou quando o bloco do player muda de tamanho, e a barra cresce ou encolhe junto.
- **Painéis** surgem do lado da barra, ou de onde estava o que acabou de fechar, e somem aos poucos.
- **A barra** desliza para a borda ao se esconder. Ao trocar de tema, a antiga some sobre a nova.
- **Capa e letra** acompanham a música do mesmo jeito.

São movimentos curtos, de um a dois décimos de segundo, e nada disso roda com o dock parado. Para desligar tudo, use **Animações e ampliação**, na aba **Aparência**. O dock também não se move quando as animações do próprio GNOME estão desligadas.

### Idioma

![A barra em inglês, com todos os blocos ligados, a começar pela grade de aplicativos: as letras dos totais de rede são T, W e M, e a data é Sat 26 Dec](docs/bar-en.png)

A interface está em português do Brasil e em inglês. Ela segue o idioma da sessão; uma sessão em qualquer outro idioma fica em inglês. Para escolher, use **Idioma**, na aba **Interação**. A troca vale assim que você clica em **Aplicar**, sem reiniciar.

Datas, números e as letras do bloco de rede acompanham o idioma. Os nomes dos aplicativos e as partes que são do GTK, como o seletor de pastas, continuam no idioma da sessão.

Quer ajudar com outro idioma? Veja [como traduzir](CONTRIBUTING.md#translations).

## Privacidade

- **Sem telemetria** e sem captura da tela para o efeito de vidro.
- **As prévias leem o conteúdo de outras janelas.** Para desenhar as miniaturas, o dock lê as janelas do aplicativo cujo painel está aberto. Isso acontece no seu computador e só enquanto esse painel está aberto: uma vez ao abrir, depois uma vez por segundo, e de novo se a lista de janelas mudar. Cada leitura é reduzida na hora. Só a cópia pequena fica guardada, em memória, e é descartada quando o painel fecha. Nada é gravado em disco nem enviado a lugar nenhum.
- **O destaque lê a janela em tamanho real.** Enquanto uma janela está em destaque na tela, uma imagem inteira dela, e só dela, fica na memória do servidor X. A janela é lida quando o destaque começa, uma vez por segundo enquanto ele dura e de novo logo depois que ela se move ou muda de tamanho. A imagem é descartada assim que o destaque termina. Nada é gravado em disco nem enviado. O destaque vem ligado e tem a própria opção; sem as prévias, ele também não funciona.
- **Janelas privadas do navegador aparecem nas miniaturas como qualquer outra.** O X11 não informa ao dock quais são privadas. As prévias vêm ligadas; para não usá-las, desligue **Prévia das janelas no painel** na aba **Interação**.
- **Só o nome dos processos.** Com o painel de desempenho aberto, o dock lê o nome e os contadores de CPU e memória de cada processo, nunca a linha de comando.
- **Os arquivos recentes são lidos só para o menu.** O dock lê a lista do GTK quando o menu de um ícone abre e não guarda nada dela.
- **O bloco de volume não capta áudio.** Ele lê os dispositivos, os níveis e o que está mudo.
- **Os totais de rede ficam neste computador.** O widget de rede grava os bytes recebidos e enviados por dia em `~/.local/share/arara-dock/traffic.json`, um arquivo que só o seu usuário pode ler, por cerca de 400 dias. Ele registra quantidades, nunca sites nem programas, e não é enviado a lugar nenhum.
- **O histórico da área de transferência vem desligado.** Quando ligado, ele guarda até 15 textos, só em memória. O que um gerenciador de senhas marca com `x-kde-passwordManagerHint` é descartado, mas **um programa que não usa essa marca tem a senha guardada como qualquer texto**, até você limpar o histórico, desligá-lo ou encerrar o dock.
- **O que você solta no dock não é confiado.** Só um aplicativo já instalado pode ser fixado, e o conteúdo do atalho solto não é lido. Um arquivo solto nunca é executado, e só arquivos locais e endereços remotos comuns, como `https` e `smb`, são entregues a um aplicativo.
- **A lixeira só mexe no que você pede.** Ela move para a lixeira o que você solta nela, recusa a sua pasta pessoal e só apaga de vez depois da sua confirmação.
- **O botão da grade só age no clique.** Ele fala apenas com o GNOME Shell da sua sessão. Quando o GNOME Shell recusa o pedido, o dock aciona uma única combinação de teclas, a que você configurou para mostrar os aplicativos.
- **Contadores são dados de outros programas.** Qualquer programa da sua sessão pode publicá-los. O dock valida e limita o que recebe, guarda só em memória e nunca executa nada.
- **Temas são só cores, números e opções.** Um arquivo de tema não contém código.
- **Duas conexões externas possíveis, ambas desligadas por padrão.** Nenhuma segue redirecionamentos, e o que elas trazem fica só em memória. Cada servidor também recebe seu IP.
  - **Capas do Spotify:** o dock busca imagens só em `i.scdn.co` e `i.spotifycdn.com`, que recebem o identificador da imagem.
  - **Letra:** com o painel do player aberto, o dock envia título, artista, álbum e duração da faixa atual para `lrclib.net`, uma vez por faixa. Isso vale para qualquer player selecionado, não só o Spotify. Com o painel fechado, nada é enviado.
- **Guias só com autorização.** A extensão envia títulos, IDs de guia e janela e indicadores de atividade e áudio, nunca o campo de endereço. Guias privadas ficam de fora, e o Arara Dock não armazena nada disso.
- **Preferências locais.** Elas ficam em um arquivo que só o seu usuário pode ler. O caminho das pastas fixadas também fica nele.

O título de uma janela ou guia pode ser pessoal. Desligue **Exibir títulos de janelas e guias** para escondê-los. Isso não esconde as miniaturas nem o destaque, que têm as próprias opções.

## Instalar

**Requisitos:** sessão X11 com D-Bus, Python 3.8 ou mais recente, PyGObject, Cairo, GTK 3, GdkPixbuf, Wnck 3 e librsvg, para os ícones de aplicativos em SVG. Nenhum pacote do pip. A libXtst é opcional: sem ela, no GNOME Shell 41 ou mais novo, o [botão da grade](#grade-de-aplicativos) abre só a visão geral. O [pacote `.deb`](#pacote-deb) recomenda a `libxtst6`, que o `apt` instala junto na configuração padrão; para rodar a partir da pasta, instale-a à parte se faltar. A `libpulse-mainloop-glib0` também é opcional e recomendada pelo `.deb`: sem ela, o bloco de [volume](#volume-e-microfone) não é oferecido. No Ubuntu 20.04:

```sh
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 gir1.2-wnck-3.0 librsvg2-common
```

**Execute** a partir da pasta do projeto, sem sudo:

```sh
git clone https://github.com/thierryrene/arara-dock.git
cd arara-dock
./arara-dock
```

O comando é `arara-dock`, nunca só `arara`: esse nome já é de uma ferramenta de automação para TeX, sem relação com este projeto.

Antes, encerre um Plank que esteja na mesma borda. Abrir o Arara Dock com ele já em execução mostra as preferências. `./arara-dock --version` mostra o número da versão.

### Pacote `.deb`

Baixe o `.deb` da [página de releases](https://github.com/thierryrene/arara-dock/releases) e, se quiser conferir o arquivo, também o `SHA256SUMS`. Na pasta dos downloads:

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./arara-dock_0.3.0_all.deb
```

Se preferir gerar o pacote, rode `tools/build-deb.sh` na pasta do projeto. O comando precisa só do `dpkg-deb`, não pede sudo e deixa o arquivo em `dist/`.

O pacote instala o comando `arara-dock` e a entrada no menu de aplicativos. Na instalação, os módulos são compilados para bytecode pelo Python da sua máquina, o que poupou cerca de 45 ms por abertura na máquina de desenvolvimento. Eles são compilados de novo quando uma atualização do Ubuntu troca a versão do Python. Remover o pacote apaga também esses arquivos.

**O que foi testado:** antes de cada publicação, a integração contínua instala o pacote com o `apt`, sem os pacotes recomendados, em contêineres limpos do Ubuntu 20.04, 22.04 e 24.04, abre o dock por dez segundos em um servidor X virtual, atualiza, remove e confere que não sobrou nada. **O que não foi:** instalar em um computador com uma sessão GNOME em uso, atualizar a versão do Ubuntu com o pacote instalado e outras distribuições, inclusive o Debian.

O zip da mesma página é a pasta do projeto, para rodar sem instalar. Ele não instala os requisitos acima, nem a `libxtst6` ou a `libpulse-mainloop-glib0`. A integração contínua o monta duas vezes, confere que as cópias são idênticas e calcula a soma SHA-256, mas não o extrai nem o executa.

- **Se você já usava o dock a partir da pasta**, rode antes `./integrar uninstall` nela. Os atalhos antigos têm prioridade sobre os do pacote e continuariam abrindo o dock a partir da pasta.
- **Depois de atualizar o pacote**, encerre o dock e abra-o de novo: o que está aberto continua na versão anterior. Se usa a extensão do navegador, registre o navegador de novo para renovar a cópia da ponte.
- **Antes de remover o pacote**, encerre o dock e rode `/usr/lib/arara-dock/integrar uninstall`. O `apt` não apaga o que foi criado na sua conta. O comando remove o atalho do menu, a inicialização automática e os hosts do navegador, mas [mantém](#integração-com-a-sua-conta) as preferências, os seus temas e o histórico de rede.

### Integração com a sua conta

Se gostar do dock, integre-o à sua conta. Os comandos valem na pasta do projeto; com o pacote, use `/usr/lib/arara-dock/integrar` no lugar de `./integrar`:

| Comando | Efeito |
| --- | --- |
| `./integrar menu` | Adiciona o Arara Dock ao menu de aplicativos |
| `./integrar login` | Inicia o dock ao entrar no sistema |
| `./integrar no-login` | Deixa de iniciar ao entrar |
| `./integrar uninstall` | Remove o atalho do menu, a inicialização automática e os hosts do navegador |

A partir da pasta do projeto, os atalhos apontam para ela; se movê-la, rode o comando de novo. Com o pacote, eles apontam para o comando instalado. Antes de desinstalar, remova a extensão do navegador e use **Encerrar Arara Dock** nas preferências. A desinstalação mantém a pasta do projeto, as suas preferências e os seus temas em `~/.config/arara-dock` e o histórico de rede em `~/.local/share/arara-dock`; apague-os à mão se não quiser guardá-los.

## Configurar

Clique no botão com dois controles na ponta do dock. Nada é salvo até você clicar em **Aplicar**, e **Desfazer alterações** descarta as edições pendentes. A exceção é o que você muda no próprio dock, como arrastar, fixar ou desafixar: isso é salvo na hora e só funciona com as preferências fechadas.

<table>
<tr>
<td width="50%"><img src="docs/settings.png" alt="Aba Aparência com prévia e opções de monitor, tema, modo claro ou escuro, cor de destaque, posição, tamanho, cantos e opacidade; as demais aparecem ao rolar"></td>
<td width="50%"><img src="docs/behavior.png" alt="Aba Interação com as opções de tela cheia, filtros de janelas, contadores, trava de ícones, painel, prévias, destaque da janela, títulos, guias, idioma e início automático"></td>
</tr>
<tr>
<td align="center"><b>Aparência</b>, com prévia antes de aplicar</td>
<td align="center"><b>Interação</b>, para janelas, avisos e painel</td>
</tr>
<tr>
<td width="50%"><img src="docs/widgets.png" alt="Aba Widgets com a grade de aplicativos e a posição do botão no alto, um interruptor para cada bloco da barra e as opções de capas, letra, alertas e rede; as demais aparecem ao rolar"></td>
<td width="50%"><img src="docs/apps.png" alt="Aba Aplicativos com busca, lista de aplicativos fixados, botão Adicionar separador e botão Fixar pasta"></td>
</tr>
<tr>
<td align="center"><b>Widgets</b>, para ligar e ordenar os blocos</td>
<td align="center"><b>Aplicativos</b>, para fixar, separar e reordenar</td>
</tr>
</table>

<details>
<summary><b>Referência do arquivo de preferências</b></summary>

As preferências ficam em `~/.config/arara-dock/settings.json`, ou em `$XDG_CONFIG_HOME`, se definido. Encerre o dock antes de editar o arquivo à mão.

| Chave | Valores | Padrão |
| --- | --- | --- |
| `theme` | `noite`, `oceano`, `neve`, `vidro`, `ameixa`, `mata`, `brasa`, `areia`, `lavanda`, `transparente`, ou `user:` e o nome do seu arquivo de tema, sem `.json` | `noite` |
| `follow_system` | true, false (tema claro ou escuro conforme o sistema) | false |
| `theme_light`, `theme_dark` | os mesmos valores de `theme`, usados com `follow_system` | `neve`, `noite` |
| `accent` | `theme` (a do tema), `blue`, `teal`, `green`, `orange`, `pink`, `purple` | `theme` |
| `language` | `auto` (o da sessão), `pt_BR`, `en` | `auto` |
| `edge` | `top` (em cima), `bottom` (embaixo), `left` (esquerda), `right` (direita) | `top` |
| `size` | 32, 42, 52 | 42 |
| `zoom` | 100, 115, 130, 150 | 130 |
| `opacity` | 65, 80, 90, 98 | 90 |
| `corners` | 4, 12, 20, 28 | 12 |
| `hide` | `none` (nunca), `smart` (quando sobreposto), `dodge` (com janela maximizada), `auto` (automaticamente) | `none` |
| `delay` | 150, 350, 600, 1000 (ms até abrir o painel) | 350 |
| `monitor` | -1 para o monitor principal, ou o índice dele | -1 |
| `previews` | true, false (miniaturas das janelas no painel) | true |
| `highlight` | true, false (destaque na tela da janela do cartão; depende de `previews`) | true |
| `bounce` | true, false (ícones que saltam; depende de `animations`) | true |
| `network` | true, false (widget de rede e histórico de tráfego) | true |
| `netunit` | `bytes`, `bits` | `bytes` |
| `netscope` | `physical` (só interfaces físicas), `all` (todas, menos loopback) | `physical` |
| `lyrics` | true, false (letra de `lrclib.net` no painel do player) | false |
| `badges` | true, false (contadores e progresso nos ícones) | true |
| `recents` | true, false (arquivos recentes no menu do ícone) | true |
| `media_idle` | true, false (bloco de mídia sem nada tocando; depende de `media`) | true |
| `locked` | true, false (trava os ícones e as pastas) | false |
| `monitor_windows` | true, false (só janelas do monitor do dock) | false |
| `fullscreen`, `animations`, `hover`, `titles`, `media`, `metrics` | true, false | true |
| `workspace`, `tabs`, `alerts`, `remote` | true, false | false |
| `appgrid` | true, false (botão da grade de aplicativos do GNOME) | true |
| `appgrid_place` | `start` (início da barra), `order` (no lugar dado por `widget_order`) | `start` |
| `stacks`, `trash` | true, false (blocos de pastas e lixeira) | true |
| `clock`, `battery`, `workspaces`, `desktop`, `clipboard` | true, false (os outros blocos) | false |
| `volume`, `screen`, `quiet`, `power` | true, false (volume, brilho, Não Perturbe e energia) | false |
| `widget_order` | lista com a ordem dos blocos: `appgrid`, `stacks`, `media`, `metrics`, `network`, `clock`, `battery`, `volume`, `screen`, `quiet`, `workspaces`, `desktop`, `clipboard`, `trash`, `power` | essa ordem |
| `pins` | lista de IDs `.desktop` e separadores (`separator_1`, `separator_2`…); vazia, nenhum aplicativo fixado | até seis favoritos do GNOME |
| `folders` | lista de até cinco caminhos absolutos de pastas | vazia |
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
| Bordas da tela | Em cima, embaixo, esquerda, direita | Em cima, embaixo, esquerda, direita |
| Vários docks ao mesmo tempo | Não | Sim |
| Tamanho dos ícones | 32, 42 ou 52 px | 24 a 128 px |
| Ampliação | Até 150% | Até 200% |
| Modos de ocultação | 4, mais tela cheia | 6 |
| Ao passar o mouse | Painel com miniaturas, destaque da janela na tela e, opcionalmente, guias | Dica com o nome |
| Menu do botão direito com ações do aplicativo | Sim | Sim |
| Temas | 10 incluídos, temas próprios em JSON e troca entre claro e escuro com o sistema | 3 incluídos |
| Player de música no dock | Incluído (MPRIS), com letra opcional | Não está entre os docklets incluídos |
| CPU e RAM | Anéis, histórico, núcleos, swap, PSI, alertas e os cinco processos mais pesados | Docklet de monitor de CPU |
| Rede | Velocidade e consumo por dia, semana e mês no dock, com gráficos no painel | Não está entre os docklets incluídos |
| Lixeira, relógio, bateria, área de trabalho e histórico da área de transferência | Blocos incluídos | Docklets incluídos |
| Botão de aplicativos | Incluído; abre a grade de aplicativos do GNOME | Docklet incluído |
| Extensível com docklets | Não; os quinze blocos fazem parte do dock | Sim, sete incluídos |
| Ajustes por monitor | Sim, em um só dock | Por meio de docks separados |
| Idiomas da interface | Português do Brasil e inglês | Cerca de 60 traduções |
| Licença | MIT | GPL-3.0 |

Precisa de docklets de terceiros, de vários docks ao mesmo tempo ou de outros idiomas no X11? O [Plank Reloaded](https://github.com/zquestz/plank-reloaded) provavelmente é a melhor escolha.

## Desempenho

Medianas de três rodadas de 20 segundos em 28 de dezembro de 2026, com o código anterior à 0.2.0, em um servidor X aninhado, com os painéis fechados e sem interação:

| Configuração | CPU (um núcleo) | Trocas de contexto por segundo | RSS | PSS |
| --- | ---: | ---: | ---: | ---: |
| Padrão, antes dos recursos mais novos | 0,2% | 6 | 53,4 MiB | 24,6 MiB |
| Padrão | 0,3% | 6 | 53,6 MiB | 24,7 MiB |
| Padrão, com um player informando uma faixa | 0,25% | 6 | 62,2 MiB | 27,3 MiB |
| Dock na borda esquerda | 0,2% | 6 | 53,0 MiB | 24,4 MiB |
| Todos os blocos ligados | 0,3% | 6 | 62,3 MiB | 27,5 MiB |

"Recursos mais novos" são, nesta tabela, os ícones que saltam, o destaque da janela, as bordas laterais e o idioma. O botão da grade, as mudanças de memória da 0.2.0, os blocos do sistema e o menu do ícone não entraram nela. Em repouso, os recursos mais novos da tabela não custaram nada que dê para distinguir da variação entre rodadas. A leva anterior, com o menu, os contadores, a lixeira, as pastas e os temas em arquivo, tinha custado cerca de 1,5 MiB de PSS.

**O que trabalha o tempo todo, na configuração padrão,** são o bloco de CPU e memória, o de rede e a verificação de tela cheia, uma vez por segundo cada. Os totais de rede vêm da memória, e o histórico é gravado no máximo uma vez por minuto.

**Um salto ou um destaque só custa enquanto dura.** Com um ícone saltando, o dock usou cerca de 5% de um núcleo; em repouso, 0,3%. Com o painel de três prévias aberto, foram 0,8%, e 1,7% com uma janela em destaque. Esses valores são de antes da 0.2.0, quando a imagem do destaque ainda era lida para dentro do dock.

**Os outros movimentos também.** Um aplicativo que entra ou sai da barra, com o player à vista, faz tudo deslizar por 0,2 segundo, o que gasta de 60 a 70 ms de CPU; com as animações desligadas, de 5 a 8 ms. Abrir e fechar um painel gasta perto de 20 ms, contra 10 a 12. São médias de 12 repetições no servidor aninhado, em 30 de dezembro de 2026. Em repouso, não apareceu diferença para a 0.3.0.

**O resto espera por sinais.** Contadores, lixeira, temas, janelas, volume, brilho e Não Perturbe só fazem o dock trabalhar quando algo muda. Entre os opcionais, o relógio e a bateria acordam uma vez por minuto, e o histórico da área de transferência, só quando algo é copiado. Com a ocultação **Com janela maximizada**, o dock acompanha o ponteiro cerca de cinco vezes por segundo, mas só enquanto uma janela o cobre.

**Prévias, lista de processos, letra e pastas não trabalham com o painel fechado.** Com os painéis abertos, no servidor aninhado, em uma medição de antes da 0.2.0, ler e reduzir uma janela de 1366x740 levou cerca de 5 a 9 ms (mediana), e uma varredura de cerca de 490 processos, 9 a 10 ms. Cada janela é lida uma vez por segundo, e os processos também. Nenhum desses custos foi medido em uma sessão real com janelas grandes em alta resolução.

**Ao fechar um painel, a memória livre volta para o sistema.** Para desenhar as prévias, o dock lê cada janela em tamanho real, cerca de 8 MiB em uma de 1920x1080. Essas imagens são descartadas, mas a biblioteca C guardava o espaço livre. Agora o dock o devolve uma vez quando o último painel fecha, e uma vez depois de aparecer na tela; nada disso roda em repouso. Em um servidor X aninhado, em 29 de dezembro de 2026, com três janelas de teste de 1920x1080 e dez usos seguidos do painel com destaque, a memória ao final caiu de cerca de 53 para 35 MiB (PSS, mediana de três rodadas sem e três com essa mudança). Ler uma janela continuou levando de 4 a 5 ms, e não apareceu custo a mais de CPU: cada uso do painel gastou de 186 a 214 ms com a mudança e de 185 a 223 ms sem ela (medianas de cada rodada). O pico com o painel aberto continua o mesmo, e em sistemas sem essa função na biblioteca C, como os que usam musl, a devolução não acontece.

**O player guarda menos memória depois das capas e da letra.** As respostas da rede são lidas em partes de 64 KiB. Antes, no Python 3.8, cada leitura reservava de uma vez o maior tamanho aceito: 8 MiB para uma capa e 1 MiB para uma letra. Uma capa com mais de 1024x1024 pixels no total, ou em formato que não seja PNG nem JPEG, é decodificada em um processo separado, que devolve a memória ao terminar e tem no máximo 10 segundos para isso. No servidor aninhado, com players simulados, um substituto local no lugar da rede e uma rodada de cada versão, a memória anônima do dock ao final caiu de cerca de 46 para 39 MiB depois de 30 faixas com capas remotas, e de 65 para 40 MiB quando uma em cada cinco capas era um PNG local de 3000x3000. Com capas locais pequenas, ficou praticamente igual.

**Os símbolos da interface não carregam mais uma biblioteca de SVG.** Os do player, dos painéis e das preferências vinham do tema de ícones, e o GTK carregava a librsvg para mostrá-los. Agora o próprio dock os desenha. No servidor aninhado, com um player informando uma faixa, a memória caiu de 62 para 54 MiB (RSS), ou de 27,9 para 25,7 MiB (PSS), em duas rodadas de cada versão. Um aplicativo cujo ícone só existe em SVG ainda carrega a biblioteca.

**A imagem da janela em destaque fica no servidor X.** Antes, ela era lida para dentro do dock, e pintá-la fazia a biblioteca Cairo reservar 64 MiB de endereços de memória compartilhada; parte deles seguia ocupada até o dock encerrar. Agora a cópia é feita no próprio servidor X e liberada quando o destaque termina. Ela é refeita uma vez por segundo: no servidor aninhado, copiar uma janela de 900x600 levou cerca de 0,5 ms (mediana), e a imagem de uma de 1400x777 ocupa 4,1 MiB no servidor X enquanto o destaque dura. Depois de cinco destaques seguidos dessa janela maior, o dock ficou com cerca de 36 MiB, contra 50 a 54 na 0.1.0 (PSS, duas rodadas de cada versão). Parte do ganho vem da devolução da memória ao fechar o painel: só com ela, foram 41 MiB.

Nenhuma dessas quatro mudanças foi medida em uma área de trabalho real.

**Isolado, o Plank é mais leve.** Em uma rodada antiga e única, de 5 segundos, o Plank em repouso usou 17,2 MiB de PSS e o Arara Dock, 28,8 MiB. Em uma leitura de 20 segundos na sessão real, com os dois abertos, ficaram na mesma faixa: 21,9 e 22,0 MiB. É uma amostra pequena demais para apontar um vencedor.

**Na área de trabalho do dono**, com os widgets que existiam até então ligados e todos os painéis fechados, a última leitura, de 30 segundos em 28 de dezembro de 2026, deu 0,33% de um núcleo de CPU e 42 MiB de memória (PSS). É uma única amostra curta, de antes dos recursos mais novos.

Os números cobrem só o processo do dock, não o compositor, a GPU ou a bateria. Valores de CPU tão baixos estão no limite da resolução do contador. O uso por horas ainda não foi medido. O [estudo técnico](docs/ESTUDO.md) traz o método, todas as tabelas e um vazamento de memória encontrado e corrigido no caminho.

## Arquitetura

Python e GTK, sem WebView e sem servidor. O núcleo e os módulos de regras não dependem do GTK, então a maior parte das regras é testada sem tela.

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
    BUS["Contadores (LauncherEntry)"] --> entries --> apps
    DROP["Itens soltos"] --> pins --> apps
    FILES["Lixeira, pastas e área de transferência"] --> tiles["trashtile, stacks, clipboard"]
    PULSE["Servidor de som (libpulse)"] --> sound --> soundtile --> registry
    BRIGHT["GNOME (D-Bus)"] --> brightness --> screentile --> registry
    SERVICES["GNOME e logind (D-Bus)"] --> session --> powertile --> registry
    RECENT["Arquivos recentes (GTK)"] --> recents --> apps
    widgets --> registry
    tiles --> registry
    registry --> bar --> dock
    THEMES["Temas em JSON e modo do sistema"] --> appearance --> dock
    apps --> bouncer --> dock
    overview --> peek --> VEIL["Destaque na tela"]
    edges --> dock
    PO["Catálogos de idioma"] --> i18n --> dock
    settings --> dock
    glass --> dock
    dock --> xstrut --> WM["Espaço reservado na tela"]
```

| Módulo | Responsabilidade |
| --- | --- |
| [`core.py`](araradock/core.py) | Associação de janelas, métricas, lista de processos, histórico de rede, preferências e geometria, sem GTK |
| [`dock.py`](araradock/dock.py) | Janela principal, posição, ocultação e ciclo de vida do aplicativo |
| [`apps.py`](araradock/apps.py) | Lançadores, acompanhamento de janelas, menu, zoom e arraste |
| [`launcher.py`](araradock/launcher.py) | Decisões da rolagem, do menu e dos pedidos de atenção, sem GTK |
| [`entries.py`](araradock/entries.py) | Contadores e progresso publicados pelos aplicativos, validados e limitados |
| [`pins.py`](araradock/pins.py) | O que pode ser solto no dock, separadores e ordem dos fixados, sem GTK |
| [`placement.py`](araradock/placement.py) | Monitor de cada janela e quando uma janela maximizada afasta o dock |
| [`overview.py`](araradock/overview.py) | Painel com um cartão por janela, ou a lista de texto com guias |
| [`preview.py`](araradock/preview.py) | Leitura das janelas pela libX11: miniaturas reduzidas na hora e a janela em destaque em tamanho real, nunca gravadas |
| [`peek.py`](araradock/peek.py), [`veil.py`](araradock/veil.py) | Destaque na tela da janela escolhida no painel, e a geometria dele, sem GTK |
| [`memory.py`](araradock/memory.py) | Devolução ao sistema da memória que as imagens grandes deixam livre, uma vez ao fechar os painéis e uma vez ao abrir o dock |
| [`bounce.py`](araradock/bounce.py), [`bouncer.py`](araradock/bouncer.py) | Regras do salto dos ícones, sem GTK, e a animação, que só existe enquanto há um ícone no ar |
| [`edges.py`](araradock/edges.py), [`tips.py`](araradock/tips.py) | Geometria das quatro bordas, sem GTK, e dicas que abrem fora da barra em todas elas |
| [`i18n.py`](araradock/i18n.py), [`locale/`](araradock/locale) | Idioma da interface e catálogos de tradução |
| [`registry.py`](araradock/registry.py), [`bar.py`](araradock/bar.py), [`orderlist.py`](araradock/orderlist.py) | Registro dos blocos, montagem na barra e ordem nas preferências |
| [`widgets.py`](araradock/widgets.py) | Widgets de música, desempenho e rede e seus painéis |
| [`appgrid.py`](araradock/appgrid.py), [`gridtile.py`](araradock/gridtile.py), [`xkeys.py`](araradock/xkeys.py) | Formas de abrir a grade de aplicativos do GNOME, o botão dela e o envio do atalho pela libXtst, carregada só no clique que precisa dela |
| [`trashbin.py`](araradock/trashbin.py), [`trashtile.py`](araradock/trashtile.py) | Contagem, envio e esvaziamento da lixeira, e o bloco dela |
| [`folders.py`](araradock/folders.py), [`stacks.py`](araradock/stacks.py), [`background.py`](araradock/background.py) | Leitura de pastas, blocos e painel delas, e trabalho de disco fora da interface |
| [`history.py`](araradock/history.py), [`clipboard.py`](araradock/clipboard.py) | Histórico da área de transferência em memória, e o bloco dele |
| [`sound.py`](araradock/sound.py), [`soundtile.py`](araradock/soundtile.py) | Dispositivos, volume e microfone pela libpulse, sem GTK, e o bloco deles |
| [`brightness.py`](araradock/brightness.py), [`screentile.py`](araradock/screentile.py) | Brilho e Luz Noturna pelos serviços do GNOME, sem GTK, e o bloco deles |
| [`quiettile.py`](araradock/quiettile.py), [`session.py`](araradock/session.py), [`powertile.py`](araradock/powertile.py) | Bloco Não Perturbe; pedidos de sessão e energia, sem GTK, e o bloco deles |
| [`slider.py`](araradock/slider.py), [`gsettings.py`](araradock/gsettings.py) | Controle deslizante dos painéis de som e tela, e leitura de opções do sistema que podem não existir |
| [`recents.py`](araradock/recents.py) | Arquivos recentes de um aplicativo para o menu do ícone |
| [`clocktile.py`](araradock/clocktile.py), [`clockface.py`](araradock/clockface.py), [`wallclock.py`](araradock/wallclock.py), [`batterytile.py`](araradock/batterytile.py), [`workspaces.py`](araradock/workspaces.py), [`showdesktop.py`](araradock/showdesktop.py) | Relógio, bateria, espaços de trabalho e área de trabalho |
| [`media.py`](araradock/media.py), [`covers.py`](araradock/covers.py) | Players MPRIS e capas opcionais dos servidores conhecidos |
| [`artwork.py`](araradock/artwork.py), [`bounded.py`](araradock/bounded.py) | Decodificação das capas no tamanho exibido, em processo separado para as grandes ou de formato incomum, e leitura limitada das respostas da rede |
| [`lyrics.py`](araradock/lyrics.py) | Letra opcional de `lrclib.net`, mantida só em memória |
| [`tabs.py`](araradock/tabs.py), [`browser/`](browser) | Consulta de guias por D-Bus, ponte nativa e extensões |
| [`themes.py`](araradock/themes.py), [`palettes/`](araradock/palettes), [`appearance.py`](araradock/appearance.py) | Leitura e validação dos temas, os dez incluídos, recarga e modo claro ou escuro do sistema |
| [`glass.py`](araradock/glass.py), [`theme.css`](araradock/theme.css) | Materiais, sombras e indicadores em Cairo, e estilos GTK |
| [`motion.py`](araradock/motion.py), [`shelf.py`](araradock/shelf.py), [`afterimage.py`](araradock/afterimage.py) | Ritmo dos movimentos, sem GTK; a barra, que leva o que está nela até o lugar novo; e a última imagem de uma janela, que some aos poucos depois que ela fecha |
| [`icons.py`](araradock/icons.py), [`lens.py`](araradock/lens.py) | Ícones do próprio dock, desenhados em Cairo, e o botão que os mostra; tamanhos e ritmo do zoom, sem GTK |
| [`symbols.py`](araradock/symbols.py) | Símbolos do player, dos painéis e das preferências, desenhados em Cairo |
| [`settings.py`](araradock/settings.py) | Janela de preferências e perfis por monitor |
| [`xstrut.py`](araradock/xstrut.py) | Reserva de espaço na tela pela libX11 |
| [`integrate.py`](araradock/integrate.py) | Menu, inicialização, registro do navegador e remoção |

## Testes

| Suíte | Comando | Precisa de |
| --- | --- | --- |
| Unidade, 377 testes | `/usr/bin/python3 -m unittest -v` | Nenhuma tela |
| Protocolo da extensão | `node tests/browser-unit.js` | Node.js |
| Componentes, 270 testes, cerca de 480 segundos | `ARARA_COMPONENTS=yes ./tests/check-ui.sh` | Servidor X isolado |
| Gráfica | `./tests/check-ui.sh` | Servidor X isolado; Mutter para o ensaio completo |
| Benchmark | `ARARA_ONLY=yes ARARA_BENCH=yes ./tests/check-ui.sh` | Servidor X isolado |

O [GitHub Actions](https://github.com/thierryrene/arara-dock/actions/workflows/ci.yml) roda os testes de unidade, o teste de protocolo da extensão e uma compilação para bytecode a cada pull request e a cada push no `main`. Também monta o pacote `.deb` e o zip duas vezes cada, confere que as cópias são idênticas, [instala, atualiza e remove](#pacote-deb) o `.deb` em contêineres limpos e guarda os pacotes como artefato. As suítes de componentes e gráfica só rodam à mão.

As suítes de componentes e gráfica não tocam na sua área de trabalho. Usam uma pasta pessoal temporária, um D-Bus privado e um servidor X isolado: `xvfb-run`, se instalado; depois o servidor aninhado indicado em `ARARA_DISPLAY`; por fim, uma janela própria do Xephyr. Rode uma por vez em cada display. A de componentes tem limite de 800 segundos; em uma máquina lenta, use `ARARA_TIMEOUT=1200`.

Contagens de 30 de dezembro de 2026. Quatro verificações que dependem do tempo já falharam de vez em quando, em muitas execuções. Duas foram corrigidas, e as outras duas estão em observação. Uma execução da suíte de componentes também parou no meio, sem causa conhecida. Se algo assim acontecer aí, rode a suíte de novo e conte qual foi nas [issues](https://github.com/thierryrene/arara-dock/issues).

`tools/build-deb.sh` gera o [pacote `.deb`](#pacote-deb), e `/usr/bin/python3 tools/package.py`, um pacote portátil em `dist/arara-dock-<versão>-x11.zip`. Em um clone do git, só entram nos dois os arquivos que o git acompanha. Nenhum dos dois inclui preferências pessoais.

## Próximos passos

A lista completa dos itens abertos está no [plano de produto](PLANO.md). Parte deles tem uma [issue](https://github.com/thierryrene/arara-dock/issues), em dois marcos: [First public release](https://github.com/thierryrene/arara-dock/milestone/5) (primeira versão pública) e [Wayland](https://github.com/thierryrene/arara-dock/milestone/6). Em ordem de prioridade:

1. **Concluir a verificação em sessões reais:** prévias de janelas aceleradas por GPU e o custo com muitas janelas grandes, vários monitores, escala fracionária, papéis de parede claros, o tema Transparente sobre papéis de parede reais, letra com players reais, um mês inteiro de totais de rede e uso prolongado. Entre os recursos novos, faltam contadores de aplicativos reais, a lixeira pelo GVfs, arrastes a partir do gerenciador de arquivos, um gerenciador de senhas com o histórico ligado, os ícones que saltam e o destaque com aplicativos reais, o dock nas laterais, a interface em inglês, o botão da grade em cada versão do GNOME Shell, os painéis nas cores do tema, a memória em uso real e a instalação do `.deb` em um computador em uso.
2. **Testar a extensão em navegadores reais**, inclusive em pacotes Snap, e depois publicá-la.
3. **Avaliar outros provedores de guias**, como editores de código, só onde for possível listar e ativar guias de forma confiável.

Wayland exigiria um backend próprio e não é uma promessa. O [plano de produto](PLANO.md) traz os itens abertos e o histórico de correções, e o [changelog](CHANGELOG.md) (em inglês) lista o que mudou. Problemas e ideias vão para as [issues](https://github.com/thierryrene/arara-dock/issues/new/choose).

## Contribuir

Relatos de outras distribuições, monitores e players são especialmente úteis, assim como [traduções para outros idiomas](CONTRIBUTING.md#translations). As [issues abertas](https://github.com/thierryrene/arara-dock/issues) mostram parte do que está pendente, e o [plano](PLANO.md) traz a lista completa. Comece pelo [CONTRIBUTING.md](CONTRIBUTING.md). Para vulnerabilidades, veja o [SECURITY.md](SECURITY.md). Os dois estão em inglês.

## Licença

O Arara Dock é distribuído sob a [Licença MIT](LICENSE).

## Agradecimentos

- [Plank](https://launchpad.net/plank), a inspiração, e [Plank Reloaded](https://github.com/zquestz/plank-reloaded), que o mantém vivo. Os dois foram estudados como referência. O Arara Dock é uma base de código nova, não um fork, e não copia código, temas nem preferências deles.
- Os projetos GTK, PyGObject, Wnck e Cairo, que fazem o trabalho pesado.
