# Plano: kit de direção de arte (regras, validador, hooks, agentes)

Leitor: agente de IA executor. Execute uma fase por sessão, na ordem. Cada fase só termina com o **Aceite** cumprido e o contrato de entrega do `CLAUDE.md`.

## Context

O mod vai ganhar biomas, mobs, itens e blocos com texturas feitas por um agente. Hoje não há norma de arte (`CLAUDE.md` regra 5 diz "art specs are not defined yet"), e nada impede o agente de inventar cor, escala ou estilo. Este plano cria as regras e a máquina que as faz valer, reutilizável em outros mods.

**Resultado esperado:** um agente só consegue entregar textura ou modelo que passou por ficha → rascunho validado → prancha → aprovação → promoção. Desvios são barrados no meio do caminho, não no fim.

**Decisões do usuário (não reabrir):**
1. Estilo: **técnica vanilla, paleta por bioma/família**. 16x, luz e acabamento da Mojang; cada família tem suas rampas de cor.
2. O kit vive em **repositório separado**.
3. HUD que gira usa **16 direções pré-desenhadas**; rotação livre de pixel art é proibida.

**Fora do escopo:** desenhar ou trocar qualquer PNG, criar paleta de bioma, mudar o Java do HUD, mexer em pose de animação, consertar o hook anti-`grep`. A troca das setas e da tecla V é a etapa seguinte (ver o fim).

**Autorização:** aprovar este plano autoriza commits **locais** por fase nos dois repositórios. Push e criação de repositório remoto exigem pergunta ao usuário.

## Fatos medidos (use estes, não re-descubra)

- Recursos vanilla 1.21.1: `build/moddev/artifacts/neoforge-21.1.268-client-extra-aka-minecraft-resources.jar` (zip; `assets/minecraft/textures/`, `assets/minecraft/models/`). Localize por padrão `*client-extra*.jar`, a versão muda. É a fonte de calibração. **Nunca copie arte vanilla para o repo**; só estatísticas.
- Decodificar e medir 2513 PNGs vanilla em Python puro leva 4,4 s. Nenhum é entrelaçado ou de 16 bits, mas há tipos de cor 0, 2, 3, 4, 6 e profundidade < 8.

| Categoria vanilla | n | cores p50 / p95 / p99 | com alfa parcial | pixels órfãos p95 | contraste p5 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| item (16×16) | 604 | 10 / 17 / 20 | 2 | 0,28 | 53 |
| block | 1011 | 8 / 42 / 206 | 60 (vidro, rachaduras) | 0,68 | 7 |
| entity | 524 | 17 / 62 / 86 | 98 (camadas) | 0,50 | 20 |
| gui/sprites/hud | 75 | 4 / 93 / 188 | 12 | 0,50 | 11 |
| mob_effect (18×18) | 39 | 8 / 16 / 29 | 0 | 0,22 | 79 |

- Luz: em itens, a metade superior esquerda é mais clara na mediana (+9,6), mas o p5 é −19,7. Logo, **luz só pode ser aviso**.
- 309 modelos vanilla com `elements`: máximo 16 cubos, p95 9, zero fora de −16..32, ângulos só 0, ±22,5 e ±45.
- Âncoras vanilla de GUI: `gui/sprites/toast/movement_keys.png` (teclas; tons `000000 555555 858585 a7a7a7 c9c9c9 dedede`) e `toast/right_click.png`.
- Estado do repo: 6 PNGs em `textures/gui/`, 94 JSONs em `player_animations/`. `docs/texturas/verificar.py` e `docs/animacoes/verificar_poses.py` passam (saída 0); o segundo leva 48 s no total, 0,2–1,4 s por pose. Nenhum é chamado pelo Gradle ou por hook.
- Ambiente: Python 3.12 sem PIL/numpy, sem `gh`, sem `magick`. `/mnt/hd1t` é NTFS de dono root: git recusa repositório novo ali sem `safe.directory`, e a config global é só leitura.

## Arquitetura

**Princípio: a regra mora no script; hook, Gradle e agente só o chamam.**

### Repositório do kit: `~/projetos/mc-arte-kit` (ext4, evita o problema do NTFS)

Entra no mod por **git subtree** em `tools/arte-kit/` (arquivos normais, sem submódulo nem symlink). Só stdlib do Python. Nada ali pode citar `stealthcover`.

```
arte.py                  CLI (verificar, compilar, decompor, prancha, aprovar, promover, calibrar, instalar, hook)
artekit/png.py           ler (tipos 0,2,3,4,6; 1–8 bits; recusa o resto) e gravar RGBA
artekit/config.py        arte.toml, fichas, paletas (tomllib); erro com arquivo e campo
artekit/grade.py         ficha → pixels; variantes; quadros; 16 direções; .mcmeta
artekit/medidas.py       métricas puras sobre pixels
artekit/regras2d.py      P##, R##, C##
artekit/regras3d.py      M## (.bbmodel e JSON de modelo)
artekit/calibrar.py      mede vanilla, escreve estatísticas
artekit/prancha.py       folha de contato PNG
artekit/estado.py        instantâneo de arquivos, tentativas, trava de aprovação
artekit/hook.py          adaptador do Claude Code
modelos/                 arte.toml, DIRECAO.md, ficha.toml, skill, agentes, trecho de settings e de Gradle
testes/                  unittest + casos bons e ruins sintéticos
README.md                como instalar e atualizar em outro mod
```

### No mod

```
tools/arte-kit/                    subtree; não editar aqui, editar no repo do kit e fazer subtree pull
arte/arte.toml                     configuração deste mod
arte/DIRECAO.md                    direção de arte (normativa, regras com ID)
arte/paletas/<familia>.toml        rampas
arte/fichas/<categoria>/<nome>.toml  fonte de cada textura (brief + grade)
arte/modelos/*.bbmodel             fontes 3D futuras
arte/vanilla.json                  estatísticas da calibração
arte/aprovados.lock                hashes do que o usuário aprovou
run/resourcepacks/arte-rascunho/   rascunhos como resource pack (já ignorado pelo git)
build/arte/                        pranchas, relatórios, estado local
```

Os PNGs finais continuam **só** em `src/main/resources/assets/stealthcover/textures/`. Rascunho vira resource pack (`pack_format` 34) para testar no jogo com F3+T sem promover.

### Formatos

Ficha: a textura é **texto**. O agente escreve índices, então cor fora da paleta e pixel fora da grade são impossíveis por construção.

```toml
id = "item/exemplo"
perfil = "item"                 # perfis em arte.toml
familia = "ui_vanilla"          # arte/paletas/ui_vanilla.toml
uso = "onde aparece no jogo"
luz = "topo-esquerda"           # ou "neutra"
ancoras = ["minecraft:item/iron_sword", "minecraft:item/shears", "minecraft:item/bucket"]
[desenho]                       # só quando o Java desenha a textura
java = "client/CoverIndicator.java"
constante_escala = "SCALE"
rotacao = "nenhuma"             # nenhuma | quadros | livre
[simbolos]                      # "." é sempre transparente
a = "metal.3"
[[quadro]]
grade = """
................
"""                             # N linhas de N símbolos
# opcionais: [animacao] frametime; [[variante]] id + simbolos trocados (mesma silhueta);
# [direcoes] total=16 base=[0, 22.5, 45]; [[excecao]] regra, motivo
```

- **16 direções:** com forma simétrica e `luz = "neutra"`, bastam 3 desenhos (0, 22,5 e 45). Os outros 13 saem por espelho e giro de 90°, que preservam a grade. Com luz direcional ou forma assimétrica, exigir os 16.
- Paleta: `[rampas] metal = ["#000000", ...]`, do escuro ao claro, 3 a 6 tons, mais `alfa` opcional por rampa translúcida. `resumo` descreve onde a família é usada.
- `arte.toml`: caminhos, perfis (tamanho, alfa parcial permitido, máximo de cores), GUI scales suportadas (1–4), severidade por regra, contrato de ossos, `[[legado]]`, modelos ignorados, ferramentas MCP negadas e com confirmação.

### Catálogo de regras

`B` bloqueia, `A` avisa. Bloquear exige: objetiva, determinística, correção óbvia e **≤ 1% de reprovação na categoria vanilla equivalente**. O kit recusa `B` em regra de pixel que estoure esse limite em `vanilla.json`. Regra nova sempre nasce `A`.

Exceção: P01 e P03 são **contrato do perfil**, não estatística, e ficam fora do limite de 1%. A Mojang tem 6% de blocos e 19% de entidades com alfa parcial; aqui esses casos existem só nos perfis `bloco_translucido` e `entidade_camada`, declarados na ficha.

| ID | Regra | Sev. |
| :--- | :--- | :--- |
| C01 | PNG em `textures/` tem ficha ou entrada `[[legado]]` com SHA-256 igual | B |
| C02 | Pixels do PNG = ficha compilada (compare **pixels**, não bytes: o zlib muda entre versões do Nix) | B |
| C03 | Paleta, `DIRECAO.md` e `arte.toml` batem com `aprovados.lock` | B |
| C04 | Inventário de `docs/texturas/README.md` bate com os arquivos | B |
| C05 | Primeira peça da família tem aprovação do usuário | B |
| P01 | Tamanho do perfil; nome minúsculo sem espaço nem `:` | B |
| P02 | Toda cor vem das rampas declaradas | B |
| P03 | Alfa só 0 ou 255, salvo perfil translúcido | B |
| P04 | Escala do `[desenho]` é inteira ≥ 1; a constante existe no Java | B |
| P05 | `rotacao = "livre"` proibida em pixel art | B |
| P06 | Nº de cores acima do p99 do perfil é B, acima do p95 é A | B/A |
| P07 | Pixels órfãos acima do p95 | A |
| P08 | Contraste abaixo do p5 ou ocupação fora de p5–p95 | A |
| P09 | Luz incompatível com a declarada | A |
| P10 | Sombreamento em travesseiro (luminância cresce com a distância da borda) e banding | A |
| P11 | Bloco: emenda visível no mosaico 3×3 | A |
| P12 | Silhueta com IoU > 0,95 com outra da categoria que não seja variante | A |
| P13 | Peça destoa da própria família (z-score > 2,5 em contraste, luminância ou nº de cores; só com ≥ 5 peças) | A |
| R01 | Rampa com 3–6 tons e luminância crescente | B |
| R02 | Passos da rampa desequilibrados ou sem variação de matiz | A |
| R03 | Famílias de biomas diferentes quase iguais | A |
| M01 | Cubo de bloco/item dentro de −16..32 | B |
| M02 | Rotação de bloco/item em −45, −22,5, 0, 22,5 ou 45 (limite do 1.21.1) | B |
| M03 | Nomes e hierarquia de ossos conforme o contrato do perfil | B |
| M04 | Nenhuma malha em formato Java | B |
| M05 | Densidade = `uv × (px da textura ÷ uv_width) ÷ tamanho do cubo` = 1 | A |
| M06 | Faces coplanares sobrepostas, UV sobreposto não declarado, `inflate` sem justificativa | A |
| M07 | Cubos acima do p95 vanilla (9) | A |

M05 usa o tamanho **real** da textura: olhar só o UV aprova uma textura de 16 px num UV de 64.

### Portões

| Portão | Onde | Comportamento |
| :--- | :--- | :--- |
| 1 | `PreToolUse` `^mcp__blockbench__(...)$` | nega `risky_eval`, `place_mesh`, `create_sphere`, `create_cylinder`, `create_polyhedron` e edição de malha; pede confirmação em `trigger_action`, `emulate_clicks`, `gradient_tool`. Lista em `arte.toml` |
| 2 | `PostToolUse` `^(Bash\|Write\|Edit\|mcp__blockbench__.*)$` | compara instantâneo (mtime + tamanho, depois hash); nada mudou = sai calado; mudou = valida só o alterado e devolve `additionalContext` |
| 3 | `arte.py promover` | único caminho até `textures/`; recusa qualquer B |
| 4 | `Stop` | bloqueia se **esta sessão** (`session_id`) deixou B pendente |
| 5 | Gradle `check` | `verificar --tudo`; pega edição humana e arquivo salvo pela interface do Blockbench |

- Use instantâneo próprio, não `git status` (um commit esconderia a mudança), nem regex sobre comando de Bash.
- `PostToolUse` não desfaz nada, só informa. Chamada ao MCP pode não gravar arquivo; o portão 5 cobre isso.
- **Antiloop**, por (asset, regra), em `build/arte/estado.json`: só conta tentativa se o hash mudou. Duas falhas: a mensagem manda escalar para Opus. Três, ou total de B sem cair em duas tentativas: manda parar e entregar ao usuário. No `Stop`, com `stop_hook_active` verdadeiro, libera e emite `systemMessage` "ARTE REPROVADA, pendente: ...".
- Erro interno do hook **não** trava a sessão: registra em `build/arte/hook.log`, avisa e sai 0. O Gradle, ao contrário, falha.
- Mensagem sempre no formato `ID | arquivo:linha ou (x,y) | medido | esperado | como corrigir`, no máximo 10 linhas.
- **Aprovação:** `arte.py aprovar <alvo>` grava hash em `aprovados.lock`. `permissions.ask` e o hook pedem confirmação do usuário. Não é à prova de fraude, mas qualquer desvio aparece no diff do lock.

### Papéis

| Papel | Quem |
| :--- | :--- |
| Medir | script, sempre |
| Produzir 2D | agente `arte-produtor`, **Opus, effort high** (decisão do usuário em 2026-12-14: no mesmo pedido e no mesmo effort, o Sonnet ficou bem abaixo), pela ficha e **sem Blockbench** (só se o usuário pedir) |
| Produzir 3D e animação | Opus (o usuário já constatou que Sonnet precisou de várias correções) |
| Inspecionar | agente `arte-inspetor`, **Opus, effort high**, só `Read`, contexto limpo |
| Regra nova ou 2 falhas iguais | Opus |
| Aprovar | usuário: paletas, primeira peça da família, mudança na direção |

Só um agente por vez escreve no Blockbench (estado global único). Handoff é a ficha, nunca resumo de conversa. O inspetor recebe apenas a prancha cega (a peça entre 3 âncoras, posição sorteada) e responde em JSON `{"destoa": n, "regiao": "...", "motivo": "...", "confianca": 0-1}`. O parecer só avisa.

### Conteúdo normativo de `arte/DIRECAO.md`

1. 16 px por bloco; 1 texel = 1 pixel de modelo; nunca misturar densidades.
2. Cor só das rampas da família. Faltou cor: **pare e proponha a rampa ao usuário**; não invente.
3. Item e GUI: luz do canto superior esquerdo. Entidade: topo e frente mais claros; sombra suave, o jogo já escurece faces.
4. Comece pela silhueta, depois tom médio, uma sombra, uma luz. Legível em 16×16 sobre fundo claro e escuro.
5. Sem suavização, desfoque, gradiente, ruído aleatório, sombreamento em travesseiro ou banding. Dithering só para textura de material.
6. Contorno: tom escuro da própria rampa, não preto puro, exceto em GUI.
7. Bioma novo muda **rampas**, não técnica; reaproveite a grade por `[[variante]]`.
8. Modelo: plano com transparência antes de muitos cubos; rotação só com motivo.
9. Âncoras vanilla são referência de técnica. Copiar a textura vanilla é proibido.
10. Pedido ambíguo ou fora destas regras: pergunte, não improvise.

Cada item cita os IDs que o verificam; os que nenhum script cobre são marcados "só prancha".

## Fases

**F0. Preparar.** Copie este plano para `docs/arte/PLANO.md`. Crie `~/projetos/mc-arte-kit` com `git init -b main`. Confirme que a árvore do mod está limpa.
*Aceite:* os dois repos com commit inicial.

**F1. Núcleo 2D do kit** (Sonnet). `png.py`, `config.py`, `grade.py`, `medidas.py`, e os comandos `compilar`, `decompor` (PNG → ficha), `calibrar`.
*Aceite:* `python3 -m unittest` verde. Ida e volta `decompor` → `compilar` com pixels idênticos em todos os itens vanilla 16×16, em pasta temporária. `calibrar` reproduz a tabela acima. As 16 direções geradas de 3 bases são todas distintas, e girar 90° leva cada quadro ao quadro +4.

**F2. Regras 2D e ciclo de entrega** (Opus). Regras P, R e C, `estado.py`, `prancha` (8× vizinho mais próximo, tamanho real, fundos claro/escuro/grama, silhueta, mosaico 3×3, `--cega` com gabarito à parte), `aprovar`, `promover`.
*Aceite:* um caso bom e um ruim por regra. Nenhum B acima de 1% no vanilla (fora P01 e P03). `stealth_arrow_calm.png` reprova em P03 e `key_v.png` com `SCALE = 0.75` reprova em P04 quando tratados como não legados. `promover` recusa família não aprovada.

**F3. Instalar no mod** (Sonnet). `git subtree add --prefix tools/arte-kit ~/projetos/mc-arte-kit main --squash`; depois `arte.py instalar` cria `arte/` sem sobrescrever nada. Preencha `arte.toml`, `DIRECAO.md` e `vanilla.json`. Os 6 PNGs entram como `[[legado]]` com SHA-256 e motivo "placeholder". Crie `paletas/ui_vanilla.toml` com os tons de `movement_keys`, **não aprovada**. `stealthcover_player.bbmodel` vai em modelos ignorados (é rig de animação).
*Aceite:* `python3 tools/arte-kit/arte.py verificar --tudo` sai 0 após o usuário aprovar `DIRECAO.md` e `arte.toml`. Nenhum PNG mudou.

**F4. Gradle** (Sonnet). Em `build.gradle`, tarefas `verificarArte` e `verificarPoses` (Exec, `python3 -B`), com `inputs` declarados e marcador em `build/` para ficarem `UP-TO-DATE`; `check.dependsOn` das duas. `verificarPoses` usa o `verificar_poses.py` existente **sem alterá-lo**. Adicione `python3` ao `shell.nix`.
*Aceite:* `build` verde; a segunda execução não repete os 48 s. Numa cópia temporária, trocar um pixel de PNG legado e entortar uma pose fazem cada tarefa falhar. `runClient` e `compileJava` não dependem delas.

**F5. Hooks** (Opus). `hook.py` e `.claude/settings.json`, **mantendo os três hooks atuais**. Use a forma exec, porque o caminho tem espaço: `"command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/tools/arte-kit/arte.py", "hook", "pre|pos|parar"]`. Se a versão instalada não aceitar `args`, use a forma shell com aspas. Timeout de 20 s.
*Aceite:* testes alimentam JSON por stdin para: nada mudou (silêncio, < 150 ms), ficha ruim, mesma falha 1×/2×/3×, `Stop` normal e com `stop_hook_active`, sessão que não tocou em arte, erro interno. Depois, prova ao vivo com uma ficha ruim descartável. Com Blockbench fechado nada quebra.

**F6. Regras 3D** (Opus). `regras3d.py` com M01–M07.
*Aceite:* um caso bom e um ruim por regra; M01 e M02 com zero reprovação nos 309 modelos vanilla; M05–M07 ajustadas pela mesma calibração. Um `.bbmodel` com textura de 16 px e UV de 64 reprova em M05.

**F7. Agentes e documentação** (Sonnet). A partir de `modelos/`:
- `.claude/agents/arte-produtor.md` (`model: opus`, `effort: high`, `skills: [stealthcover-textures]`, ferramentas Read, Edit, Write, Bash; **sem** `mcp__blockbench__*`: a fonte da textura é a ficha, e PNG pintado fora dela é barrado pela C01. Só acrescente essas ferramentas se o usuário pedir) e `.claude/agents/arte-inspetor.md` (`model: opus`, `effort: high`, `tools: Read`). Confirme que `Read` mostra PNG ao subagente.
- Reescreva `.claude/skills/stealthcover-textures/SKILL.md` com o ciclo: ler `DIRECAO.md` → ficha → `compilar` → corrigir B → `prancha` → inspetor → usuário → `promover`.
- `CLAUDE.md`: troque a regra 5 ("art specs are not defined yet"), some `tools/arte-kit` e `arte/` à tabela e o comando `verificar` a "Commands". Não duplique as regras ali.
- `docs/texturas/README.md`: a seção "Regras artísticas" passa a apontar para `arte/DIRECAO.md`. Mantenha os geradores até os placeholders saírem; `verificar.py` vira chamada a C04.
- Atualize a memória `textures-single-folder` (a direção agora existe).
- README do kit: instalar e atualizar (`git subtree pull`) em outro mod.
*Aceite:* ensaio completo com um item descartável, do brief à prancha, **sem promover**, feito pelo `arte-produtor`. Apague o ensaio no fim.

**Parada obrigatória:** ao fim da F7, pergunte ao usuário se quer criar o remoto `mc-arte-kit` no GitHub (não há `gh`; ele cria, você configura o `origin` SSH) e se pode fazer push.

## Verificação final

1. `cd ~/projetos/mc-arte-kit && python3 -m unittest` verde, e nenhuma ocorrência de `stealthcover` no kit.
2. `nix-shell --run './gradlew build --console=plain 2>&1 | tail -n 35'` com `BUILD SUCCESSFUL`.
3. Portabilidade: `arte.py instalar` numa pasta vazia com outro modid, seguido de `verificar --tudo`, funciona sem editar o kit.
4. Sabotagem em cópia temporária: cor fora da paleta, alfa 128, PNG colado direto em `textures/` e `DIRECAO.md` alterado. Cada um é barrado com o ID certo.
5. `git diff --stat` mostra **zero** mudança em `textures/`, `player_animations/` e `src/main/java`.
6. `runClient` abre, `latest.log` sem ERROR/FATAL do mod e captura de tela do HUD igual à atual (memória `verify-client-after-every-change`).

## Etapa seguinte (não executar agora)

Trocar os placeholders usando o kit: aprovar `ui_vanilla`; redesenhar a tecla V com âncora em `movement_keys` e `SCALE` inteiro em `CoverIndicator.java`; setas em 16 quadros em `SuspicionHud.java`. Atenção: o enchimento amarelo hoje recorta linhas do sprite **antes** de girar; com quadros prontos isso não funciona, e será preciso gerar níveis de enchimento por quadro. O pulso e o anel também usam escala não inteira.
