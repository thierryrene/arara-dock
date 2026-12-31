# Estudo técnico — do Plank ao Arara

## Evidência e delimitação

Ambiente consultado: Ubuntu 20.04.6 x86-64, GNOME/X11, GTK 3.24, Wnck 3.36, Python do sistema 3.8. Pacote Plank do PPA ricotz 0.11.89+git20231220.7d76a21a. O catálogo APT local não ofereceu atualização; isso não descreve todos os repositórios existentes. A comparação estática partiu de duas árvores públicas obtidas em pasta temporária para consulta, não vinculadas ao Arara:

- [ricotz/plank, 7d76a21a](https://github.com/ricotz/plank/tree/7d76a21a4d5fe9771316fe2279fa414e29636586), correspondente ao identificador da versão instalada, não uma reprodução binária do pacote. [Correção seguinte](https://github.com/ricotz/plank/commit/396b87108a798912baa06db3e7bfe9862189c39b).
- [Plank Reloaded 0.11.179, 051f98b](https://github.com/zquestz/plank-reloaded/tree/051f98b465c306ebe98abfcf99af453b2d8398c6), [projeto](https://plankreloaded.org/). Referência para modularidade, integração X11 e evolução de docklets, não base copiada para o novo app.

Revisão dirigida aos fluxos do produto; não é auditoria de toda a árvore, infraestrutura ou segurança. Os fontes consultados não foram compilados nem modificados. O binário já instalado foi executado posteriormente na medição isolada abaixo.

## Mapa da arquitetura original

| Componente | Responsabilidade observada | Decisão para Arara |
|---|---|---|
| lib/DockController.vala, initialize, providers | coordena preferências por instância, itens, janelas, gerentes de posição, arraste, ocultação e renderização | separar janela, lógica de apps, mídia, monitor e persistência |
| lib/Services/WindowControl.vala, smart_focus | combina BAMF e Wnck; seleciona janelas, considera workspace e filtra skip_tasklist | Wnck + arquivos desktop; heurística de classe é limitada, validar antes de prometer paridade |
| lib/HideManager.vala, PositionManager, Widgets/DockWindow | geometria e interação com bordas | posição pela área útil e tamanho alocado, ocultação adiada até testes |
| lib/DockRenderer.vala, Drawing/DockTheme, Widgets/PreferencesWindow | desenho, animações, temas e ajustes | CSS GTK e Cairo; JSON próprio; não importar preferências ou código dos temas |
| docklets/CPUMonitor e Docklets/ | extensão especializada | amostrador Linux sem GTK, widget descartável; mídia por eventos independentes |

## Achados que mudam o desenvolvimento

| Local / prioridade | Causa e efeito | Tratamento e teste |
|---|---|---|
| CPUMonitorDockItem.vala:update, média | usa média suavizada com piso de 0,01, primeira medida desde boot e omite steal. Pode mostrar atividade artificial e mascarar oscilações. | Delta após duas leituras, incluir steal sem somar guest duas vezes; 0%, 100%, reinício e regressão de contadores testados. |
| Mesmo método, média | interpreta as três primeiras linhas de meminfo por posição, sem validar o resultado das leituras. O formato do host hoje funciona, mas a dependência é frágil. | Usar MemTotal e MemAvailable por chave e verificar unidade e denominador. Testes de ordem, ausência, recuperação e valores inválidos. |
| HideManager:handle_leave_notify_event, média | versão instalada envia (-1,-1) em vez do ponto real. O commit seguinte reverte isso e cita o bug 1786509. Sintoma local não reproduzido. | O Arara já tem ocultação automática e inteligente. Falta testar na sessão real saída por bordas, passagem para painel filho e múltiplos monitores. |
| preferences.ui, baixa | ajuste de atrasos vai até 2500 ms, mas o esquema permite mais. Efeitos do tema não são expostos. | Não tomar limite visual como contrato. O gerenciador complementar anterior trata esse caso; o Arara oferece ocultação automática e inteligente, sem ajuste de atraso para ela. |

[Contadores do kernel](https://docs.kernel.org/filesystems/proc.html) · [MPRIS](https://specifications.freedesktop.org/mpris/latest/Player_Interface.html). No Arara, idle inclui iowait; a série é uma média entre leituras de todos os núcleos. Memória usada = total − disponível, não total − livre. O histórico de CPU e RAM não vai ao disco; o de tráfego de rede, desde 2026-12-28, vai ([Rede](#rede-letra-e-espaçamento--2026-12-28)).

## Linguagem

| Opção | Ganho | Custo neste sistema |
|---|---|---|
| Python 3.8 + [PyGObject](https://pygobject.gnome.org/) / GTK 3 | UI nativa, GI para Wnck, Gio, Cairo disponíveis; testes rápidos | interpretador e memória residente a medir; não é binário compilado |
| Vala + GTK 3 | compila via C, natural para manter um fork e reaproveitar APIs GNOME | valac ausente; APT oferece 0.48.6, Reloaded requer >=0.48.18 em meson.build. A restrição é do fork, não de todo projeto Vala |
| Rust + gtk-rs | garantias de tipos e opção para serviços de longa duração | Cargo/rustc não localizados no PATH; validar bindings GTK 3/Wnck e versões do Focal |
| C/C++ + GTK | controle de recursos e ABI direta | cabeçalhos GTK não detectados via pkg-config, gestão manual de ciclo de vida e maior custo inicial |

**Decisão reversível:** prototipar com GTK nativo via Python já disponível. Trocar apenas com medições e necessidade demonstrada. X11 é o limite do backend de janelas atual, não da linguagem. Sem WebView, servidor web ou atualização do sistema.

## Medição exploratória local da edição X11

Uma rodada com Xvfb, Mutter, barramento privado, perfis temporários; 5 segundos por condição depois de 0,7 s de estabilização. Detecção da janela DOCK por libwnck em intervalos de ~20 ms. CPU em porcentagem de um núcleo, memória no fim de cada amostra em MiB via smaps_rollup. Apenas processo principal, sem Mutter, BAMF ou host opcional. A segunda condição tem serviço MPRIS com metadados simulados em Playing, não decodificação de áudio. Os recursos dos dois apps são diferentes.

| App | Janela detectada | Condição | CPU | RSS | PSS | Trocas voluntárias/s (thread principal) |
|---|---:|---|---:|---:|---:|---:|
| Arara | 227 ms | ocioso | 0,2% | 60,4 | 28,8 | 15,8 |
| Arara | — | MPRIS | 0,2% | 60,5 | 28,7 | 16,2 |
| Plank | 185 ms | ocioso | 0,0% | 42,6 | 17,2 | 0,2 |
| Plank | — | MPRIS | 0,0% | 42,6 | 17,2 | 0,0 |

0,0% significa abaixo da resolução da amostra; trocas voluntárias não são contagem de wakeups. O Plank registrou aviso de Matcher/BAMF e tema somente leitura nesse ambiente. A diferença de 11,6 MiB de PSS em repouso merece acompanhamento; não justifica por si só reescrita. Repetir com perfis representativos antes de extrapolar. A falha Cairo em capturas foi localizada no caminho de teste Gdk.pixbuf_get_from_window, substituído pela renderização do próprio widget em ImageSurface.

[PSI do Linux](https://docs.kernel.org/accounting/psi.html) · [Controle de posição MPRIS](https://specifications.freedesktop.org/mpris/latest/Player_Interface.html).

## Revisão de design e processamento · Arara Vidro

### Antes e depois, no mesmo protocolo

O ponto de comparação aqui é a edição anterior do **Arara**, não o Plank. Três processos por versão, 10 s por estado por processo, 0,7 s de estabilização, primeiro repouso e depois serviço MPRIS em Playing com título fictício. Perfil limpo em Xvfb/Mutter; D-Bus privado, painel fechado, monitor compacto habilitado e sem interação. O teste mede apenas o processo do dock, não GPU/compositor, navegador, host opcional ou áudio. Reproduzir com:

    ARARA_ONLY=yes ARARA_RUNS=3 ARARA_SECONDS=10 ARARA_TIMEOUT=120 ARARA_BENCH=yes ./tests/check-ui.sh

| Mediana | Repouso anterior | Repouso novo | MPRIS anterior | MPRIS novo |
|---|---:|---:|---:|---:|
| CPU (% de 1 núcleo) | 0,2 | 0,1 | 0,2 | 0,1 |
| RSS (MiB) | 60,5 | 49,0 | 60,6 | 57,2 |
| PSS (MiB) | 28,2 | 23,3 | 28,4 | 25,9 |
| Trocas voluntárias da thread principal/s | 15,9 | 7,4 | 15,7 | 7,3 |

Janela detectada em mediana de 226 ms nas duas versões. CPU nova variou de 0,1 a 0,2% em ambas as condições. Uma diferença de 0,1 ponto percentual coincide com a resolução do contador nesta janela; não concluir ganho percentual de CPU, autonomia ou FPS. A PSS divide memória compartilhada proporcionalmente; o resultado varia conforme os outros processos. Trocas de contexto não são uma contagem de wakeups. A rodada nova ocorreu após mudanças de temporização e do material, antes dos retoques finais nas bordas e reúso incremental de lançadores. Não se atribuem ganhos individuais a nenhuma mudança.

### Achados no código e decisões

- **Médio · apps.py, zoom/animate:** redimensionar Gtk.Image ou criar pixbuf por quadro causava novo cálculo de layout e movimentação do dock. Textura por ícone no maior tamanho necessário, área estável e callback de quadro apenas durante os 170 ms de transição. Teste: zoom altera o ícone e termina sem mudar a posição da janela. Custo: reservar espaço para a lente pode reduzir o número de ícones visíveis; há rolagem.
- **Médio · dock.py, visibility:** o ciclo de 180 ms rodava até com ocultação desligada. Agora só o modo automático/inteligente precisa dessa frequência. Para tela cheia isolada, o relógio de segundos compartilha ciclos com as métricas, com possível atraso até o próximo ciclo. Com ambos desligados não há timer de visibilidade.
- **Médio · core.py, Monitor.sample:** os núcleos, swap e PSI eram calculados o tempo todo. O resumo calcula apenas totais, e a abertura inicia a série por núcleo sem duplicar o histórico. O primeiro percentual por núcleo aguarda dois pontos. A leitura de CPU/RAM e os avisos continuam com o dock escondido, mas a visualização só é redesenhada quando visível.
- **Baixo · widgets.py, Music:** módulos de rede e executor de capas são carregados sob demanda. O módulo da letra é carregado junto com os widgets, mas o cliente HTTP só entra no primeiro pedido, com a letra ligada. O player expandido avança uma vez por segundo e a resposta inicial de posição atualiza a barra sem esperar o próximo ciclo. O modo compacto não consulta posição.
- **Memória das prévias · memory.py (2026-12-29):** as imagens em tamanho real eram liberadas, mas a biblioteca C guardava o espaço no processo. O dock agora chama `malloc_trim` uma vez quando o último painel fecha e uma vez depois do primeiro quadro; nada roda em repouso.
- **Buffers do player · bounded.py, artwork.py (2026-12-29):** o player não vazava, mas retinha memória nas arenas das threads de trabalho, onde o `malloc_trim` não alcança. As respostas da rede agora são lidas em partes de 64 KiB, e as capas grandes ou que não são PNG nem JPEG são decodificadas em um processo à parte, que devolve a memória ao terminar. No X aninhado, com players simulados e uma rodada de cada versão, a memória anônima ao fim de cada cenário caiu de cerca de 46 para 39 MiB com capas remotas e de cerca de 65 para 40 MiB com um PNG local de 3000x3000 a cada cinco capas; com capas locais comuns, quase não mudou.
- **Baixo · apps.py, reload:** preservar grupos que continuam com os mesmos XIDs evita refazer ícones e botões ao abrir outra janela. A suíte valida a identidade do primeiro lançador e o encerramento dos testes sem segurar Wnck.Window.
- **Visual · glass.py:** borda, reflexos e transparência reais via canal alfa do compositor. O material não lê pixels de outros apps; quem lê, desde 2026-12-28, são só as [prévias de janelas](#prévias-de-janelas-e-processos--2026-12-28) e o [destaque](#saltos-destaque-bordas-e-idioma--2026-12-28) da janela escolhida nelas. Não há desfoque de fundo do sistema nem dependência de extensões do GNOME. A prévia do dock nas preferências é uma ilustração, não uma captura da mesa.

## Medição de 2026-12-27

Três processos por configuração, 10 s por estado, 0,7 s de estabilização, repouso e depois MPRIS em Playing com título fictício. Xephyr aninhado (1600×1200), Mutter 3.36.9, D-Bus privado, perfil temporário, painéis fechados e sem interação. O Plank não foi executado nesta rodada. Reproduzir com um Xephyr em `:97`:

    ARARA_ONLY=yes ARARA_RUNS=3 ARARA_SECONDS=10 ARARA_TIMEOUT=420 ARARA_BENCH=yes ARARA_DISPLAY=:97 ./tests/check-ui.sh

Comparação da configuração padrão com a medição anterior. O servidor X mudou (antes Xvfb) e o código ganhou reserva de espaço, sombra e outras alterações; as colunas não são o mesmo ensaio e as diferenças não podem ser atribuídas a uma mudança.

| Mediana | Repouso anterior (Xvfb) | Repouso em 2026-12-27 (Xephyr) | MPRIS anterior (Xvfb) | MPRIS em 2026-12-27 (Xephyr) |
|---|---:|---:|---:|---:|
| CPU (% de 1 núcleo) | 0,1 | 0,1 | 0,1 | 0,2 |
| RSS (MiB) | 49,0 | 50,0 | 57,2 | 59,0 |
| PSS (MiB) | 23,3 | 22,9 | 25,9 | 25,7 |
| Trocas voluntárias da thread principal/s | 7,4 | 4,0 | 7,3 | 4,0 |

Por configuração, na mesma rodada:

| Configuração | Estado | CPU % | RSS | PSS | Trocas/s, thread principal | Trocas/s, todas as threads |
|---|---|---:|---:|---:|---:|---:|
| Padrão | repouso | 0,1 | 50,0 | 22,9 | 4,0 | 4,0 |
| Padrão | MPRIS | 0,2 | 59,0 | 25,7 | 4,0 | 4,0 |
| `metrics=false` | repouso | 0,0 | 46,3 | 21,7 | 1,0 | 1,0 |
| `metrics=false` | MPRIS | 0,0 | 58,3 | 25,2 | 1,0 | 1,0 |
| `fullscreen=false` | repouso | 0,1 | 49,8 | 22,9 | 4,5 | 4,5 |
| `fullscreen=false` | MPRIS | 0,1 | 59,0 | 25,8 | 3,5 | 3,5 |

Janela detectada em mediana de 226 ms na configuração padrão. Na configuração padrão, as trocas variaram de 3,5 a 5,0 por segundo entre processos. Sem métricas ficaram em 1,0, o que associa a maior parte delas, neste ambiente, ao widget de CPU/RAM. Desligar a ocultação em tela cheia não mostrou diferença distinguível dessa variação. Nas amostras, a soma das threads foi igual à da thread principal. CPU de 0,0 a 0,2% está na resolução do contador; trocas de contexto não são contagem de wakeups, e nada aqui mede autonomia, FPS, GPU ou compositor.

### Observação na sessão real

Uma leitura de 20 s em 2026-12-27 numa sessão GNOME/X11 em uso, com o Arara (tema Vidro, em cima, 42 px, métricas ligadas) e o Plank abertos ao mesmo tempo, lendo `/proc` dos dois processos nos mesmos instantes. Sem interação com o dock.

| App | Trocas voluntárias/s, todas as threads | CPU (% de 1 núcleo) | PSS (MiB) |
|---|---:|---:|---:|
| Arara | 12,3 | 0,15 | 22,0 |
| Plank | 17,0 | 0,10 | 21,9 |

Uma leitura anterior de 20 s só do Arara deu 12,5 trocas/s na thread principal e 0,20% de CPU. A janela apareceu cerca de 2,1 s depois do comando, medido de fora em intervalos de 250 ms e incluindo a partida do interpretador; não é comparável aos 226 ms do benchmark, que mede outra coisa. Durante a leitura o título de uma janela mudava várias vezes por segundo, e cada mudança acorda qualquer programa que acompanha janelas; por isso os números são mais altos que os do ensaio isolado e não representam repouso. É uma amostra única: serve para dizer que, sob a mesma carga de eventos, os dois ficaram na mesma ordem de grandeza, não para afirmar qual é mais leve.

### Observação de 2026-12-28

Mesma sessão, com um player tocando, cinco janelas maximizadas e o dock em uso. A comparação de 5 min com o Plank não terminou: o Plank foi encerrado no meio da leitura. Ficaram leituras só do Arara, de `/proc`, somando todas as threads:

| Situação | Duração | CPU (% de 1 núcleo) | Trocas voluntárias/s | PSS (MiB) |
|---|---:|---:|---:|---:|
| Preferências sendo ajustadas e dock em uso | 120 s | 3,20 | 117,6 | 82,7 |
| Mesma instância, logo depois | 30 s | 1,43 | 70,6 | 82,7 |
| Instância recém-aberta, sem interação, player tocando | 20 s | 0,30 | 8,3 | 41,5 |

A diferença entre as duas primeiras linhas e a terceira levou a um vazamento: cada mudança de preferência reconstrói o dock, e a lista de aplicativos anterior ficava viva, ainda ligada aos sinais de janelas e de ícones. No X aninhado, doze reconstruções levavam o PSS de 35,5 para 44,4 MiB com treze listas vivas; com a correção ficam 36,6 MiB constantes e uma lista. Abrir, pesquisar e fechar as preferências quatro vezes custou 7 MiB na primeira vez e cerca de 0,3 MiB em cada uma das seguintes. Um perfil de 40 s com cProfile, sem interação, somou 0,3 s de Python, quase tudo na partida; em regime, uma leitura de métricas por segundo.

O que estas leituras não dizem: a correção não foi medida na sessão real por tempo comparável; os 41,5 MiB da terceira linha incluem o carregamento da capa pela rede e não foram decompostos; wakeups reais, uso de horas e a comparação com o Plank continuam sem medição.

## Prévias de janelas e processos · 2026-12-28

### Como funciona

- **Prévias (`preview.py`, `overview.py`).** O dock lê o conteúdo das janelas do aplicativo cujo painel está aberto, pela libX11: copia a janela para um pixmap, traz a imagem, reduz para no máximo 224x140 px lógicos, ou 288x180 quando o aplicativo tem uma só janela (até a 0.3.0, sempre 220x140), e descarta a original. As janelas estrangeiras do GDK foram evitadas porque ficam em cache com o tamanho e o estado antigos, e reler uma delas depois de redimensionar ou fechar devolve memória velha ou derruba o Cairo. O servidor X não é travado durante a leitura: se a janela some no meio, a miniatura é descartada.
- **Ritmo.** Uma leitura ao abrir, depois uma por segundo, e outra se a lista de janelas mudar. Uma janela por vez, em tempo ocioso do laço principal. Ao fechar, os timers param e as miniaturas são descartadas.
- **O que não é lido.** Janelas minimizadas e de outros espaços recebem um aviso no lugar da miniatura. Sem compositor nada é lido, porque uma área coberta traria pixels de outras janelas.
- **Processos (`core.py`, `Monitor`).** Com o painel de desempenho aberto, uma varredura por segundo de `/proc/<pid>/stat`: nome, tempo de CPU e páginas residentes, nunca a linha de comando. O nome tem até 15 caracteres, limite do kernel. A soma da memória por nome conta páginas compartilhadas uma vez por processo e superestima navegadores. A bateria é lida fora da thread da interface, a cada 10 s, porque o controlador de um notebook pode demorar mais de 100 ms.

### Custo

Nada disso roda com os painéis fechados. No servidor X aninhado:

| Operação | Tempo aproximado |
|---|---:|
| Ler e reduzir uma janela de 1366x740 (mediana) | 5 a 9 ms |
| Varrer cerca de 490 processos | 9 a 10 ms |

Falta medir na sessão real: janelas em alta resolução, janelas aceleradas por GPU e muitas janelas grandes no mesmo painel. O custo da leitura cresce com o número de pixels da janela; não extrapolar a partir destes números. As tabelas de CPU e memória das seções anteriores são de antes destes recursos e não foram repetidas.

## Rede, letra e espaçamento · 2026-12-28

### Como funciona

- **Rede (`core.py`, `Traffic`; `widgets.py`, `Network`).** Uma leitura de `/proc/net/dev` por segundo, com o painel aberto ou fechado. A velocidade é a diferença entre duas leituras. Havendo interfaces físicas, só elas contam, porque contêineres, pontes e túneis repetem o mesmo tráfego; o `/sys` só é consultado para uma interface nova. O bloco do dock mostra também os totais de hoje, da semana e do mês, somando download e upload. Eles vêm dos dias já em memória, sem reler o arquivo, e começam em MiB para o texto não mudar a cada pacote. O bloco manteve a largura e a altura que tinha só com as taxas.
- **Histórico.** Os contadores do kernel recomeçam a cada inicialização da máquina, então o dock soma as diferenças por dia em `~/.local/share/arara-dock/traffic.json`. O arquivo guarda também o identificador da inicialização e os últimos contadores: se o dock reabre na mesma inicialização, o que passou com ele fechado entra no dia atual. Depois de reiniciar, o que passa antes de o dock abrir não é contado. A gravação ocorre no máximo uma vez por minuto, só se algo mudou, ao desligar o widget e ao encerrar o dock. Ficam os 400 dias mais recentes com registro.
- **Letra (`lyrics.py`; `widgets.py`, `Music`).** Só com a opção ligada e o painel do player aberto. Um pedido HTTPS por faixa a `lrclib.net`, em outra thread, com limite de 8 s e 1 MiB, sem seguir redirecionamentos. As últimas 32 respostas ficam em memória, inclusive "não encontrada"; falhas não ficam, e a faixa é pedida de novo quando o painel reabre. Se o servidor pedir uma pausa (código 429), o dock espera o tempo indicado, até uma hora. A linha atual muda no mesmo relógio de um segundo da barra de progresso.
- **Espaçamento (`dock.py`, `widgets.py`).** Com a ocultação em "Nunca", a reserva é a altura da barra mais 10 px até a borda da tela e mais 6 px de folga para as janelas. As reservas citadas em medições anteriores não têm essa folga. Os painéis abrem a 10 px da barra.

### Custo

Entre os recursos desta seção, o widget de rede é o único que trabalha com os painéis fechados. Ele segue o mesmo ritmo de um segundo dos outros widgets e só redesenha quando o texto exibido muda.

| Situação | CPU (%) | Trocas voluntárias/s | Memória |
|---|---:|---:|---:|
| X aninhado, padrão, repouso, com o widget de rede | cerca de 0,3 a 0,4 | 6 | — |
| X aninhado, padrão, repouso, sem o widget de rede | 0,2 | 5 | — |
| Sessão real, painéis fechados, 20 s, antes do widget de rede | 0,25 | — | 43 MiB |
| Sessão real, todos os widgets ligados, painéis fechados, 30 s | 0,33 | — | 42 MiB (PSS) |

A diferença entre as duas primeiras linhas está dentro da variação entre rodadas; não dá para atribuí-la ao widget. As leituras da sessão real são amostras únicas e curtas, em momentos diferentes: não medem o custo do widget e não são comparáveis às do servidor aninhado.

Falta verificar na sessão real: letra com um player de verdade, um mês de histórico de tráfego e o custo com painéis abertos ou por horas de uso.

## Blocos, temas e ocultação · 2026-12-28

### O que roda, e quando

| Recurso | Em repouso | O que o faz trabalhar |
|---|---|---|
| Menu, rolagem, clique do meio, arrastes | nada | o gesto; o menu é montado ao abrir e destruído ao fechar |
| Pedidos de atenção | nada | sinais de estado das janelas, já acompanhados antes |
| Contadores e progresso (`entries.py`) | uma assinatura no barramento de sessão | cada `LauncherEntry.Update`; um redesenho por ícone a cada 200 ms, no máximo |
| Lixeira (`trashtile.py`) | um monitor de arquivos | mudanças na lixeira, agrupadas em 200 ms; contagem fora da thread da interface |
| Pastas fixadas (`stacks.py`) | nada; o bloco usa um ícone do tema e não toca na pasta | abrir o painel: leitura em outra thread, esperada por até 50 ms e entregue depois se demorar |
| Temas (`appearance.py`) | um monitor na pasta de temas | salvar um arquivo; o modo do sistema só é acompanhado com a opção ligada |
| Relógio, bateria (desligados por padrão) | um despertar por minuto cada | a virada do minuto; o relógio usa um `timerfd`, que também percebe a suspensão e a mudança de hora |
| Espaços e área de trabalho (desligados por padrão) | nada | sinais do Wnck e cliques |
| Histórico da área de transferência (desligado por padrão) | nada | troca do dono da área de transferência |
| Ocultação com janela maximizada (`placement.py`) | sinais das janelas, sem timer | mudança de estado, de espaço ou de tamanho de uma janela maximizada. Enquanto ela cobre o dock, o ponteiro é lido a cada 180 ms, porque não há sinal para ele |

Um bloco desligado não chega a ser criado. Os ícones que ficam sempre à vista, como os do próprio dock (`icons.py`) e o × dos cartões, são desenhados em Cairo: o primeiro ícone simbólico do tema fazia o GTK carregar a librsvg, com cerca de 8 MiB de memória residente, 2 deles proporcionais. Até a 0.2.0, ligar o histórico da área de transferência ou a área de trabalho ainda a carregava. Com os dois ligados, o dock ocupava 52,0 MiB (PSS) logo depois de aberto e passou a ocupar 47,5, em uma rodada de cada versão no X aninhado. Na 0.3.0, os botões do player e alguns painéis ainda usavam ícones do tema e a carregavam quando apareciam; desde então nada da interface a carrega, como está em [Movimento, painéis e símbolos](#movimento-painéis-e-símbolos--2026-12-30).

### Medição

Três rodadas de 20 s por estado, intercaladas entre a versão anterior (`main`, commit `b82d8c8`) e a nova, 0,7 s de estabilização, Xephyr aninhado (1600x1200), Mutter, D-Bus privado, perfil temporário, painéis fechados e sem interação. Medianas; memória em MiB. As configurações foram trocadas numa cópia temporária de `tests/bench.py`, chamada com:

    ARARA_ONLY=yes ARARA_BENCH=yes ARARA_SECONDS=20 ARARA_TIMEOUT=400 ARARA_DISPLAY=:91 ./tests/check-ui.sh

| Versão e configuração | Estado | CPU % | Trocas voluntárias/s | RSS | PSS |
|---|---|---:|---:|---:|---:|
| Anterior, padrão | repouso | 0,30 | 6,0 | 50,6 | 23,2 |
| Anterior, padrão | MPRIS | 0,25 | 6,0 | 59,6 | 26,0 |
| Nova, padrão | repouso | 0,30 | 6,0 | 53,6 | 24,7 |
| Nova, padrão | MPRIS | 0,25 | 6,0 | 62,5 | 27,5 |
| Nova, sem lixeira, contadores e pastas | repouso | 0,30 | 6,0 | 53,1 | 24,3 |
| Nova, sem lixeira, contadores e pastas | MPRIS | 0,20 | 6,0 | 62,3 | 27,2 |
| Nova, todos os blocos ligados | repouso | 0,35 | 6,3 | 62,7 | 27,7 |
| Nova, todos os blocos ligados | MPRIS | 0,25 | 6,0 | 62,9 | 27,8 |
| Nova, `hide=dodge` | repouso | 0,25 | 8,0 | 53,4 | 24,7 |
| Nova, `hide=dodge` | MPRIS | 0,30 | 8,0 | 62,3 | 27,5 |

- **CPU:** as diferenças estão dentro da variação entre rodadas, que foi de até 0,2 ponto na mesma configuração.
- **Memória:** a versão nova usa cerca de 1,5 MiB a mais de PSS na configuração padrão. A maior parte não some ao desligar lixeira, contadores e pastas. Com todos os blocos, o repouso já parte da memória que a configuração padrão atinge quando o player aparece.
- **`hide=dodge`:** 8 trocas por segundo em vez de 6, em todas as rodadas. Um ensaio à parte contou as chamadas da verificação de visibilidade: uma por abertura e nenhuma depois, sem timer. A origem das duas trocas a mais não foi isolada. O estado com uma janela maximizada cobrindo o dock não foi medido aqui.

Nada disso foi medido na sessão real, nem com pastas na barra, contadores chegando ou textos sendo copiados.

## Saltos, destaque, bordas e idioma · 2026-12-28

### Como funciona, e quando roda

| Recurso | Em repouso | O que o faz trabalhar |
|---|---|---|
| Ícones que saltam (`bounce.py`, `bouncer.py`) | nada: sem ícone no ar, não há relógio de quadros nem desenho a mais | abrir um aplicativo ou um pedido de atenção; cada salto dura 0,65 s, até a janela aparecer ou por sete saltos, e três por pedido |
| Destaque da janela (`peek.py`, `veil.py`) | nada, mesmo com o painel aberto e o ponteiro fora dos cartões | 250 ms sobre um cartão, ou 80 ms ao trocar de cartão ou usar as setas; depois, uma leitura por segundo, e outra 250 ms depois que a janela se move ou muda de tamanho |
| Ícones do próprio dock (`icons.py`, `lens.py`) | nada: em 12 s de repouso, nenhum foi redesenhado | o ponteiro entrar em um deles ou sair: 170 ms de animação, só dele, com 0,13 a 0,28 ms por desenho em 42 px |
| Bordas laterais (`edges.py`, `tips.py`) | nada a mais que em cima ou embaixo | montar o dock e abrir painéis, menus e dicas |
| Idioma (`i18n.py`) | nada: o catálogo é lido uma vez, ao abrir ou trocar a opção | cada texto exibido custa uma consulta a um dicionário em memória |

- **Salto.** O ícone no ar é desenhado pela janela do dock, sobre a barra e a margem da sombra, porque a lista de aplicativos corta o que sai dela. O tamanho da janela, a posição e a reserva de espaço não mudam. A altura é limitada pelo espaço que sobra até o fim da janela; com a ampliação ligada, sobra menos.
- **Destaque.** Uma janela sem foco nem entrada cobre os monitores em que a janela escolhida está, menos a barra e o painel (com um tema sem barra, como o Transparente, só o painel fica de fora), e desenha nela uma cópia da janela no lugar real. Desde a 0.2.0, a cópia é um pixmap do servidor X, no tamanho real e com a barra de título: a libX11 copia a janela para ele, o Cairo o desenha, e os pixels não passam pelo processo do dock. O pixmap anterior é liberado a cada nova leitura, e o último, no fim do destaque. Na 0.1.0, a imagem era trazida para o processo, e desenhá-la fazia o Cairo reservar 64 MiB de memória compartilhada, só em parte ocupados, que ele não devolvia mais. Nenhuma janela alheia é movida, elevada ou focada. Sem compositor não há destaque, como nas prévias.
- **Bordas.** As contas são feitas para uma barra em cima ou embaixo; a lateral é a mesma conta espelhada na diagonal. A reserva usa os quatro lados do `_NET_WM_STRUT_PARTIAL` e não existe em uma borda que dois monitores dividem.
- **Idioma.** Os textos do código são em português. O inglês vem de um catálogo gettext gerado por `tools/catalog.py`, sem as ferramentas do gettext. Se o catálogo faltar ou estiver danificado, o dock abre em português.

### Medição em repouso

Três rodadas de 20 s por estado, intercaladas entre a versão anterior (`main`, commit `e2e5dba`) e a nova (`603d968`), 0,7 s de estabilização, Xephyr aninhado (1600x1200), Mutter, D-Bus privado, perfil temporário, painéis fechados e sem interação. Medianas; memória em MiB. As configurações foram trocadas numa cópia temporária de `tests/bench.py`.

| Versão e configuração | Estado | CPU % | Trocas voluntárias/s | RSS | PSS |
|---|---|---:|---:|---:|---:|
| Anterior, padrão | repouso | 0,20 | 6,0 | 53,4 | 24,6 |
| Anterior, padrão | MPRIS | 0,30 | 6,0 | 62,3 | 27,3 |
| Nova, padrão | repouso | 0,30 | 6,0 | 53,6 | 24,7 |
| Nova, padrão | MPRIS | 0,25 | 6,0 | 62,2 | 27,3 |
| Nova, `language=en` | repouso | 0,25 | 6,0 | 53,7 | 24,9 |
| Nova, `language=en` | MPRIS | 0,25 | 6,0 | 62,4 | 27,5 |
| Nova, `edge=left` | repouso | 0,20 | 6,0 | 53,0 | 24,4 |
| Nova, `edge=left` | MPRIS | 0,20 | 6,0 | 53,1 | 24,4 |
| Nova, todos os blocos ligados | repouso | 0,30 | 6,0 | 62,3 | 27,5 |
| Nova, todos os blocos ligados | MPRIS | 0,25 | 6,0 | 62,4 | 27,6 |
| Nova, todos os blocos, `edge=left` | repouso | 0,25 | 6,3 | 62,2 | 27,4 |
| Nova, todos os blocos, `edge=left` | MPRIS | 0,25 | 6,0 | 62,3 | 27,4 |

- **Padrão:** nenhuma diferença que dê para distinguir da variação entre rodadas, nem de CPU nem de memória. Na mesma configuração, a CPU variou até 0,1 ponto e a PSS até 0,9 MiB.
- **Inglês:** nada mensurável em repouso; a PSS ficou 0,2 MiB acima, dentro da variação.
- **Lateral:** o mesmo ritmo. Com um player, a memória não sobe como em cima ou embaixo, provavelmente porque na coluna o bloco de mídia é só a capa, sem os botões com ícones simbólicos. A causa não foi isolada.
- A versão anterior já tinha todos os blocos da seção passada; os números não são comparáveis linha a linha com os daquela tabela, medida em outro momento.

### Custo do salto e do destaque

Medidos no mesmo servidor aninhado, com um roteiro temporário que não faz parte da suíte. A CPU é do processo do dock, em % de um núcleo.

| Situação | CPU (%) |
|---|---:|
| Dock em repouso, 4 s | 0,3 |
| Um ícone saltando, 4 s (três rodadas) | 4,9 a 5,0 |
| Painel com três prévias aberto, 10 s | 0,8 |
| O mesmo painel, com uma janela em destaque, 10 s | 1,7 |

| Leitura da janela em tamanho real | Mediana de 41 leituras | Memória da cópia |
|---|---:|---:|
| 620x437 | 0,7 ms | 1,0 MiB |
| 1366x740 | 2,0 ms | 3,9 MiB |
| 1560x1000 | 3,2 ms | 6,0 MiB |

As leituras da tabela são de 2026-12-28, quando a cópia vinha para o processo do dock; hoje ela ocupa a memória do servidor X. A cópia ocupa quatro bytes por pixel; uma janela que enche uma tela 4K ocuparia perto de 32 MiB enquanto durasse o destaque. Isso é uma conta, não uma medida. As janelas do ensaio são desenhos simples, sem GPU. O trabalho do compositor para escurecer a tela não entra nos números.

Nada disso foi medido na sessão real, em telas de alta densidade ou com janelas aceleradas por GPU.

## Movimento, painéis e símbolos · 2026-12-30

### Como funciona, e quando roda

Um movimento é um valor a caminho de outro, calculado no relógio de quadros da janela (`motion.py`). Ele termina sozinho, e em repouso nenhum existe. São três durações: 100 ms para sair, 160 para aparecer e 200 para trocar de lugar.

| Peça | O que a faz trabalhar | O que é feito por quadro |
| --- | --- | --- |
| Barra (`shelf.py`) | um lançador ou bloco que entra, sai ou muda de ordem | pinta de novo o que está na barra, mais perto do lugar novo. O layout é feito uma vez só, já no fim do caminho. Uma barra que encolhe guarda a janela no tamanho antigo até terminar: há no máximo uma mudança de tamanho |
| Painéis, destaque e a barra que se esconde (`widgets.py`, `peek.py`, `dock.py`) | abrir, fechar, esconder e voltar | muda a posição e a opacidade da janela. Quem compõe é o gerenciador de janelas; o dock não pinta nada |
| Última imagem (`afterimage.py`) | fechar um painel, trocar de tema, uma janela que entra no painel ou sai dele | muda a opacidade de uma cópia feita pelo servidor X. O que fechou já fechou: nenhuma lógica espera pelo movimento |
| Marcas, contadores e lixeira (`apps.py`, `glass.py`, `icons.py`) | abrir, ganhar o foco, contador novo, lixeira que enche ou esvazia | pinta só aquele ícone |
| Capa e letra (`widgets.py`) | faixa ou verso novo | pinta só a capa, ou as cinco linhas |

- O GNOME Shell 3.36 tem uma animação própria para janelas do tipo `DIALOG` e nenhuma para `UTILITY`. Os painéis passaram para o segundo tipo, ou haveria dois movimentos ao mesmo tempo.
- O Mutter não deixa uma janela nova nascer fora da área útil. Por isso um painel parte no máximo 4 px mais perto da barra do que o lugar dele.
- Com a janela fora da tela ou com as animações desligadas, no dock ou no GNOME (`gtk-enable-animations`), o valor chega na hora. Sem compositor, painéis, destaque, última imagem e a barra que se esconde também não se movem; o deslize na barra, as marcas, a lixeira, a capa e a letra continuam.
- O GTK carrega a librsvg no primeiro ícone simbólico do tema. No tema Adwaita, as abas das preferências também a carregavam, por um botão de opção que nem aparece; `-gtk-icon-source: none` evita isso.

Limites conhecidos: um player que vai embora some na hora, enquanto o resto desliza; em uma lista que rola, a barra de rolagem e o sombreado das pontas ficam sem pintar durante o deslize; e ícones que trocam de ordem passam uns sobre os outros.

### Custo

CPU do processo do dock no X aninhado, com o player à vista: média de 12 repetições, já descontado o que o dock gasta parado no mesmo tempo. Dois temas, Noite e Transparente, em um roteiro temporário que não faz parte da suíte.

| Situação | 0.3.0 | Nova, com animações | Nova, sem animações |
|---|---:|---:|---:|
| Um lançador entra ou sai da barra | 8 e 7 ms | 70 e 58 ms | 8 e 5 ms |
| Um painel abre e fecha | 11 e 10 ms | 20 e 18 ms | 12 e 10 ms |

O deslize é o movimento caro, porque a barra inteira é pintada de novo em cerca de 13 quadros, e o player sozinho custa perto de 1 ms em cada um. Ele só acontece quando um aplicativo abre, fecha ou muda de ordem.

Processo real, configuração padrão, duas rodadas intercaladas de cada versão, no mesmo servidor. Memória em MiB.

| Versão | Estado | CPU (ms por segundo) | Trocas voluntárias/s | RSS | PSS |
|---|---|---:|---:|---:|---:|
| 0.3.0 | repouso | 2,8 e 2,6 | 6,0 | 53,5 | 25,2 a 25,4 |
| Nova | repouso | 3,2 e 2,7 | 6,0 | 53,5 | 25,2 a 25,4 |
| 0.3.0 | player com uma faixa | — | — | 62 | 27,9 |
| Nova | player com uma faixa | — | — | 54,2 | 25,7 |

Em repouso, a diferença de CPU é do tamanho da que há entre duas rodadas da mesma versão. A de memória com o player é a librsvg, que não é mais carregada.

Nada disso foi medido na sessão real, em telas de alta densidade ou a mais de 60 quadros por segundo.

## Blocos do sistema e menu do ícone · 2026-12-30

### Como funciona, e quando roda

Nenhuma peça consulta nada de tempos em tempos. Um bloco desligado não chega a ser carregado.

| Peça | O que a faz trabalhar | O que é feito |
| --- | --- | --- |
| Volume e microfone (`sound.py`, `soundtile.py`) | aviso do servidor de som, rolagem ou clique | lê de novo os dispositivos. Para cada um há um pedido por vez, e dos que esperam vale só o último |
| Brilho e Luz Noturna (`brightness.py`, `screentile.py`) | aviso do serviço do GNOME, rolagem ou clique | mostra o valor novo, ou escreve um por vez, também só o último |
| Não Perturbe (`quiettile.py`) | a chave do GNOME que muda | troca o desenho do sino |
| Sessão (`session.py`, `powertile.py`) | abrir o painel | pergunta ao GNOME e ao `logind` o que é permitido |
| Menu do ícone (`apps.py`, `launcher.py`, `recents.py`) | o botão direito | lê os espaços, os monitores e a lista de arquivos recentes, e solta tudo em seguida |
| Bloco de mídia sem nada tocando (`widgets.py`) | nada | fica o quadrado da capa, já pintado |

- **Servidor de som ausente:** o dock espera o arquivo do socket aparecer. Um servidor em outra máquina (`PULSE_SERVER=tcp:…`) não tem o que vigiar, e só um clique no bloco tenta de novo.
- **Espaços e monitores:** com `workspaces-only-on-primary`, o padrão do GNOME, só o monitor principal tem espaços. Para janelas em outro, o menu oferece só os monitores.
- **`GtkRecentManager`:** o GTK 3 deixa cada um ligado às configurações mesmo depois de liberado. O dock cria um por menu aberto e desfaz essa ligação; sem isso, a primeira mudança da opção de arquivos recentes escreveria em memória já devolvida e derrubaria o processo.
- **Arquivos em rede:** perguntar por um arquivo em um servidor que não responde travaria o dock. O caminho, com seus links, é comparado antes com a tabela de montagens, e o que passa por uma montagem de rede fica de fora.

### Custo

Processo real em repouso, com a bandeja padrão e sem player, em um servidor X aninhado de 1600x1200 com Mutter: duas rodadas intercaladas de 20 segundos. O som vinha de um PulseAudio próprio, com duas saídas e um microfone inventados. Memória em MiB. A máquina fazia outros ensaios ao mesmo tempo, então os números de CPU servem para comparar as linhas entre si, não com os das seções anteriores.

| Versão | CPU | Trocas voluntárias/s | RSS | PSS |
|---|---:|---:|---:|---:|
| Antes dos blocos | 0,65 e 0,50% | 6,0 | 53,5 e 53,7 | 26,5 e 25,2 |
| Nova, configuração padrão | 0,65 e 0,55% | 6,0 e 6,1 | 53,9 e 54,3 | 24,8 e 25,0 |
| Nova, com os quatro blocos | 0,55 e 0,60% | 5,8 e 6,1 | 55,8 e 56,3 | 26,3 e 28,0 |

Em repouso, a CPU não se distingue da variação entre rodadas. Os quatro blocos juntos somam cerca de 2 MiB, quase tudo da biblioteca de som e dos ícones.

O menu de um ícone com 2.000 arquivos na lista de recentes abre em 38 a 58 ms, dos quais cerca de 25 são o GTK lendo o arquivo. Uma lista comum tem dezenas de itens, não milhares.

Nada disso foi medido com caixas de som, microfone, tela ou sessão de verdade: brilho, Luz Noturna, bloqueio e desligamento responderam a serviços simulados. O PipeWire não foi testado.
