# Stealth & Cover Mod (Minecraft) — Blueprint Técnico para Agente de IA

> **Resumo Executivo:** Este documento consolida a arquitetura técnica, o escopo de MVP, as dependências, limitações, otimizações e a *pipeline* de desenvolvimento assistido por IA para criar um mod de **Stealth Tático + Sistema de Cobertura Fluida (estilo GTA / *cover shooters*)** no Minecraft. O projeto foca em mobs incapazes de detectar o jogador quando oculto atrás de barricadas, movimentação lateral colada em superfícies (*cover strafe*), corrida baixa entre coberturas (*cover-to-cover dash*), espiada de quina/topo (*peek*) e animações dedicadas criadas via **Blockbench + MCP**, executado em ambiente **Linux (NixOS)**.

---

## 1. Premissa do Mod e Escopo Inicial (MVP)

### 1.1 Premissa Central
Substituir a detecção omnisciente padrão dos mobs do Minecraft por um sistema de percepção realista (**cone de visão + raycast multi-ponto + nível de suspeita**) integrado a uma **mecânica de cobertura dinâmica** onde o jogador desliza para a barricada mais próxima, se esgueira ao longo dela sem cair das bordas, espia por cima ou pelas quinas e executa transições rápidas entre coberturas com *hitbox* reduzida e animações fluidas em 3ª pessoa.

### 1.2 Escopo Fechado do MVP (Fase 1)
Para validar o *gameplay* (*game feel*) e evitar sobrecarga de escopo antes de escalar conteúdo, o agente deve construir estritamente:
1. **Máquina de Estados do Jogador (`PlayerCoverState`):**
   - `NONE` (movimento livre)
   - `SLIDING_TO_COVER` (deslocamento rápido até a face do bloco sólido detectado num raio de 3–4 blocos)
   - `IN_COVER` (agachado/colado na face do bloco, movimento paralelo à normal da parede e bloqueio automático nas quinas)
   - `PEEKING` (elevação parcial ou inclinação lateral para observar sem sair da proteção)
   - `COVER_DASH` (corrida baixa automática entre a barricada atual e uma barricada alvo visível até ~6–8 blocos)
2. **Ajuste Dinâmico de Hitbox e Câmera:**
   - Redução real da *hitbox* do jogador (`EntityDimensions`, altura ~`1.0f`) durante `IN_COVER` e `COVER_DASH` sincronizada entre servidor e cliente.
   - Ajuste de câmera em 3ª pessoa (*over-the-shoulder* / deslocamento lateral oposto à parede) durante cobertura e espiada.
3. **Mob de Teste com Percepção Stealth (`StealthMob`):**
   - Cone de visão (FOV frontal, ex.: `90°`–`110°`) com verificação por produto escalar (*dot product*).
   - *Raycast* multi-ponto (olho do mob $\rightarrow$ cabeça, tronco e pés do jogador).
   - Medidor gradual de detecção (`float detectionLevel` de `0.0f` a `1.0f`) modulado por exposição corporal, nível de luz e velocidade, em vez de *aggro* instantâneo.
4. **Conjunto Mínimo de Animações (Blockbench $\rightarrow$ PlayerAnimationLib):**
   - `cover_enter_slide`, `cover_idle`, `cover_strafe_left`, `cover_strafe_right`, `cover_peek`, `cover_dash`.

---

## 2. Limitações Técnicas Conhecidas e Mitigações

| Área | Limitação Técnica | Estratégia de Mitigação |
| :--- | :--- | :--- |
| **Datapacks vs. Mods** | *Datapacks* não registram teclas arbitrárias, não manipulam suavemente matrizes de câmera em 3ª pessoa e não interpolam *keyframes* esqueléticos. | Desenvolver como **Mod Java (NeoForge ou Fabric 1.21.1)** com *Mixins* e *PlayerAnimationLib*. |
| **Geometria em Grade ($1 \times 1\text{m}$)** | Barricadas feitas de *slabs*, escadas, cercas e *trapdoors* possuem *hitboxes* irregulares (`VoxelShape`). | Ler o `VoxelShape` real do bloco alvo (`BlockState#getCollisionShape`) em vez de assumir sempre cubo cheio $1\times 1\times 1$. |
| **Sincronia Cliente-Servidor** | Dessincronia entre *hitbox* no servidor e animação no cliente faz mobs "verem" o jogador escondido ou tiros baterem na barricada. | O servidor é autoritativo sobre o estado (`IN_COVER`, `PEEKING`) e dimensões da *hitbox*; o cliente interpola câmera e animações via pacotes dedicados. |
| **Performance / CPU (*MSPT*)** | Rodar *raycasts* multi-ponto para dezenas de mobs a cada *tick* ($20\text{ Hz}$) ou varrer blocos continuamente trava o jogo. | **1)** Varrer blocos apenas no *input* de entrada/movimento e cachear a normal da parede.<br>**2)** Rodar visão dos mobs a cada **3–5 *ticks*** com *early exit* (distância $\rightarrow$ ângulo FOV $\rightarrow$ *raycast*). |
| **Reescrita em Rust/C++** | Reescrever o jogo inteiro em Rust (ex.: ecossistema *Pumpkin*) quebra compatibilidade com mods Java e bibliotecas de animação. | Manter o núcleo em Java sobre *loader* padrão e usar mods de otimização (*Sodium*, *Lithium*, *FerriteCore*) no ambiente. |

---

## 3. Dependências, Bibliotecas e Frameworks Úteis

### 3.1 Base de Projeto (Não fazer *fork* de mods grandes — usar templates limpos)
* **NeoForge 1.21.1 MDK (Recomendado para *Data Attachments* e rede):**
  * Repositório Template: `https://github.com/NeoForgeMDKs/MDK-1.21.1-NeoGradle`
  * Organização de MDKs: `https://github.com/neoforgemdks`
  * Documentação Oficial: `https://docs.neoforged.net/`
* **Fabric 1.21.1 Example Mod (Alternativa leve e direta para *Mixins*):**
  * Repositório Template: `https://github.com/FabricMC/fabric-example-mod`
  * Gerador Web de Template: `https://fabricmc.net/develop/template/`

### 3.2 Bibliotecas Essenciais e Parciais
* **PlayerAnimationLib / PlayerAnimator (KosmX) — *Essencial para animações do jogador*:**
  * Carrega animações JSON exportadas do Blockbench em camadas (`ModifierLayer`) com *fade-in/out* e *easing*.
  * **Nota de Rig:** O osso raiz do corpo do jogador deve se chamar `torso` (não `body`).
  * GitHub: `https://github.com/KosmX/minecraftPlayerAnimator`
  * Modrinth: `https://modrinth.com/mod/playeranimator`
  * Maven: `https://maven.kosmx.dev/` (`dev.kosmx.player-anim:player-animation-lib-...`)
* **GeckoLib — *Opcional (apenas se criar mobs customizados altamente articulados)*:**
  * Documentação/GitHub: `https://github.com/bernie-g/geckolib`
* **Peek & Fire — *Referência conceitual/técnica*:**
  * Demonstra divisão de *hitbox* superior/inferior durante inclinação em quinas.
  * CurseForge: `https://www.curseforge.com/minecraft/mc-mods/peek-fire`

### 3.3 Mods de Otimização (Usar no perfil `runClient` / testes para alto FPS e baixo MSPT)
* **Sodium** (Renderização de *chunks* e *pipeline* gráfico): `https://github.com/CaffeineMC/sodium` | `https://modrinth.com/mod/sodium`
* **Lithium** (Otimização de física, colisões, IA e *ticks* sem alterar comportamento *vanilla*): `https://github.com/CaffeineMC/lithium` | `https://modrinth.com/mod/lithium`
* **FerriteCore** (Redução drástica de uso de RAM): `https://github.com/malte0811/FerriteCore` | `https://modrinth.com/mod/ferritecore`
* **Entity Culling** (Ocultação de entidades atrás de paredes): `https://modrinth.com/mod/entityculling`
* *(Referência de arquitetura Rust para servidores/worldgen, caso deseje estudar à parte)*: **Pumpkin MC** (`https://github.com/pumpkin-mc/pumpkin`)

### 3.4 Frameworks de Orquestração para Agentes de IA
* **Universal Modder (`rehan-remade/universal-modder`):**
  * Arquitetura de referência separando `mod-orchestrator` (planejamento/revisão), `mod-offline-worker` (estudo de descompilação, SDKs e escrita de código) e `mod-game-worker` (compilação, injeção em ambiente isolado, leitura de logs e métricas).
  * GitHub: `https://github.com/rehan-remade/universal-modder`

---

## 4. Mappings do Código do Minecraft

Para que o agente de IA leia e gere *Mixins* e chamadas de API sem inventar assinaturas inexistentes:
* **Official Mojang Mappings:** Padrão no NeoForge MDK (`https://github.com/NeoForged/NeoForm/blob/main/Mojang.md`).
* **ParchmentMC (Nomes de parâmetros + Javadocs sobre Mojmap — *Altamente recomendado*):**
  * GitHub: `https://github.com/ParchmentMC/Parchment`
  * Website/Docs: `https://parchmentmc.org/`
* **Yarn Mappings (Caso opte por Fabric):** `https://github.com/FabricMC/yarn`
* **Linkie (Tradução de nomes entre Mojmap, Yarn e Intermediary):** `https://linkie.shedaniel.dev/`

---

## 5. Conexões MCP (Model Context Protocol) para Blockbench

Para permitir que o agente de IA crie *bones*, defina rotações, gere *keyframes* de animação, instale plugins e tire *screenshots* de validação visual diretamente no **Blockbench Desktop**:

1. **Opção A — Plugin HTTP/Streamable MCP (`achmadawdi/mcp-blockbench`):**
   * GitHub: `https://github.com/achmadawdi/mcp-blockbench`
   * Instalação no Blockbench: `File > Plugins > Load Plugin from URL` $\rightarrow$ `https://achmadawdi.github.io/mcp-blockbench/mcp.js`
   * Endpoint padrão: `http://localhost:3000/bb-mcp`
   * Configuração exemplo (`.mcp.json` / Cursor / Claude Code):
     ```json
     {
       "mcpServers": {
         "blockbench": {
           "url": "http://localhost:3000/bb-mcp"
         }
       }
     }
     ```
2. **Opção B — Servidor MCP via Stdio + Plugin Local (`sosadly/blockbench-mcp`):**
   * GitHub: `https://github.com/sosadly/blockbench-mcp`
   * Carrega `plugin/blockbench_mcp.js` no Blockbench Desktop (porta padrão `127.0.0.1:8787`, conceder permissão de rede *Always allow*) e executa o servidor Node.js via `stdio`:
     ```json
     {
       "mcpServers": {
         "blockbench": {
           "command": "node",
           "args": ["/caminho/absoluto/para/blockbench-mcp/dist/index.js"]
         }
       }
     }
     ```
3. **Opção C — Socket.IO MCP (`enfp-dev-studio/blockbench-mcp`):**
   * GitHub: `https://github.com/enfp-dev-studio/blockbench-mcp` (porta padrão `9999`).

> **Nota Importante:** O MCP funciona **apenas no Blockbench Desktop** (requer módulo `net` do Node/Electron), não na versão web.

---

## 6. Ambiente Linux (NixOS) — Programas e Diretórios

### 6.1 Programas Necessários na Máquina (NixOS)
No NixOS, evite baixar binários dinâmicos genéricos fora do *store* sem `nix-ld` ou `steam-run`. Declare as dependências em um `flake.nix` ou `shell.nix` reproduzível na raiz do projeto:
* **JDK 21** (`pkgs.jdk21` — obrigatório para Minecraft 1.21.1 e Gradle)
* **Git** (`pkgs.git` — para controle de versão e isolamento com `git worktree`)
* **Node.js 20+** (`pkgs.nodejs_20` — para rodar servidores MCP e bridges `npx mcp-remote`)
* **Blockbench Desktop** (`pkgs.blockbench` ou AppImage via `appimage-run`)
* **Bibliotecas gráficas/nativas para LWJGL (OpenGL/Vulkan/OpenAL) no `runClient`:**
  * `libGL`, `glfw`, `openal`, `xorg.libX11`, `xorg.libXcursor`, `xorg.libXrandr`, `xorg.libXxf86vm`, `mesa`, `vulkan-loader` (garantir `LD_LIBRARY_PATH` exportado no `devShell` para o cliente do Minecraft abrir sem erro de `liblwjgl` / `libGL`).
* **IDE / Agente CLI:** IntelliJ IDEA Community (`pkgs.jetbrains.idea-community`) ou VS Code / Cursor + CLI do agente (Claude Code, OpenCode, Codex CLI, Gemini CLI).

#### Exemplo Mínimo de `shell.nix` para Desenvolvimento de Mod 1.21.1 no NixOS:
```nix
{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  buildInputs = with pkgs; [
    jdk21
    git
    nodejs_20
    blockbench
    libGL
    glfw
    openal
    mesa
    vulkan-loader
    xorg.libX11
    xorg.libXcursor
    xorg.libXrandr
    xorg.libXxf86vm
  ];

  shellHook = ''
    export JAVA_HOME="${pkgs.jdk21}"
    export LD_LIBRARY_PATH="${pkgs.lib.makeLibraryPath [
      pkgs.libGL
      pkgs.glfw
      pkgs.openal
      pkgs.mesa
      pkgs.vulkan-loader
      pkgs.xorg.libX11
      pkgs.xorg.libXcursor
      pkgs.xorg.libXrandr
      pkgs.xorg.libXxf86vm
    ]}:$LD_LIBRARY_PATH"
  '';
}
```

### 6.2 Diretórios Padrão do Minecraft no Linux (e HD Secundário de 1 TB)
* **Instalação padrão do Launcher Oficial no Linux:**
  * `~/.minecraft/` (contém `versions/`, `assets/`, `libraries/`, `mods/`, `saves/`, `logs/latest.log`)
* **Launchers alternativos comuns no Linux (Prism Launcher / MultiMC):**
  * `~/.local/share/PrismLauncher/` (instâncias em `instances/<nome_instancia>/.minecraft/`)
* **Caso o jogo já esteja baixado no HD externo/secundário de 1 TB:**
  * Verifique o ponto de montagem com `lsblk -f` ou `findmnt` (geralmente `/mnt/<nome-do-hd>/...` ou `/run/media/$USER/<label-do-hd>/...`).
  * **Uso útil para o agente:** O agente pode reapontar caches ou inspecionar *assets*/*mods* existentes nesse diretório, mas o **ambiente de desenvolvimento Gradle (`./gradlew runClient`) usa uma pasta isolada `./run/` dentro do repositório do mod** — nunca modifique diretamente sua instalação principal no HD de 1 TB.

---

## 7. Pipeline Completa de Execução para o Agente de IA

O agente deve seguir esta sequência estrita em ciclos curtos, validando compilação e logs a cada etapa:

### Etapa 0: Bootstrap e Isolamento
1. Clonar o template limpo (NeoForge 1.21.1 MDK ou Fabric 1.21.1 Example Mod) para o diretório do projeto.
2. Configurar `build.gradle` com:
   - *Mappings* ParchmentMC + Mojmap.
   - Dependência Maven da **PlayerAnimationLib** (`dev.kosmx.player-anim`).
   - Mods de otimização (*Sodium*, *Lithium*, *FerriteCore*) apenas no escopo `runtimeOnly` para o `runClient` de testes.
3. Criar `git worktree` ou *branches* separadas: `feat/core-cover-stealth` (lógica/IA) e `feat/animations-camera` (cliente/Blockbench).
4. Rodar `./gradlew build` e validar compilação limpa antes de adicionar código customizado.

### Etapa 1: Arquitetura de Dados e Rede (Contratos)
Criar estrutura de pacotes limpa:
- `com.<user>.stealthcover.cover` $\rightarrow$ Estados (`CoverState`), dados anexados ao jogador (`PlayerCoverData`), detector de faces de barricada (`CoverScanner`) e física de deslizamento (`CoverMovementHandler`).
- `com.<user>.stealthcover.stealth` $\rightarrow$ Sensor de visão (`VisionSensor`), cálculo de FOV + *raycast* multi-ponto (`MultiPointRaycaster`) e gerenciador de suspeita (`SuspicionTracker`).
- `com.<user>.stealthcover.network` $\rightarrow$ Pacotes C2S (pedido de entrada/saída de cobertura, *peek*, *cover-dash*) e S2C (sincronização de estado de cobertura e nível de suspeita dos mobs).
- `com.<user>.stealthcover.mixin` $\rightarrow$ *Mixins* mínimos para `Player#getDimensions`, `Player#getStandingEyeHeight` e ajuste de câmera no cliente.
- `com.<user>.stealthcover.client` $\rightarrow$ Controlador de camadas do *PlayerAnimationLib*, *keybindings* e HUD de suspeita.

### Etapa 2: Mecânica de Cobertura e Hitbox (Servidor + Física)
1. Registrar tecla dedicada de cobertura (ex.: `C` ou `V`) e envio de pacote C2S.
2. Implementar `CoverScanner`: ao acionar cobertura, buscar blocos sólidos com `VoxelShape` válido num raio de `3.5` blocos, calcular a normal da face mais próxima e aplicar impulso de entrada (`SLIDING_TO_COVER` $\rightarrow$ `IN_COVER`).
3. Implementar `CoverMovementHandler`: projetar *input* lateral (`leftImpulse`) perpendicular à normal da parede (`wallNormal.cross(UP)`). Verificar antecipadamente o próximo bloco; se a parede terminar, travar avanço na quina.
4. Implementar `COVER_DASH`: quando na borda da barricada e mirando outra face válida a até `7.0` blocos, executar trajetória rápida abaixada até a nova cobertura.
5. Aplicar *Mixin* de `EntityDimensions` reduzindo a altura da *hitbox* para `~1.0f` em `IN_COVER` e `COVER_DASH` (restaurando para `~1.5f` em `PEEKING` e `1.8f` em `NONE`).

### Etapa 3: IA de Stealth Multi-Ponto nos Mobs
1. Criar objetivo/sensor de percepção substituindo a checagem simples de linha de visão nos mobs alvo:
   - **Filtro 1 (Barato):** Distância euclidiana ao quadrado (`distanceToSqr <= maxRangeSq`).
   - **Filtro 2 (Barato):** Produto escalar entre `mob.getViewVector()` e direção normalizada ao jogador (`dot >= cos(fov / 2)`).
   - **Filtro 3 (Raycast a cada 4 ticks):** Disparar 3 *raycasts* (`ClipContext.Block.VISUAL`) do olho do mob para `(feetPos, torsoPos, eyePos)` do jogador.
2. Calcular taxa de preenchimento do `detectionLevel` (`0.0f` $\rightarrow$ `1.0f`):
   - `0` pontos visíveis (ex.: agachado atrás de bloco sólido) $\rightarrow$ decaimento gradual do alerta (`-0.02f/tick`).
   - `1` ponto visível (ex.: espiando por cima) $\rightarrow$ preenchimento lento, multiplicado pelo fator de luz do bloco (`0.3` no escuro até `1.0` sob luz plena).
   - `2–3` pontos visíveis $\rightarrow$ preenchimento rápido.
3. Só definir `mob.setTarget(player)` quando `detectionLevel >= 1.0f`.

### Etapa 4: Animações via Blockbench MCP e Integração Cliente
1. Conectar ao Blockbench Desktop via servidor MCP configurado.
2. Carregar modelo base do jogador garantindo hierarquia compatível com `PlayerAnimationLib` (`head`, `torso`, `rightArm`, `leftArm`, `rightLeg`, `leftLeg`).
3. Gerar e refinar via MCP (inspecionando *screenshots* de frente, perfil e topo) os arquivos JSON em `src/main/resources/assets/<modid>/player_animation/`:
   - `cover_enter_slide.json`
   - `cover_idle.json`
   - `cover_strafe_left.json` e `cover_strafe_right.json`
   - `cover_peek.json`
   - `cover_dash.json`
4. Vincular cada `CoverState` à camada `ModifierLayer` no cliente com *fade* suave (`AbstractFadeModifier.standardFadeIn(4, Ease.OUTCUBIC)`).
5. Implementar deslocamento suave de câmera em 3ª pessoa (`ComputeCameraAngles` / `CameraSetup`) acompanhando o lado da cobertura e o movimento de *peek*.

### Etapa 5: Testes em Laboratório e Profiling
1. Criar mundo plano de testes com muros de 1 bloco, muros de 2 blocos, quinas, *slabs* e 2–5 mobs de teste.
2. Executar `./gradlew runClient` e validar:
   - Sincronia da *hitbox* com `/hitbox` (`F3 + B`).
   - Recarga rápida de *assets* de animação com `F3 + T`.
   - Tempo médio de *tick* (`MSPT` via `/debug` ou Spark profiler) garantindo impacto próximo de zero no servidor.

---

## 8. Índice Consolidado de Fontes e Referências

- **PlayerAnimationLib (KosmX):** https://github.com/KosmX/minecraftPlayerAnimator | https://modrinth.com/mod/playeranimator
- **NeoForge MDKs & Docs:** https://github.com/NeoForgeMDKs/MDK-1.21.1-NeoGradle | https://docs.neoforged.net/
- **Fabric Example Mod & Template Generator:** https://github.com/FabricMC/fabric-example-mod | https://fabricmc.net/develop/template/
- **ParchmentMC Mappings:** https://github.com/ParchmentMC/Parchment | https://parchmentmc.org/
- **Blockbench MCP (HTTP/Streamable):** https://github.com/achmadawdi/mcp-blockbench
- **Blockbench MCP (Stdio):** https://github.com/sosadly/blockbench-mcp
- **Blockbench MCP (Socket.IO):** https://github.com/enfp-dev-studio/blockbench-mcp
- **Universal Modder (Arquitetura de Agentes):** https://github.com/rehan-remade/universal-modder
- **Sodium (Otimização Render):** https://github.com/CaffeineMC/sodium
- **Lithium (Otimização Lógica/Tick):** https://github.com/CaffeineMC/lithium
- **FerriteCore (Otimização RAM):** https://github.com/malte0811/FerriteCore
- **Peek & Fire (Referência Hitbox Dividida):** https://www.curseforge.com/minecraft/mc-mods/peek-fire
- **Pumpkin MC (Referência Rust Server):** https://github.com/pumpkin-mc/pumpkin