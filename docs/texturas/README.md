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

Estão em [`arte/DIRECAO.md`](../../arte/DIRECAO.md) (normativas, com ID por regra) e são aplicadas pelo kit em
`tools/arte-kit/` (`python3 -B tools/arte-kit/arte.py verificar --tudo`). Textura nova nasce de uma ficha em
`arte/fichas/` e só chega a esta pasta por `arte.py promover`; o ciclo está na skill `stealthcover-textures` e o plano
em [`docs/arte/PLANO.md`](../arte/PLANO.md). Exigências práticas do Minecraft que o kit também confere (P01):

- Formato PNG.
- Nome do arquivo em minúsculas, sem espaços nem `:`.

## Inventário

Cada textura nova ganha uma linha aqui. `python3 docs/texturas/verificar.py` (atalho para a regra C04 do kit) confere se o inventário bate com os
arquivos da pasta (falha se existir PNG sem linha, ou linha sem PNG).

| Arquivo (dentro de `textures/`) | Tamanho | Usada em | Como é gerada |
| :--- | :--- | :--- | :--- |
| `gui/key_v.png` | 12×12 | client/CoverIndicator: tecla acima da cobertura | ficha `arte/fichas/gui/key_v.toml` |
| `gui/key_blank.png` | 12×12 | client/CoverIndicator: tecla acima da cobertura (variante em branco; o jogo escreve o nome da tecla por cima) | ficha `arte/fichas/gui/key_blank.toml` |
| `gui/stealth_arrow_dir00..15.png` | 20×20 | client/SuspicionHud: seta de inimigo no anel, 16 direções (dardo) | ficha `arte/fichas/gui/stealth_arrow.toml` |
| `gui/stealth_arrow_alerta1_dir00..15.png` | 20×20 | client/SuspicionHud: seta de inimigo no anel, 16 direções (dardo) | ficha `arte/fichas/gui/stealth_arrow.toml` |
| `gui/stealth_arrow_alerta2_dir00..15.png` | 20×20 | client/SuspicionHud: seta de inimigo no anel, 16 direções (dardo) | ficha `arte/fichas/gui/stealth_arrow.toml` |
| `gui/stealth_arrow_alerta3_dir00..15.png` | 20×20 | client/SuspicionHud: seta de inimigo no anel, 16 direções (dardo) | ficha `arte/fichas/gui/stealth_arrow.toml` |
| `gui/stealth_arrow_alerta4_dir00..15.png` | 20×20 | client/SuspicionHud: seta de inimigo no anel, 16 direções (dardo) | ficha `arte/fichas/gui/stealth_arrow.toml` |
| `gui/stealth_arrow_spotted_dir00..15.png` | 20×20 | client/SuspicionHud: seta de inimigo no anel, 16 direções (dardo) | ficha `arte/fichas/gui/stealth_arrow.toml` |
| `gui/stealth_ring_small.png` | 118×118 | client/SuspicionHud: anel em volta da mira, trilho das setas de inimigo; tamanho para telas de GUI baixas (escala 4 em 1080p) | ficha `arte/fichas/gui/stealth_ring_small.toml` |
| `gui/stealth_ring_medium.png` | 162×162 | client/SuspicionHud: anel em volta da mira, trilho das setas de inimigo; tamanho para telas de GUI médias (escala 3 em 1080p) | ficha `arte/fichas/gui/stealth_ring_medium.toml` |
| `gui/stealth_ring_large.png` | 230×230 | client/SuspicionHud: anel em volta da mira, trilho das setas de inimigo; tamanho para telas de GUI altas (escala 2 em 1080p) | ficha `arte/fichas/gui/stealth_ring_large.toml` |

Texturas geradas por script são **reescritas** pelo script: para repaginar uma, altere o script (as cores e o
desenho estão nele) ou substitua o PNG e atualize a coluna "Como é gerada" daqui.

## Fora desta pasta (não são de runtime)

- `docs/animacoes/stealthcover_player.bbmodel` embute `player_model.geo.png` (16×16), uma textura de referência só para
  animar no Blockbench. Não vai no jar e não aparece no jogo.
