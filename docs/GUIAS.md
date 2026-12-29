# Conectar guias ao Arara

**Opcional.** Sem extensão, o painel mostra as janelas X11, com miniaturas se a opção **Prévia das janelas no painel** estiver ligada (é o padrão). Com guias listadas, o painel é uma lista de texto, sem miniaturas. O dock não lê perfis ou histórico do navegador, mas as miniaturas leem o conteúdo visível das janelas dele, como o de qualquer outra: localmente, só com o painel aberto, sem gravar nem enviar nada. A extensão precisa das permissões tabs (pode ler títulos e URLs), nativeMessaging (comunicação local) e alarms (reconexão). Páginas sem título, que o navegador nomeia pelo endereço, aparecem como “Sem título”. O código da extensão envia somente título, IDs de janela/guia, indicadores de áudio, atividade e privacidade; não envia campos de URL, capturas ou histórico. Um título pode conter informações pessoais. Guias privadas são excluídas. Dados não são gravados pelo Arara.

Feche o painel para encerrar consultas. Desative “Exibir títulos” para não consultar os provedores. Sem integração, títulos de janela X11 podem revelar páginas abertas, inclusive privadas, pois o sistema não distingue esse modo. O mesmo vale para as miniaturas: uma janela privada aparece como qualquer outra, e desligar os títulos não esconde as miniaturas; para isso, desligue a prévia. Quando a opção de guias está ligada e falta o provedor, os cartões de navegadores reconhecidos usam apenas “Janela 1”, “Janela 2” etc. no lugar do título, mas a miniatura continua visível.

Os comandos abaixo valem na pasta do projeto. Com o pacote `.deb`, essa pasta é `/usr/lib/arara-dock`: use `/usr/lib/arara-dock/integrar` e as extensões de `/usr/lib/arara-dock/browser/`.

## Chrome ou Chromium, instalação local para teste

1. Abra um terminal na pasta do projeto, onde está o arquivo `integrar`.
2. Em `chrome://extensions`, habilite o modo de desenvolvedor se estiver de acordo. Selecione **Carregar sem compactação** e escolha a pasta **browser/chrome**. Confira as permissões antes de aceitar.
3. Copie o identificador de 32 letras da extensão **Arara • Guias**. Rode `./integrar Chrome ID_DA_EXTENSAO` substituindo o último argumento. Para Chromium use `./integrar Chromium ID_DA_EXTENSAO`. O ID precisa corresponder à pasta carregada; mover o projeto pode mudá-lo.
4. Recarregue a extensão no navegador. No botão de controles do Arara → **Interação**, habilite painel no hover, títulos e **Consultar extensão de guias**. Clique em Aplicar.

## Firefox, instalação temporária

1. Na pasta do projeto rode `./integrar Firefox`.
2. Em `about:debugging#/runtime/this-firefox` escolha **Carregar extensão temporária** e abra **browser/firefox/manifest.json**. Refaça ao reiniciar o Firefox: esta versão não está assinada para distribuição permanente.
3. Habilite as mesmas opções do Arara. Não é preciso nem recomendado desabilitar verificações de assinatura.

## Uso e diagnóstico

Passe pelo ícone com uma janela aberta. J1/J2 são grupos de janelas do provedor, não IDs do X11. P1/P2 distinguem conexões de perfis e podem mudar após reiniciar. O painel atualiza enquanto visível. Clique numa linha para ativar e focar a janela. Teclado: clique no painel e use setas, Enter e Esc. Se só parte das janelas tiver guias listadas, o painel acrescenta linhas “Janela N” (pela contagem, sem título), que podem repetir janelas já cobertas pelas guias. Se uma guia foi fechada, o host rejeita o clique.

Se não aparecerem guias: confira se o app foi associado ao ícone correto, se as opções estão ligadas, se o host foi registrado para o navegador correto e recarregue a extensão. Cada perfil precisa habilitá-la. Pacotes Snap/Flatpak ou políticas corporativas podem limitar o Native Messaging. Não contorne o isolamento. É possível usar o dock sem essa integração. A conexão foi ensaiada com a ponte real e navegador simulado; falta homologação em navegadores reais.

[Chrome: carregar extensão](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world) · [Chrome: permissões](https://developer.chrome.com/docs/extensions/reference/api/tabs) · [Host nativo](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) · [Firefox: instalação temporária](https://extensionworkshop.com/documentation/develop/temporary-installation-in-firefox/) · [Mozilla: Native Messaging](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_messaging)
