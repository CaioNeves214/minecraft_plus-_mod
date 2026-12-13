# Texturas e sprites do mod

**Todas** as texturas e sprites do mod ficam em uma única pasta:

```
src/main/resources/assets/stealthcover/textures/
```

É o único lugar de onde o Minecraft carrega texturas (`assets/<modid>/textures/`), então é também a pasta que um
revisor (humano ou agente) precisa olhar. Não mover, não duplicar e não usar symlink (o disco do projeto é NTFS).
Nenhuma textura fica solta em outra pasta do repositório. As exceções, que **não** são de runtime, estão no fim.

## Subpastas (por categoria)

| Pasta | O que vai nela |
| :--- | :--- |
| `gui/` | Ícones e sprites da interface (HUD, indicadores, teclas). |
| `item/` | Texturas de itens (ainda vazia). |
| `block/` | Texturas de blocos (ainda vazia). |
| `entity/` | Texturas de entidades e skins (ainda vazia). |
| `particle/` | Partículas (ainda vazia). |

Crie a subpasta só quando houver a primeira textura dela.

## Regras artísticas

**Ainda não definidas.** O projeto está na fase de MVP: as texturas atuais são provisórias, feitas só para o
mecanismo funcionar. As especificações e regras artísticas (estilo, paleta, tamanhos, etc.) serão definidas depois, e
um agente de IA revisará e repaginará todas as texturas desta pasta com base nelas. Até lá, não há norma de estilo a
seguir; só estas exigências práticas do Minecraft:

- Formato PNG.
- Nome do arquivo em minúsculas, sem espaços nem `:` (o Minecraft exige para os identificadores de recurso).

## Inventário

Cada textura nova ganha uma linha aqui. `python3 docs/texturas/verificar.py` confere se o inventário bate com os
arquivos da pasta (falha se existir PNG sem linha, ou linha sem PNG).

| Arquivo (dentro de `textures/`) | Tamanho | Usada em | Como é gerada |
| :--- | :--- | :--- | :--- |
| `gui/key_v.png` | 16×16 | `client/CoverIndicator`: tecla V acima da cobertura | `docs/texturas/gerar_tecla.py` |
| `gui/key_blank.png` | 16×16 | `client/CoverIndicator`: tecla em branco quando a tecla de cobertura foi trocada (o jogo escreve o nome por cima) | `docs/texturas/gerar_tecla.py` |
| `gui/stealth_arrow_calm.png` | 32×32 | `client/SuspicionHud`: seta branca (mob perto, não percebeu) | `docs/texturas/gerar_indicador.py` |
| `gui/stealth_arrow_alert.png` | 32×32 | `client/SuspicionHud`: mesma seta, amarela (desconfiando); enche a branca da base à ponta | `docs/texturas/gerar_indicador.py` |
| `gui/stealth_arrow_spotted.png` | 32×32 | `client/SuspicionHud`: mesma seta, vermelha (viu o jogador) | `docs/texturas/gerar_indicador.py` |
| `gui/stealth_ring.png` | 128×128 | `client/SuspicionHud`: anel fino em volta da mira, onde as setas ficam | `docs/texturas/gerar_indicador.py` |

Texturas geradas por script são **reescritas** pelo script: para repaginar uma, altere o script (as cores e o
desenho estão nele) ou substitua o PNG e atualize a coluna "Como é gerada" daqui.

## Fora desta pasta (não são de runtime)

- `docs/animacoes/stealthcover_player.bbmodel` embute `player_model.geo.png` (16×16), uma textura de referência só para
  animar no Blockbench. Não vai no jar e não aparece no jogo.
