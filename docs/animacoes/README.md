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
- **Agachamento sem joelhos** (parado e andando): pernas retas e quase verticais, um pouco à frente;
  tronco, cabeça e braços descem e vão para trás delas, com o tronco ~20° inclinado para a frente. O
  topo das pernas passa a ser lido como os joelhos. Não abra as pernas em espacate (reprovado).
  Medidas aprovadas para teste: topo das pernas 5 px à frente do centro, inclinação de 18°. Mais
  para trás os joelhos colam no peito; mais para a frente abre uma fresta no quadril.
- **Andar agachado**: passos curtos e alternados, o pé que avança sai do chão, o quadril sobe um
  pouco no apoio. O ciclo tem 12 ticks, acertado para os 0,09 bloco/tick do jogo (sem patinar).
  São seis passos: frente, trás e quatro diagonais/laterais (`cover_walk*`, `cover_strafe*`).
- **Espiar** (`cover_peek`): mesmas pernas do parado; o tronco sobe e endireita (~11° em vez de 20°),
  avança um pouco para o muro e a cabeça se estica para a frente, até os olhos passarem de um muro de
  1 bloco. A subida e a descida são o fade de 6 ticks entre as duas poses.
- **Mira por cima do muro** (`cover_aim_idle` e os seis passos `cover_aim_walk`, `_walk_back`, `_strafe_left`, `_strafe_right`, `_strafe_back_left`, `_strafe_back_right`; `_lh` = arco na mão esquerda): o peek aprovado com o corpo **inteiro** 3 px mais alto (só subir os braços descolava o ombro do tronco) e os braços estendidos à frente. Andando, usa as pernas dos passos de cobertura na metade da velocidade (o jogador anda mais devagar mirando) com tronco, cabeça e braços firmes. São geradas por `gerar_mira.py` (`--bbmodel` grava também no `.bbmodel`); a inclinação da cabeça é somada aos braços pelo código, não pelo JSON. No viewport do Blockbench o bloco alto à frente dos braços é o item na mão, não o tronco.
- **Arco puxado em cobertura** (sem arquivo próprio): em `IN_COVER`, segurar o botão direito com uma `ProjectileWeaponItem` mantém a animação de cobertura (arco para baixo, como no idle) e só o braço da corda se move: um `AdjustmentModifier` em `CoverAnimations` soma `DRAW_DELTA_COVER` (cruza na frente do peito) conforme `getTicksUsingItem()/DRAW_TICKS` e relaxa em 3 ticks ao soltar. Com R durante a puxada, sobe para a pose `cover_aim_*` aprovada, sem alteração (o delta passa a `DRAW_DELTA_AIM`, zero: o braço da corda cruzado ficava dentro do pescoço). Os braços são retos (a PAL não dobra membros).
- **Entrar em cobertura:** correndo toca `cover_enter_slide`; sem correr, `cover_dash` (a do G).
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
