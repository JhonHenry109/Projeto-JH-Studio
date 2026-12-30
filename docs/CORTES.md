# JH Studio 1.3.0 · Corte rápido

## Exemplo de uso

Para tirar dois segundos de uma tomada de seis segundos, abra **Cenas**, escolha a cena no trilho e clique em **Cortar vídeo**. A tesoura na linha da tabela abre o mesmo painel.

1. Escolha o vídeo associado à cena ou outro vídeo da pasta do projeto. Se ele não estiver na lista, abra **Arquivos** e atualize o inventário.
2. Posicione o vídeo em 1 segundo e pressione **I**. Avance até 3 segundos e pressione **O**. Também é possível arrastar as duas marcas ou digitar os segundos. Os tempos começam no zero do arquivo, independentemente do horário da cena no roteiro.
3. Selecione **Remover o trecho**. A área vermelha sai da cópia e as duas partes restantes ficam unidas em um vídeo de cerca de quatro segundos. Para guardar apenas os dois segundos selecionados, escolha **Manter só o trecho**.
4. Clique em **Prévia do corte**. Para rever a junção, a prévia começa até três segundos antes da remoção. Use **Restaurar marcas** para começar de novo.
5. Clique em **Salvar cópia MP4** e mantenha o Studio aberto. Acompanhe o aviso na tela de Cenas. O cancelamento fica disponível até a etapa final de gravação.
6. Use **Ver cópia** para localizar o vídeo no inventário. Ele fica em `Cortes JH` na pasta do projeto. O Studio associa a cópia à cena e mantém os vínculos anteriores, os originais e a duração planejada.

## Requisitos e limites

Extraia todo o ZIP em uma pasta nova e abra `JH-Studio/JH-Studio.exe`. Feche a edição anterior primeiro. As duas edições compartilham o perfil local. Os dados continuam no esquema 1.

O aplicativo usa WebView2 no Windows x64. Para cortar, são necessários FFmpeg e FFprobe da mesma instalação no PATH do Windows, com suporte ao protocolo fd, ao codificador de vídeo libx264 e ao codificador de áudio AAC. Esses executáveis não acompanham o ZIP. A organização das produções funciona sem eles.

O corte trabalha com um vídeo e uma seleção por operação. Se o Windows não conseguir exibir o codec, as marcas numéricas continuam disponíveis quando o FFprobe reconhece o vídeo. Selecione no mínimo 0,1 segundo. O resultado é recodificado em MP4 H.264, com a primeira faixa de áudio em AAC quando disponível. A duração real pode variar dentro dos limites dos quadros. Outras faixas, capítulos e arquivos de legenda não são copiados. Reserve espaço para a cópia. Uma exportação é interrompida ao atingir 30 minutos de processamento.

## Verificação local

Os testes em mídia gerada para a revisão incluíram extração, remoção interna, cor dos quadros, duração, áudio, ausência de áudio, mudança da origem, cancelamento, falha de escrita e indisponibilidade das ferramentas. A suíte aprovou 86 testes. O Windows não permitiu criar o link simbólico de um teste, que ficou ignorado.

O executável desta montagem não tem assinatura digital. Confira os valores com `Get-FileHash -Algorithm SHA256` e o nome do arquivo. Os mesmos hashes estão em `DISTRIBUICAO/1.3.0/SHA256SUMS.txt`.

| Arquivo | SHA-256 |
|---|---|
| JH-Studio-v1.3.0-Windows-x64.zip | `a494e458ca1e35e043204b444abc5741506012b8892717343bc2f5158f7ccb02` |
| JH-Studio/JH-Studio.exe | `c75eb4993d9484b72c97450ad6ff51f69ccdf11ec5ac487c1f7520c937d0a90c` |
| manifesto_distribuicao.json | `8cfcd89fd400e906c266629607d68510570426b7836b86f8d91e11a396b52830` |
