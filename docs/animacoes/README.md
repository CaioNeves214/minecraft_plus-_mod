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

1. Aba **Animar**: crie a animação com o mesmo nome do id (por exemplo `cover_idle`) e ponha os
   keyframes nos bones.
2. Exporte pelo PAL Bend Player Tools como **Emote JSON** para
   `src/main/resources/assets/stealthcover/player_animations/<nome>.json`.
3. Confira que o JSON tem `"version": 3`, a chave `"emote"` e `"name"` igual ao id.
4. **Corrija o export antes de usar** (ver abaixo).
5. No jogo: `./gradlew processResources` (dentro do `nix-shell`) e depois F3+T.

Para importar: **PAL: Import Player Animation** (tecla `F` e busque por "Import Player").
Para exportar: **PAL: Export Player Animation**, com "Export Type" = **PAL Emote**.

### O que se perde na ida e volta (testado com `cover_idle.json`, PAL Bend 0.4.0)

Os 18 valores de ângulo, o `endTick` e as partes voltam iguais. Muda o seguinte:

| Campo | Original | Exportado |
| :--- | :--- | :--- |
| `easing` | `linear` e `inOutSine` | tudo `LINEAR` |
| `returnTick` | `0` | `1` |
| `isLoop` | `true` | `"true"` (texto) |
| `degrees` | `true` | `false` (valores em radianos) |
| keyframes | ticks 0, 20, 40 | ticks 0, 20, 40 e 40.001 |

- O easing se perde já na importação: os keyframes no Blockbench guardam só `interpolation: linear`.
  Hipótese não testada: o plugin GeckoLib pode ser o que guarda o campo `easing`.
- Enquanto isso não for resolvido, **não sobrescreva um JSON do mod com o export sem revisar**.
- O seletor de arquivo acrescenta a extensão ao nome digitado (`nome.json.json`).

Depois da migração para a PAL, o export passa a ser "PAL JSON". Atualize esta seção nessa hora.

## 4. Convenções

- 20 ticks = 1 s.
- Ângulos em graus no editor e nos JSONs escritos à mão; o export Emote grava em radianos.
- O bone do tronco é `torso`.
- `body` move o jogador inteiro e não deve ser usado para inclinar o tronco. O rig padrão do
  plugin **não tem** o grupo `body`; nenhuma animação do mod usa essa parte.
- Bones do rig: `head`, `torso`, `right_arm`, `left_arm`, `right_leg`, `left_leg`,
  `right_item`, `left_item` e os `*_bend`.
- O template não passa a rotação do torso para a cabeça e os braços (ver "Link Parts" no plugin).
- O projeto base é criado em **Arquivo > Novo > PAL Bend Player Animation** (não a variante
  DragonCore). Ao salvar, o seletor pode acrescentar `.geo` ao nome; confira o arquivo gravado.

## 5. Prints para revisão

- Pelo MCP: posicione a linha do tempo e capture de frente, de perfil e em 3/4.
- No jogo: F5 e um print da janela.

## Referências

Emotes de terceiros para estudo, fora do git: ver [referencias/FONTES.md](referencias/FONTES.md).
