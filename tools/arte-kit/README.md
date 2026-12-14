# mc-arte-kit

Kit de direção de arte para mods de Minecraft: regras, validador, hooks e agentes que
barram textura ou modelo fora do padrão. Só usa a biblioteca padrão do Python (3.11+).

Estado: **F7 (agentes e documentação)**. Regras 2D e 3D, hooks, instalador e agentes prontos.

Este repositório não pode citar nenhum mod específico. O que é de um mod (paletas, fichas,
direção de arte, configuração) fica na pasta `arte/` do próprio mod.

## Conceito

A textura é **texto**: uma *ficha* (`.toml`) com uma grade de símbolos, e cada símbolo aponta
para um tom de uma rampa da *paleta* da família (`metal.3` = 3º tom, do escuro ao claro).
Cor fora da paleta e pixel fora da grade não existem por construção. `.` é transparente.

## Comandos

```bash
python3 tools/arte-kit/arte.py instalar --modid ID [--legado MOTIVO]   # cria arte/ no mod; nunca sobrescreve
python3 arte.py compilar arte/fichas/item/exemplo.toml     # ficha -> PNG(s) em build/arte/compilado
python3 arte.py decompor x.png --id item/x --perfil item --saida DIR   # PNG -> ficha + paleta
python3 arte.py calibrar [--jar JAR] [--saida arte/vanilla.json]       # mede o vanilla (só estatísticas)
python3 arte.py compilar FICHA --rascunho      # resource pack em run/resourcepacks/arte-rascunho (F3+T no jogo)
python3 arte.py verificar --tudo               # todas as regras; sai 1 se alguma bloquear
python3 arte.py verificar item/exemplo         # só a ficha, a paleta dela e os PNGs que ela gera
python3 arte.py verificar x.png --perfil item [--familia ferro]        # PNG solto, sem ficha
python3 arte.py verificar arte/modelos/x.bbmodel                       # um modelo 3D (.bbmodel ou JSON do jogo)
python3 arte.py prancha item/exemplo [--cega]  # folha de contato em build/arte/pranchas
python3 arte.py aprovar direcao config ferro item/exemplo              # só com o sim do usuário
python3 arte.py promover item/exemplo          # único caminho até textures/
```

`compilar` gera, conforme a ficha: um PNG; uma tira vertical + `.png.mcmeta` (`[animacao]`);
um PNG por variante (`<id>_<variante>`); 16 PNGs `<id>_dir00..15` (`[direcoes]`).

### Ciclo de entrega

1. **Ficha** em `arte/fichas/<id>.toml`; o caminho tem de bater com o `id`.
2. **`verificar`** até não sobrar bloqueio. Cada linha é `ID | local | medido | esperado | como corrigir`.
3. **`prancha`**: a peça a 8× sobre três fundos, silhueta, escalas da GUI, mosaico (bloco), demais saídas e
   âncoras vanilla. Com `--cega`, a peça entre 3 âncoras em posição sorteada; a resposta fica em
   `build/arte/gabaritos/` e não deve ser mostrada a quem inspeciona.
4. **`aprovar`** grava na trava `arte/aprovados.lock`. O usuário aprova a direção, o `arte.toml`, cada paleta e
   **uma peça de referência por família**. Mudou o arquivo, ou os pixels da referência, a aprovação cai.
5. **`promover`** recusa qualquer bloqueio; depois grava os PNGs (e `.mcmeta`) e a linha do inventário.

Para trocar um PNG `[[legado]]`, apague a entrada do `arte.toml` e aprove o arquivo de novo antes de promover.

### Regras

O catálogo está em `artekit/regras2d.py` (`CATALOGO`): **P** pixels, **R** paletas, **C** contrato do
repositório. `ERRO` é arquivo que nem dá para avaliar, e sempre bloqueia.

- Os limites de P06 a P11 vêm das amostras de `vanilla.json`, pela `categoria_vanilla` do perfil (p95 ou p5).
- `[severidade]` no `arte.toml` troca `A` (avisa) e `B` (bloqueia). O kit recusa `B` em regra estatística que
  reprove mais de 1% da categoria vanilla, e recusa rebaixar regra C.
- `[[excecao]]` na ficha só perdoa aviso. Exceção para regra que bloqueia é `ERRO`.
- P12 ignora bloco cheio e variantes da mesma ficha. P13 compara com as **outras** peças da família, a partir de 5.
- R03 não compara paletas que declaram o mesmo `bioma`.
- Paleta nunca aprovada só avisa enquanto nenhum PNG publicado a usa.

### Modelos 3D

`verificar` lê os `.bbmodel` de `arte/modelos/` e os JSONs de `assets/<modid>/models/`. As regras **M** estão em
`artekit/regras3d.py`; a leitura e as medidas, em `artekit/modelo3d.py`.

| ID | Vale para | Regra |
| :--- | :--- | :--- |
| M01 | bloco, item | cubo dentro de -16..32, já com o inflate |
| M02 | bloco, item | rotação em 0, ±22,5 ou ±45, num eixo só (limite do 1.21.1) |
| M03 | entidade | nomes de osso únicos e válidos; hierarquia do contrato `[ossos.*]` |
| M04 | todos | nenhuma malha (nem loader `:obj`) |
| M05 | todos | 1 texel por unidade, pelo tamanho **real** da textura; folga de 12% (a cruz de planta vanilla) |
| M06 | todos | faces no mesmo plano que se cobrem; em entidade, também UV sobreposto e `inflate` sem motivo |
| M07 | bloco, item | até 9 cubos (p95 vanilla) |

M01 a M04 bloqueiam; M05 a M07 avisam. Bloco é todo JSON e o formato `java_block` do Blockbench; o resto é
entidade. Modelo vanilla de entidade vive no código, não no jar, por isso não há M07 para ela. Textura de fora
do mod, ou ainda sem PNG, conta como 16 px na M05.

A **ficha de modelo** é opcional: `arte/modelos/<caminho>.toml`, com o caminho do `.bbmodel` ou do JSON
(`models/block/x.json` usa `arte/modelos/block/x.toml`).

```toml
ossos = "humanoide"                          # contrato [ossos.humanoide] do arte.toml, ou "livre"
uv_compartilhado = [["perna_d", "perna_e"]]  # cubos que dividem o mesmo UV de propósito
[inflate]
chapeu = "camada externa da cabeça"          # cubo = motivo
[[excecao]]                                  # só perdoa aviso
regra = "M07"
motivo = "..."
```

### `arte.toml`

```toml
[mod]
id = "meumod"
[caminhos]                       # todos opcionais; ver CAMINHOS_PADRAO em artekit/config.py
java = "src/main/java/com/exemplo/meumod"   # base do campo [desenho].java das fichas
[gui]
escalas = [1, 2, 3, 4]           # tamanhos mostrados na prancha
[perfis.item]
tamanho = [16, 16]               # de um quadro; sem o campo, qualquer tamanho
alfa_parcial = false
categoria_vanilla = "item"       # item, block, entity, gui_hud ou mob_effect
# max_cores = 25                 # troca o p99 do vanilla na P06
[modelos]
ignorar = ["docs/rig.bbmodel"]   # caminhos a partir da raiz; `*` vale
[ossos.humanoide]                # contrato de ossos: osso = pai ("" = raiz)
body = ""
head = "body"
[[legado]]
arquivo = "gui/velho.png"
sha256 = "..."
motivo = "placeholder"
```

O inventário é uma tabela Markdown que começa com `| Arquivo` e tem linhas `` | `gui/x.png` | 16×16 | ... | ``.
Uma linha `` `gui/x_dir00..15.png` `` vale pelas 16 direções.

### 16 direções

`quadro i` = peça girada `i × 22,5°` no sentido horário. Com `luz = "neutra"` e a base de 0°
simétrica, bastam 3 `[[quadro]]` (0°, 22,5°, 45°): os 13 restantes saem por espelho e giro
de 90°, que preservam a grade (o giro leva o quadro `i` ao `i+4`). Com luz direcional ou forma
assimétrica, desenhe os 16. Rotação livre de pixel art é proibida.

### Medidas (`artekit/medidas.py`)

Cores = RGB distintos entre os pixels com alfa > 0. Órfão = pixel opaco cuja cor difere da de
todos os 8 vizinhos; `orfaos` é a fração de opacos. Contraste = máx − mín da luminância
(Rec. 709). Luz = luminância da metade superior esquerda − inferior direita. Percentis são
*nearest-rank*. Travesseiro, banding, emenda e IoU estão definidos no topo do módulo. Essas definições reproduzem a tabela de calibração do plano.

## Testes

```bash
python3 -m unittest                                   # sintéticos; os do vanilla são pulados
ARTE_MOD_DIR=/caminho/do/mod python3 -m unittest      # inclui tabela vanilla, ida e volta de 605 itens
                                                      # e a prova de que nenhuma regra barra o vanilla
                                                      # (texturas e os 309 modelos)
# ou ARTE_VANILLA_JAR=/caminho/do/client-extra.jar
```

## Agentes e skill

`instalar` também cria, sem sobrescrever, a partir de `modelos/agentes/` e `modelos/skill/`:

- `.claude/agents/arte-produtor.md`: Opus, effort high (no mesmo pedido e effort, o Sonnet ficou bem abaixo); Read, Edit, Write, Bash; skill `<modid>-textures`. Produz 2D pela ficha, **sem Blockbench**.
- `.claude/agents/arte-inspetor.md`: Opus, effort high; só `Read`. Recebe apenas a prancha `--cega` e responde JSON `{"destoa", "regiao", "motivo", "confianca"}`; o parecer só avisa.
- `.claude/skills/<modid>-textures/SKILL.md`: o ciclo ler direção, ficha, `verificar`, `prancha`, inspetor, usuário, `promover`.

`@MODID@` nos modelos vira o id do mod. Depois de instalar, ajuste a skill ao mod (inventário, lang, scripts antigos).

## Instalar em outro mod

```bash
git remote add arte-kit <url-ou-caminho-do-repo-do-kit>        # uma vez
git subtree add --prefix tools/arte-kit arte-kit main --squash
python3 tools/arte-kit/arte.py instalar --modid meu_mod [--legado placeholder]
python3 tools/arte-kit/arte.py verificar --tudo                # só C03 reclama, até o usuário aprovar
python3 tools/arte-kit/arte.py aprovar direcao config          # com o sim do usuário
```

Depois ligue o `python3 -B tools/arte-kit/arte.py hook pre|pos|parar` em `.claude/settings.json` (PreToolUse,
PostToolUse e Stop) e uma tarefa Gradle que rode `verificar --tudo` no `check`.

## Atualizar

Edite **só** no repositório do kit (testes: `python3 -m unittest`), faça commit e, no mod:

```bash
git subtree pull --prefix tools/arte-kit arte-kit main --squash
```

Arquivos já instalados (`arte/`, `.claude/`) não são tocados; compare com `modelos/` à mão se quiser as novidades.
