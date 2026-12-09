# Pesquisa: fontes sobre animações de Minecraft

Escopo: levantamento de fontes e fatos para o agente que vai planejar e criar as animações. **Não é um plano de implementação.**
Pesquisa feita em 2026-12-09. Projeto alvo: mod NeoForge 1.21.1, modid `stealthcover`, animando o **jogador**.

> **Atualização:** o projeto migrou para a PAL depois desta pesquisa. No código dela, `torso` continua sendo só o tronco e `body` o jogador inteiro (o ponto aberto em 4.3).

Marcas de confiança:
- **[lida]**: página ou código aberto por um agente de leitura web (o conteúdo é um resumo dele; para detalhe crítico, reabrir a URL)
- **[snippet]**: só o trecho da busca
- **[projeto]**: conferido no código deste repositório
- **[inferência]**: conclusão nossa, não está escrita na fonte
- **[lacuna]**: não encontrado

---

## 1. Resumo para quem vai implementar

1. O projeto usa o **PlayerAnimator do KosmX** (`dev.kosmx.playerAnim`, versão `2.0.4+1.21.1`) **[projeto]**.
2. Essa biblioteca está **sem manutenção**; o README recomenda a PAL do ZigyTheBird, que suporta 1.21.1 **[lida]**. Migrar é uma decisão do dono do projeto (ver 4.3).
3. Os JSONs vão em `assets/stealthcover/player_animations/` (plural). A pasta singular ainda carrega, mas gera aviso **[lida, código]**.
4. O ID da animação é `namespace` + o campo `"name"` do JSON, **não o nome do arquivo** **[lida, código]**.
5. No formato Emotecraft, manter `"version": 3`: com versão menor, `torso` é convertido em `body` (o jogador inteiro) **[lida, código]**.
6. A biblioteca aceita dois formatos: Emotecraft (com chave `"emote"`) e GeckoLib (sem ela). Molang não é suportado **[lida]**.

---

## 2. Os sistemas de animação (não são intercambiáveis)

| Sistema | Como funciona | Serve para este mod? |
| :--- | :--- | :--- |
| Java vanilla | Animação em código Java; resource pack sozinho não troca modelo de entidade (exceto item frames) **[lida: minecraft.wiki/w/Model]** | Só como referência |
| PlayerAnimator (KosmX) | JSON tocado em camadas sobre o modelo do jogador | **Sim, é o atual** |
| PAL (ZigyTheBird) | Sucessor oficial do PlayerAnimator | Sim, se migrar |
| Emotecraft | Mod de emotes; define o formato JSON usado pelo PlayerAnimator | Formato e ferramentas |
| GeckoLib | Animação de entidades próprias (`GeoEntity`) | Não confirmado para jogador |
| Bedrock Edition | `.animation.json` + animation controllers + Molang | Só conceitos |

---

## 3. PlayerAnimator (KosmX), a biblioteca atual

Fontes **[lida]**:
- Repositório (branch 1.21, MIT): https://github.com/KosmX/minecraftPlayerAnimator
- README: https://raw.githubusercontent.com/KosmX/minecraftPlayerAnimator/1.21/README.md
- Wiki: https://github.com/KosmX/minecraftPlayerAnimator/wiki
- Tempo de animação: https://github.com/KosmX/minecraftPlayerAnimator/wiki/Animation-in-Minecraft
- Leitor de JSON: https://raw.githubusercontent.com/KosmX/minecraftPlayerAnimator/1.21/coreLib/src/main/java/dev/kosmx/playerAnim/core/data/gson/AnimationJson.java
- Dados e valores padrão: https://raw.githubusercontent.com/KosmX/minecraftPlayerAnimator/1.21/coreLib/src/main/java/dev/kosmx/playerAnim/core/data/KeyframeAnimation.java
- Carregamento de recursos: https://raw.githubusercontent.com/KosmX/minecraftPlayerAnimator/1.21/minecraft/common/src/main/java/dev/kosmx/playerAnim/minecraftApi/PlayerAnimationRegistry.java
- Exemplo Fabric (a página mostra o branch 1.19, API antiga): https://github.com/KosmX/fabricPlayerAnimatorExample
- Modrinth (Fabric, Forge, NeoForge, Quilt): https://modrinth.com/mod/playeranimator

### 3.1 Uso em código
- O README sugere `ModifierLayer` (aceita animação nula e faz fade) e `KeyframeAnimationPlayer` para tocar um `KeyframeAnimation`.
- O projeto registra a camada com `PlayerAnimationFactory.ANIMATION_DATA_FACTORY.registerFactory(...)`, prioridade 42, e troca com `replaceAnimationWithFade` **[projeto: `client/CoverAnimations.java`]**.
- Não "shadow" a biblioteca no mod (README).
- `bend` só funciona com a `bendy-lib` carregada (opcional).

### 3.2 Esqueleto
Seis partes: `head`, `torso`, `rightArm`, `leftArm`, `rightLeg`, `leftLeg`, mais `body`, que move o jogador inteiro. Aceita snake_case ou camelCase. Há também `rightItem` e `leftItem` no código. Modelo de Blockbench que use `body` para o tronco precisa renomear para `torso`.

Valores padrão (x, y, z) no leitor **[lida, código]**:

| Parte | x | y | z |
| :--- | ---: | ---: | ---: |
| head, torso, body, itens | 0 | 0 | 0 |
| rightArm | -5 | 2 | 0 |
| leftArm | 5 | 2 | 0 |
| rightLeg | -1.9 | 12 | 0.1 |
| leftLeg | 1.9 | 12 | 0.1 |

**[inferência]** x/y/z de braços e pernas são posições absolutas, não deslocamentos: escrever `"x": 0` num braço o move para o centro. Testar antes de usar translação.
A doc de migração da PAL diz que as posições de `body` no PlayerAnimator são em blocos, e na PAL em pixels.

### 3.3 Formato Emotecraft como o leitor realmente interpreta **[lida, código]**

| Campo | Comportamento |
| :--- | :--- |
| `version` | 1 se ausente; aceita até 3; acima disso é erro |
| `emote` | Se faltar, o arquivo é lido como GeckoLib |
| `beginTick` | Padrão 0 |
| `endTick` | Obrigatório, > 0 |
| `stopTick` | Se ausente ou `<= endTick`, vira `endTick + 3` |
| `isLoop` + `returnTick` | Só valem **se os dois existirem**; `0 <= returnTick <= endTick` |
| `degrees` | Padrão **true**; vale para rotações, `bend` e `axis`; posições não são escaladas |
| `moves[].tick` | Obrigatório (20 ticks = 1 s) |
| `moves[].easing` | Padrão `linear`; nomes do https://easings.net mais `constant`; sem diferenciar maiúsculas |
| `moves[].turn` | Soma voltas completas aos ângulos não nulos |
| Eixos por parte | `x y z pitch yaw roll bend axis` (cabeça não dobra) |

Regra de versão, código literal: `if(version < 3 && name.equals("torso"))name = "body";`

Exemplo real do projeto: `src/main/resources/assets/stealthcover/player_animations/cover_peek.json` (`version` 3, `degrees`, loop com `returnTick` 0, easing `inOutSine`).

### 3.4 Linha do tempo
Os pontos são `begin`, `end` e `stop`. Peso 0 desliga a animação e 1 sobrescreve totalmente a pose vanilla. O `end` deve ficar no último keyframe (wiki, 2023).

### 3.5 Versões posteriores
A 1.21.3 mudou a API (`PartKey` no lugar de String em `get3DTransform`). **Não se aplica ao 1.21.1**: https://github.com/KosmX/minecraftPlayerAnimator/wiki/1.21.3-notable-changes

---

## 4. PAL (ZigyTheBird), o sucessor

Fontes **[lida]**:
- https://docs.zigythebird.com/pal/intro
- Dependência: https://docs.zigythebird.com/pal/gettingstarted/how_to_add_lib_to_mod
- Tocar animações: https://docs.zigythebird.com/pal/gettingstarted/how_to_play_animations
- Bones: https://docs.zigythebird.com/pal/features/bones
- Migração: https://docs.zigythebird.com/pal/gettingstarted/how_to_port_from_player_animator
- Código (MIT): https://github.com/ZigyTheBird/PlayerAnimationLibrary
- Modrinth: https://modrinth.com/mod/player-animation-library

### 4.1 Fatos
- NeoForge 1.21.1: versão `1.1.6+mc.1.21.1`, marcada como suportada.
- Dependência: `com.zigythebird.playeranim:PlayerAnimationLibNeo`, repositório `https://repo.redlance.org/public`. Não usar Jar-in-Jar.
- Pasta: `assets/<namespace>/player_animations/`.
- Diz carregar todas as animações no formato PlayerAnimator.
- Unidades: posição em pixels, rotação e `bend` em graus nos arquivos; nomes em snake_case.
- Permite pivôs e bones customizados (seções `model` e `parents`), por exemplo um quadril que gira tudo menos as pernas.

### 4.2 Pivôs documentados (pixels; frente é -Z, direita +X, cima +Y)
| Bone | Pivô |
| :--- | :--- |
| head, torso | 0, 24, 0 |
| body (jogador inteiro) | 0, 12, 0 |
| right_arm / left_arm | ±5, 22, 0 (direito +5) |
| right_leg / left_leg | ±2, 12, 0 (direito +2) |
| right_item / left_item | ±6, 12, -2 |
| cape, elytra | 0, 24, 2 |

Servem também como referência das proporções do rig do jogador.

### 4.3 Custo de migrar
- `KeyframeAnimationPlayer`, `AnimationLayer`, `ModifierLayer` viram `PlayerAnimationController`; `KeyframeAnimation` vira `Animation`. Reescreve `client/CoverAnimations.java`.
- Mudam convenções de eixo: Y de posição negado em todos os bones exceto `body`; rotação X e Y negada em `body`; capa e itens têm regras próprias.
- A página de bones afirma que o antigo `torso` vira `body`, mas a página de migração não menciona `torso`. **Conferir no código da PAL antes de migrar.**

---

## 5. Emotecraft: formato e ferramentas de autoria

Fontes **[lida]**:
- Especificação (wiki, 2021, pode estar datada; diz versão 2, o código aceita 3): https://github.com/KosmX/emotes/wiki/Emote.json
- Funções avançadas e JSON: https://kosmx.gitbook.io/emotecraft/tutorial/section-5-advanced-functions-and-json
- Criador em Blender: https://kosmx.gitbook.io/emotecraft/tutorial/section-3-the-blender-emote-creator
- Salvar o emote: https://kosmx.gitbook.io/emotecraft/tutorial/section-4-saving-the-emote..md
- Rigs e README: https://github.com/KosmX/emotes/tree/dev/blender
- Índice de tutoriais: https://kosmx.gitbook.io/emotecraft

Outras **[snippet]**:
- Guias Blender/Blockbench: https://docs.zigythebird.com/emotecraft/creatingemotes/
- Addon Blender de terceiro: https://github.com/bigguy345/Blender-Minecraft-Animation
- Editor em jogo EmoteStudio: https://www.modpackindex.com/mod/236592/emotestudio

### 5.1 Blockbench
- Rig `.bbmodel` em `blender/model_item.bbmodel` (branch `dev`); precisa do plugin GeckoLib; modelos `_bend` permitem dobrar.
- O próprio README avisa: suporte Blockbench "não é muito bom" em MC < 1.21.7, e o visual do `bend` no editor difere do jogo.

### 5.2 Blender
- Scripts exportam `emote.json` ao lado do `.blend`; 20 keyframes por segundo; não renomear as partes; rotação "XZY Euler"; Bezier não é suportado (sai como Quad).
- Versão conflitante: o tutorial pede 2.83 LTS; o README diz que o `emote_creator.blend` atual é para 5.2+ com a PAL mais recente.

---

## 6. Blockbench em geral

- Formatos: https://www.blockbench.net/wiki/blockbench/formats **[lida]**. Modded Entity exporta `.java` e não tem Molang; GeckoLib Model tem Molang e keyframes de som e partícula.
- Guia de animação (formato Bedrock): https://www.blockbench.net/wiki/guides/bedrock-modeling **[lida]**. Aba Animate, escolher bone, mover o cursor da timeline, "+" em Rotation. Bones em snake_case, um bone raiz, `P` para o pivô. `blend_transition` evita parada brusca.
- Expressões e graph editor: https://www.blockbench.net/wiki/guides/animation-expressions **[lida]**. Senoides para respiração e caminhada; expressões não funcionam bem em keyframes smooth/bézier.
- Quickstart (exportação para Minecraft): https://www.blockbench.net/quickstart **[não aberta]**
- Plugins oficiais: https://github.com/JannisX11/blockbench-plugins **[snippet]**

Outras ferramentas **[snippet]**:
- Export com `bend` para PAL (addon de terceiro): https://www.curseforge.com/minecraft/mc-mods/player-animation-library-more-rotation e o plugin https://github.com/kltyton/Pal-bend-player-tools **[lida a página do addon]**. Menu "PAL: Export Player Animation". É para PAL, não para o KosmX.
- Custom Player Animations: https://modrinth.com/mod/EhthJpjM
- EntityModelJson: https://github.com/SizableShrimp/EntityModelJson
- Animated Java (vanilla, sem mod): https://github.com/xaanndeer/animated-java
- bmaMC: https://github.com/GodaOo/bmaMC

---

## 7. Bedrock e vanilla (referência)

Documentação oficial Microsoft/Mojang **[snippet]**:
- https://learn.microsoft.com/en-us/minecraft/creator/documents/animations/animationsoverview
- https://learn.microsoft.com/en-us/minecraft/creator/documents/animations/animationcontroller
- https://learn.microsoft.com/en-us/minecraft/creator/documents/entitymodelingandanimation
- https://mojang.github.io/bedrock-samples/Animations.html

Conceito útil: animações guardam keyframes; um controlador (máquina de estados) decide quando tocar e como misturar. É o papel que `CoverAnimations` faz no projeto.

Vanilla Java **[lida]**:
- Skins: https://minecraft.wiki/w/Skin (64x64, camada interna e externa; modelo slim tem braços mais finos)
- Modelos JSON de bloco/item: https://minecraft.wiki/w/Model

GeckoLib **[lida]**: https://github.com/bernie-g/geckolib/wiki (MIT, entidades próprias; nada nas páginas lidas confirma uso no jogador).

---

## 8. Técnica de animação

Sem fonte específica de Minecraft sobre agachar ou cobertura **[lacuna]**. Material geral **[snippet]**:
- Antecipação (12 princípios): https://www.animationmentor.com/blog/anticipation-the-12-basic-principles-of-animation/
- Ciclo de andar furtivo: https://www.animationmentor.com/blog/tutorial-animating-sneak-walk-cycle-with-personality/
- Animação ligada ao agachar (Figura, outro mod): https://docs.figuramc.org/tutorials/Animations

---

## 9. Comunidade

Fraca cobertura. Só apareceram fóruns do MCreator sobre outro plugin (problemas de loop, cancelamento e erro de mixin por versão): https://mcreator.net/plugin/91396/player-animator-forge-1192 **[snippet]**. Não foram encontradas discussões do Reddit ou Discord indexadas.

---

## 10. Lacunas e fontes que falharam

- API de modificadores do KosmX (mirror, speed, primeira pessoa): o README não lista. Ver o testmod no branch `dev` do repositório.
- Modelo do jogador vanilla em detalhe: https://minecraft.wiki/w/Player/Model deu 403.
- `LayerDefinition`/`setupAnim`: https://docs.neoforged.net/docs/1.21.1/entities/renderer deu 404.
- https://mcreator.net/wiki/entity-model-animations deu 404 na leitura.
- `AnimationDefinition` vanilla 1.21: nenhuma fonte.
- Tipos de interpolação do Blockbench: não descritos nas páginas lidas.
- Tutoriais em vídeo ou em português: não pesquisados a fundo.
- Páginas da PAL não lidas: `features/modifiers`, `features/custom_models`, `molang`.

## 11. Correções em relação à versão anterior deste documento
- A PAL usa `player_animations` (plural). A afirmação de que usava o singular veio de uma wiki antiga (ZigysPlayerAnimatorAPI).
- "Não mantido" foi confirmado no README do KosmX, e a PAL recomendada é a do ZigyTheBird.
