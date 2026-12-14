# Regras Adicionais — Mod Stealth & Cover (Economia de Tokens & Pipeline)

> **Instrução de uso:** Anexe este bloco ao `CLAUDE.md` da raiz do repositório ou importe-o via `@CLAUDE_STEALTH_RULES.md`. Estas regras governam a delegação de modelos, *guardrails* de *hooks* do Claude Code, arquitetura e uso obrigatório do `codebase-memory-mcp`.

---

## 1. Matriz de Delegação de Modelos (Eficiência vs. Economia de Tokens)

Na assinatura **Claude Pro**, a cota é compartilhada entre modelos, mas **Opus** consome o limite muito mais rápido por turno. Utilize **Sonnet** como executor padrão (~85% do projeto) e acione **Opus** apenas como arquiteto/resolvedor de bloqueios.

| Etapa / Tarefa do Mod | Modelo Recomendado | Por que esta escolha economiza tokens e garante qualidade |
| :--- | :--- | :--- |
| **Arquitetura Inicial & Contratos** (Máquina de estados `PlayerCoverState`, pacotes de rede C2S/S2C, estrutura de *Mixins*) | **Opus** *(4.6 / 5.5 — o mais recente disponível)* | Evita retrabalho estrutural; 1 sessão bem planejada no Opus economiza 5 sessões de correção no Sonnet. |
| **Implementação de Lógica Pura** (Cone de visão FOV, *dot product*, *raycast* multi-ponto com *early exit*, *strafe* e bloqueio de borda) | **Sonnet** *(4.6 / 5.5 — o mais recente disponível)* | Alta velocidade, precisão em Java/matemática vetorial e baixo consumo de cota por turno. |
| **Integração Blockbench MCP & Animações** (Geração de *bones*, ajuste de *keyframes* JSON e ligação com *PlayerAnimationLib*) | **Sonnet** *(4.6 / 5.5)* | Tarefa iterativa com múltiplos ciclos curtos; rodar isso no Opus esgota a janela de 5h rapidamente. |
| **Ajuste de Câmera & HUD** (*Over-the-shoulder*, *easing* de transição, indicador de suspeita do mob) | **Sonnet** *(4.6 / 5.5)* | Iteração visual rápida com `F3 + T` e baixo custo de contexto. |
| **Texturas e Sprites** (Desenho de item, bloco, entidade e GUI pela ficha do kit de arte) | **Opus** *(5.5 — effort high)* | Decisão do usuário em 2026-12-14, após teste lado a lado: o Sonnet, também em high, ficou bem abaixo do pedido. A qualidade e a fidelidade compensam o gasto maior de tokens. |
| **Depuração de Bugs Complexos** (Dessincronia de *hitbox* cliente-servidor, conflitos de *Mixin* com Sodium/Lithium, *race conditions* de rede) | **Opus** *(4.6 / 5.5)* | Raciocínio profundo sobre ciclo de *tick* e *mappings* resolve em 1–2 passos o que geraria *loops* caros no Sonnet. |
| **Refatoração & Limpeza Pós-MVP** (Extração de constantes, revisão de *MSPT* e organização final) | **Sonnet** *(4.6 / 5.5)* | Baixo custo para aplicar mudanças mecânicas guiadas pelo grafo do `codebase-memory-mcp`. |

> **Regra de Troca Rápida no Claude Code:** Use `/model sonnet` como padrão diário. Mude para `/model opus` apenas ao iniciar uma etapa arquitetural ou se o Sonnet falhar **2 vezes seguidas** no mesmo erro de compilação/runtime.

---

## 2. Guardrails Reais via Hooks do Claude Code (`.claude/settings.json`)

Para impedir fisicamente que o agente gaste tokens rodando `Grep`, `rg` ou lendo diretórios proibidos (como descompilados do Minecraft ou caches do Gradle), configure os *hooks* `PreToolUse` abaixo na raiz do projeto em `.claude/settings.json`.

> **Nota para NixOS:** No NixOS, evite `#!/usr/bin/env bash` se o ambiente não tiver `/bin/bash`; invoque via `sh` ou garanta `jq` disponível no `shell.nix`.

### 2.1 Configuração `.claude/settings.json`

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Grep",
        "hooks": [
          {
            "type": "command",
            "command": "echo 'BLOQUEADO PELO GUARDRAIL: Não use Grep. Consulte o grafo via codebase-memory-mcp (search_code / get_code_snippet / trace_call_path).' >&2; exit 2"
          }
        ]
      },
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "INPUT=$(cat); CMD=$(echo \"$INPUT\" | jq -r '.tool_input.command // \"\"'); if echo \"$CMD\" | grep -Eq '(^|[;&|[:space:]])(grep|rg|ag|ack|find)[[:space:]]'; then echo 'BLOQUEADO PELO GUARDRAIL: Busca textual via CLI (grep/rg/find) proibida. Use as ferramentas do codebase-memory-mcp.' >&2; exit 2; fi"
          }
        ]
      },
      {
        "matcher": "Read|Glob",
        "hooks": [
          {
            "type": "command",
            "command": "INPUT=$(cat); TARGET=$(echo \"$INPUT\" | jq -r '.tool_input.file_path // .tool_input.path // \"\"'); if echo \"$TARGET\" | grep -Eq '(\\.gradle|build/decomp|build/tmp|net/minecraft|com/mojang|\\.cache)'; then echo 'BLOQUEADO PELO GUARDRAIL: Leitura direta de cache Gradle ou vanilla descompilado proibida para economizar tokens. Trabalhe apenas em src/ e docs/.' >&2; exit 2; fi"
          }
        ]
      }
    ]
  }
}
```

### 2.2 O que esses Guardrails garantem na prática

1. **Bloqueio de `Grep` nativo (`exit 2`):** Sempre que o agente tentar usar a ferramenta `Grep` do Claude Code, o *hook* rejeita a chamada e devolve a instrução direta para usar `codebase-memory-mcp`.
2. **Bloqueio de `grep` / `rg` / `find` no `Bash`:** Impede que o agente contorne o bloqueio rodando `rg` ou `find` via terminal.
3. **Bloqueio de leitura em árvores gigantes (`.gradle`, `net/minecraft`, `build/decomp`):** Evita que uma leitura acidental de arquivos descompilados consuma dezenas de milhares de tokens de entrada.

---

## 3. Disciplina de Economia de Tokens e `codebase-memory-mcp`

1. **Setup no NixOS:**
   ```bash
   nix profile install github:DeusData/codebase-memory-mcp
   ```
2. **Escopo Rígido de Indexação:**
   * Indexe no `codebase-memory-mcp` **apenas** `src/`, `docs/` e arquivos de *build* do mod (`build.gradle`, `gradle.properties`, `mods.toml` / `fabric.mod.json`).
   * **Nunca** indexe o código descompilado do Minecraft *vanilla* nem `.gradle/`.
3. **Fluxo Obrigatório de Consulta Antes de Editar:**
   * Antes de alterar `PlayerCoverState`, *Mixins* de *hitbox* ou pacotes de rede, consulte o grafo MCP (`trace_call_path` / análise de impacto) para listar todos os dependentes no cliente e servidor.
   * Leia arquivos com `Read` apenas após obter as linhas exatas via *snippet* do MCP.
4. **Filtro Obrigatório de Saída de Terminal (Gradle / Logs):**
   * Nunca despeje logs completos do Gradle no contexto. Use sempre:
     ```bash
     ./gradlew compileJava --console=plain --quiet 2>&1 | tail -n 35
     ```
   * Em caso de *crash* de *Mixin* ou *runtime*, filtre apenas `Caused by:` e as 15 primeiras linhas do pacote do mod.
5. **Higiene de Sessão:**
   * Execute **uma única unidade funcional por sessão** (ex.: apenas *raycast* do mob OU apenas *strafe* na parede).
   * Ao concluir e compilar a unidade, resuma em 3 linhas e solicite `/clear` antes da próxima tarefa.
6. **Economia de Tokens no Blockbench MCP:**
   * Inspecione ossos (*bones*) e *keyframes* via JSON/texto primeiro.
   * Só solicite captura de tela (*screenshot*) do Blockbench após finalizar a curva completa de uma animação.

---

## 4. Regras Inegociáveis de Arquitetura e Performance

1. **Autoridade Servidor vs. Cliente:**
   * **Servidor:** Detém o estado oficial (`NONE`, `SLIDING_TO_COVER`, `IN_COVER`, `PEEKING`, `COVER_DASH`), dimensões de *hitbox* (`EntityDimensions`), física de bloqueio de borda e cálculo de percepção (`detectionLevel`) dos mobs.
   * **Cliente:** Nunca altera *hitbox* sozinho; apenas envia *inputs* de intenção, interpola a câmera em 3ª pessoa e dispara *layers* do *PlayerAnimationLib*.
2. **Orçamento de CPU (*MSPT*):**
   * **Proibido** varrer blocos ao redor do jogador todo *tick*. A busca ocorre apenas na entrada em cobertura, transição de borda ou *cover-to-cover dash*; cacheie a normal e os limites da parede atual.
   * **Proibido** rodar *raycast* multi-ponto de mob a cada *tick* (20 Hz). Execute a cada **3 a 5 *ticks***, aplicando *early exit* nesta ordem:
     1. Distância máxima de visão
     2. Ângulo do cone de visão (*dot product* com `getViewVector`)
     3. *Raycast* multi-ponto (cabeça $\rightarrow$ tronco $\rightarrow$ pés)
3. **Geometria Real de Barricadas:**
   * Consulte `BlockState#getCollisionShape` (`VoxelShape`) para diferenciar barricadas baixas (permitem `PEEKING` superior) de paredes altas (permitem apenas `PEEKING` lateral em quinas).

---

## 5. Contrato de Entrega por Tarefa do Agente

Ao final de cada tarefa solicitada, o agente deve responder apenas com:
1. **Arquivos criados/alterados** (caminhos exatos).
2. **Resultado da compilação** (`BUILD SUCCESSFUL` ou resumo curto do erro).
3. **Próximo passo atômico** (1 frase indicando qual peça testar em seguida).