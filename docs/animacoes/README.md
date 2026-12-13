# Animações do `stealthcover`

Como criar e revisar as animações do jogador no Blockbench, com o Claude controlando o editor por MCP.

## 1. Ferramentas e versões

| Ferramenta | Versão | De onde vem |
| :--- | :--- | :--- |
| Blockbench | 5.1.6 | `nixos-unstable`, declarado em `~/nixos-config/home/dev.nix` |
| Plugin MCP Server (`jasonjgardner/blockbench-mcp-plugin`) | v1.10.1 | arquivo local `~/.local/share/blockbench-plugins/mcp.js` |
| Plugin PAL Bend Player Tools (kltyton) | 0.4.0 | loja de plugins do Blockbench |

sha256 do `mcp.js`: `caf94540e50257eaeb5aa51ab4b34b56aa6ac258a0f8c0bee2025c2cf18d5db9`

- O MCP é carregado de arquivo para **não se atualizar sozinho**. O PAL Bend vem da loja e pode se atualizar.
- Permissões concedidas ao MCP ("Always allow"): acesso ao processo do Blockbench e acesso à rede.
- O GeckoLib não está instalado; até aqui nada pediu.
- O 5.2.2 já existe no `nixos-unstable`, mas o `flake.lock` atual entrega o 5.1.6. Ele sobe junto
  com a próxima atualização do `nixpkgs-unstable` (que também atualiza o Hyprland e o Quickshell).

## 2. Como abrir

1. Abra o Blockbench.
2. **Arquivo > Abrir modelo** e escolha `docs/animacoes/stealthcover_player.bbmodel`.

O servidor MCP sobe junto, em `http://localhost:3000/bb-mcp` (só `127.0.0.1` e `::1`).
Blockbench fechado = MCP desconectado; isso não é erro. Depois de abrir, rode `/mcp` no Claude Code
se o servidor `blockbench` não estiver conectado.

O **`risky_eval` fica desligado** (Arquivo > Preferências > Configurações > "Enable risky_eval").
Ele executa JavaScript arbitrário.

A lista de ferramentas do MCP muda conforme o projeto aberto e o modo (Editar, Pintar, Animar).

## 3. Fluxo de uma animação

A fonte das animações é o `stealthcover_player.bbmodel`: as dez estão salvas nele.

1. Aba **Animar**: edite os keyframes. O nome da animação é o id (por exemplo `cover_idle`).
2. **PAL: Export Player Animation** (ou tecla `F` e busque "Export Player"), com
   "Export Type" = **Animations JSON** e "Animation Scope" = **All Animations**. Salve fora do mod.
3. Divida o export em um arquivo por animação:
   `python3 docs/animacoes/dividir_export.py <export.json>`
4. Revise o diff. No jogo: `./gradlew processResources` (dentro do `nix-shell`) e depois F3+T.

Para importar: **PAL: Import Player Animation**.

No seletor de arquivo, Enter não confirma (clique em "Salvar") e a extensão é acrescentada ao
nome digitado (`nome.json.json`).

### O formato (PAL JSON, testado com o PAL Bend 0.4.0)

Os valores saem como no editor, com **rotação X e Y e posição X invertidas**. Tempos em segundos,
`"loop": true`, rotação em graus, posição em pixels. O easing por keyframe não foi testado: as
animações usam keyframes lineares próximos uns dos outros.

## 4. Convenções

- 20 ticks = 1 s.
- Eixos no editor: +X é a direita do jogador, +Y para cima, -Z para a frente. Rotação X **negativa**
  inclina o tronco para a frente; X **positiva** leva braço ou perna para a frente; Z positiva leva a
  ponta do membro para +X.
- `torso` é só o tronco; `body` moveria o jogador inteiro e o rig não o tem.
- **As partes são independentes.** Cabeça, braços e pernas não acompanham o tronco: ao inclinar ou
  abaixar o tronco, dê posição a todas as partes para o corpo não se separar.
- **Não ponha keyframe de rotação na cabeça**: sem ele, ela segue a câmera. Eixo sem keyframe fica
  com o valor vanilla.
- Os `*_bend` não aparecem no jogo (a PAL pura não dobra os membros): não os use.
- **Pernas com joelho** (todas as animações): a perna nunca é posta à mão. `rig.stand(quadro, pés)` recebe onde cada pé pisa (x, altura da sola, z) e resolve quadril, joelho e tornozelo (`rig.plant`): o topo fica preso ao quadril, o joelho só dobra para a frente (0 a 120°), o pé fica reto até a canela inclinar 40° (o que um tornozelo dobra) e dali o calcanhar sobe. O pé que muda de lugar sai do chão, um de cada vez (`footstep`).
- **Originais de perna reta:** as animações feitas à mão (agachado, passos, espiada, corrida, deslize) ficam em `base/`, como foram aprovadas. `gerar_pernas.py` lê delas tronco, braços e cabeça e refaz as pernas. Editou uma delas no Blockbench? Exporte para `base/`.
- **Ordem dos geradores:** `gerar_pernas.py`, `gerar_mira.py`, `gerar_parede.py`, `gerar_transicoes.py` (cada um lê o que o anterior escreveu; `--bbmodel` atualiza também o `.bbmodel`), depois `verificar_poses.py`.
- **Andar agachado**: passos curtos e alternados, o pé que avança sai do chão, o quadril sobe um
  pouco no apoio. O ciclo tem 12 ticks, acertado para os 0,09 bloco/tick do jogo (sem patinar).
  São seis passos: frente, trás e quatro diagonais/laterais (`cover_walk*`, `cover_strafe*`).
- **Espiar** (`cover_peek`): mesmas pernas do parado; o tronco sobe e endireita (~11° em vez de 20°),
  avança um pouco para o muro e a cabeça se estica para a frente, até os olhos passarem de um muro de
  1 bloco. A subida e a descida são o fade de 6 ticks entre as duas poses.
- **Mira por cima do muro** (`cover_aim_idle` e os seis passos `cover_aim_walk`, `_walk_back`, `_strafe_left`, `_strafe_right`, `_strafe_back_left`, `_strafe_back_right`; `_lh` = arco na mão esquerda): o peek aprovado com o corpo **inteiro** 3 px mais alto (só subir os braços descolava o ombro do tronco) e os braços estendidos à frente. Andando, usa as pernas dos passos de cobertura na metade da velocidade (o jogador anda mais devagar mirando) com tronco, cabeça e braços firmes. São geradas por `gerar_mira.py` (`--bbmodel` grava também no `.bbmodel`); a inclinação da cabeça é somada aos braços pelo código, não pelo JSON. No viewport do Blockbench o bloco alto à frente dos braços é o item na mão, não o tronco.
- **Arco puxado em cobertura** (sem arquivo próprio): em `IN_COVER` atrás de um muro de 1 bloco sem espaço para se levantar, segurar o botão direito com uma `ProjectileWeaponItem` mantém a animação de cobertura (arco para baixo, como no idle) e só o braço da corda se move: um `AdjustmentModifier` em `CoverAnimations` soma `DRAW_DELTA_COVER` (cruza na frente do peito) conforme `getTicksUsingItem()/DRAW_TICKS` e relaxa em 3 ticks ao soltar. Onde dá para espiar, o mesmo botão sobe para a pose `cover_aim_*` aprovada, sem alteração (o delta passa a `DRAW_DELTA_AIM`, zero: o braço da corda cruzado ficava dentro do pescoço). Os braços são retos (a PAL não dobra membros).
- **Cobertura alta, de perfil** (`cover_wall_idle_left|right`, `cover_wall_walk_left|right`): em muro que esconde o corpo todo (`lowCover` falso, ≥1,27 bloco) o corpo fica de lado, as costas viradas ~75° para o muro (`CoverBodyLock`). O sufixo é o lado de quem está de costas para o muro (`_right` = muro à direita do corpo, braço direito junto à parede). Parado: quadril 2 px mais baixo, tronco inclinado 4° para longe da parede, peso numa perna à frente (−14°) e outra atrás (10°), braço da parede quase colado (−2°) e braço livre solto (−8°, −4° para fora), cabeça de perfil olhando ao longo do muro; respira em 2 s. Andando: ciclo de 12 ticks com o corpo virado 15° para a direção do passo, pé de apoio escorregando para trás na velocidade do deslocamento (0,09 bloco/tick) e também de lado (`LATERAL`), levantando 1,2 px, braço da parede balançando metade (12°). As anatomias (ombro preso ao tronco, braço no máximo 25° para trás e 15° para dentro fora da mira, inclinação lateral até 12°) são checadas por `verificar_poses.py` (penetração no muro, ombro, vão do quadril e do pescoço, pés no chão, escorregão, loop). São geradas por `gerar_parede.py` (`--bbmodel` grava também no `.bbmodel` e apaga as poses antigas `cover_wall_idle`/`cover_wall_strafe_*`); todos os números ficam no topo do script.
- **Cobertura de 1 bloco, de perfil** (`cover_low_idle_left|right`, `cover_low_walk_left|right`): o agachado aprovado (`cover_idle`, `cover_walk`) com o corpo travado de lado, como na alta: olha para o último lado em que andou e não segue o mouse. Tronco, cabeça e braços são os aprovados, só afastados 3,2 px do muro (`LOW_AWAY`) e com o braço da parede recolhido (`LOW_WALL_ARM_Z`); sem isso ele entrava nos tijolos. Parado não é uma estátua de perfil: o peito abre ~7° para longe do muro, o tronco pende 2° para ele, os dois oscilam em 4 s por cima da respiração (`LOW_TWIST`, `LOW_ROLL`) e a cabeça encolhe entre os ombros (`LOW_HEAD_TUCK`); para onde ela olha é do código (`CoverBodyLock`, `LOW_HEAD_*`: 66° em vez de 90°, 13° para baixo, vagando devagar). Andando, as pernas são refeitas no mesmo estilo para o pé de apoio acompanhar o chão (patinava 0,23 no `cover_walk`; agora 0,03). Geradas por `gerar_parede.py` a partir dos JSONs aprovados. `cover_idle` e os passos soltos ficam só para o arco puxado onde não dá para espiar.
- **Arco puxado de pé, muro de 2 blocos** (`cover_draw_idle_[lh_]<lado>`, `cover_draw_walk_[lh_]<lado>`; `lh` = arco na mão esquerda): onde não há como espiar, ele não agacha mais: continua de perfil, com o arco baixo e a flecha apontando para o chão. No arco do jogo a flecha corre ao longo do antebraço que o segura e a corda puxada fica perto do peito; a mão é posta NA corda em todos os quadros por cinemática inversa (`rig.reach`: ombro, cotovelo e mão). O gesto: os dois braços descem juntos à frente, com o tronco e o ombro da corda atrás da mão (`DRAW_REACH`, `DRAW_NOCK`); o tronco abre e endireita, o cotovelo recua e a mão sobe com a corda até o peito (`DRAW_OPEN`, `DRAW_FULL`, `DRAW_ELBOW`), nunca por dentro dele (`DRAW_CHEST`). Parado, respira curto e a mão treme; andando, só as pernas mudam. `cover_trans_draw_*` (16 ticks, junto com o arco do jogo) e `cover_trans_undraw_*` (9: a mão larga a corda e ainda recua, depois os braços baixam) fazem a ida e a volta.
- **Cotovelo e joelho:** o canal `bend` (graus, `[x, 0, 0]`, com o sinal da rotação X) dobra o braço 4 px abaixo do pivô do ombro (negativo = antebraço para a frente) e a perna 6 px abaixo do quadril (positivo = canela para trás). No `.bbmodel` é a rotação X do grupo `<membro>_bend`. No jogo, quem desenha é `client/LimbBend`: fecha a junta, arredonda a ponta dela e acrescenta o tornozelo; calça, manga e armadura dobram junto. O Blockbench não tem nada disso: lá a junta aparece aberta e o pé inclina com a canela.
- **Mira pela quina** (`cover_corner_aim_outleft|outright`, `_lh` = arco na mão esquerda): `outleft` é o lado visto olhando para fora do muro (inverso do sufixo das poses de perfil). Com o arco na mão de dentro (caso crítico: destro saindo pela esquerda) o braço cruza a quina sem entrar no muro (folga −0,05 px). Corpo 2 px mais baixo, deslocado 3,5 px e inclinado 10° para fora, 3° de inclinação extra do tronco, pernas sob o quadril deslocado (`LEG_FOLLOW`: o topo de cada uma fica a ≤3 px do centro do tronco e os pés a ≤6 px um do outro; antes o pé de dentro ficava a 5 px do tronco e os pés a 7,4 px, e as pernas pareciam soltas; `OUTER_LEG` e `INNER_LEG` no script), braços esticados à frente (`BOW_ARM`/`STRING_ARM` de `gerar_mira.py`); o código soma a inclinação da cabeça aos braços. O corpo segue exatamente a direção do olhar (`CoverBodyLock`), então flecha e arco apontam para o mesmo lugar. Limite conhecido: olhando 30° para dentro do lado do muro, o braço de dentro entra no muro (`--olhar -30` reprova: 3,5 px destro, 1,2 px canhoto); olhar para fora (`--olhar 30`, `55`) passa.
- **Entrar em cobertura:** correndo toca `cover_enter_slide`; sem correr, `cover_dash` (a do G).
- **Entrar em cobertura:** o tipo da barricada (`lowCover`, já sincronizado na entrada) escolhe a animação. De 1 bloco: correndo `cover_enter_slide`, sem correr `cover_dash` (as aprovadas, deslize e mergulho). De 2 blocos: correndo `cover_enter_wall_slide` (freia de pé, tronco um pouco para trás, uma perna firme à frente, braços abertos) e andando `cover_enter_wall_dash` (corrida curta de 8 ticks, tronco a 24°, passos largos). Ambas são geradas por `gerar_transicoes.py`.
- **Transições** (`cover_trans_*`, uma passada, sem laço; geradas por `gerar_transicoes.py`): cada uma mistura a pose de origem com a de destino em `s` de 0 a 1, com curva de ritmo própria que passa um pouco do destino e volta (o peso assenta), e os braços giram 1,5 tick atrasados em relação ao tronco (só a rotação atrasa; a posição acompanha o tronco, o ombro não descola). A altura de cada perna é refeita por quadro para os pés ficarem no chão. O jogo toca a transição e, ao fim, a animação de destino com um fade de 3 ticks: `land_low_slide|dash_<lado>` e `land_wall_slide|dash_<lado>` (chegada; 7 ticks), `wall_to_crouch_<lado>` (muro que passa de 2 blocos a 1: agacha, 8 ticks) e `crouch_to_wall_<lado>` (o contrário: levanta, 8 ticks), `corner_out_<saida>[_lh]` e `corner_in_<saida>[_lh]` (do perfil à mira pela quina e a volta, 6 ticks), `aim_rise_<lado>[_lh]` e `aim_drop_<lado>[_lh]` (levantar para atirar por cima do muro de 1 bloco, 12 ticks, e baixar, 10), `exit_low_<lado>` e `exit_wall_<lado>` (sair da cobertura, 8 ticks, seguidos de 4 ticks até a pose normal). Os ticks de cada uma estão em `CoverAnimations` (`LAND_TICKS`, `DROP_TICKS`...) e nas curvas de `CURVES` do script: mudando um, mude o outro. Levantar para atirar não é mistura simples: tem coreografia (`RISE`, `DROP_AIM`), com um tempo para cada parte: o corpo encolhe, empurra inclinado para a frente e sobe, cada pé dá um passo enquanto o corpo gira, o arco vem de baixo e a mão da corda chega por último, já na pose `cover_aim_idle`; na volta o arco baixa primeiro. `verificar_poses.py` também as confere (ombro, quadril, pescoço, pé no chão, `pe corre` = velocidade do pé de apoio ≤3 px/tick, 4,5 nas chegadas).
- Alturas atuais do topo da cabeça (em pé = 32 px): parado e andando ~22, slide ~22, dash 24–26,
  peek ~26. A hitbox em cobertura tem 16 px, então a cabeça aparece acima de um muro de 1 bloco.
- O template não passa a rotação do torso para a cabeça e os braços (ver "Link Parts" no plugin).
- O projeto base é criado em **Arquivo > Novo > PAL Bend Player Animation** (não a variante
  DragonCore). Ao salvar, o seletor pode acrescentar `.geo` ao nome; confira o arquivo gravado.

## 5. Prints para revisão

- Pelo MCP: posicione a linha do tempo e mova a câmera (lado, frente, 3/4). O print da janela
  inteira sai desatualizado quando o Blockbench está num workspace que não está visível.
- No jogo: F5 e um print da janela. `/stealthcover state <estado>` mantém uma pose parada.

## Referências

Emotes de terceiros para estudo, fora do git: ver [referencias/FONTES.md](referencias/FONTES.md).
