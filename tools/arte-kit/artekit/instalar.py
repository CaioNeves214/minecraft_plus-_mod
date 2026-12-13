"""`arte.py instalar`: cria a pasta `arte/` de um mod a partir de `modelos/`, sem sobrescrever nada."""

import glob
import hashlib
import re
from pathlib import Path

from . import calibrar
from .config import CAMINHOS_PADRAO, ConfigErro

MODELOS = Path(__file__).resolve().parent.parent / "modelos"
RE_MODID = re.compile(r"^[a-z][a-z0-9_]*$")
INVENTARIO = ("# Texturas e sprites do mod\n\n## Inventário\n\nUma linha por textura publicada em `textures/`.\n\n"
              "| Arquivo (dentro de `textures/`) | Tamanho | Usada em | Como é gerada |\n"
              "| :--- | :--- | :--- | :--- |\n")


def _bloco_legado(texturas, motivo):
    blocos = []
    for png in sorted(p for p in texturas.rglob("*") if p.suffix.lower() == ".png"):
        sha = hashlib.sha256(png.read_bytes()).hexdigest()
        blocos.append(f'[[legado]]\narquivo = "{png.relative_to(texturas).as_posix()}"\nsha256 = "{sha}"\n'
                      f'motivo = "{motivo}"\n')
    return "\n".join(blocos) if blocos else "# (nenhum PNG anterior ao kit)"


def instalar(raiz, modid, legado_motivo=None, jar=None):
    """Devolve linhas `criado | mantido | aviso: caminho`. Arquivo que já existe nunca é tocado."""
    if not RE_MODID.match(modid):
        raise ConfigErro("(modid)", modid, "use a-z, 0-9 e _, começando por letra")
    raiz = Path(raiz).resolve()
    if not raiz.is_dir():
        raise ConfigErro("(raiz)", str(raiz), "pasta não existe")
    if "\n" in (legado_motivo or "") or '"' in (legado_motivo or ""):
        raise ConfigErro("(legado)", "motivo", "uma linha, sem aspas")
    saida = []

    def gravar(rel, texto):
        alvo = raiz / rel
        if alvo.exists():
            saida.append(f"mantido  | {rel}")
            return False
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(texto, encoding="utf-8", newline="\n")
        saida.append(f"criado   | {rel}")
        return True

    texturas = raiz / f"src/main/resources/assets/{modid}/textures"
    legado = _bloco_legado(texturas, legado_motivo) if legado_motivo and texturas.is_dir() else \
        "# [[legado]]: arquivo, sha256, motivo (rode `arte.py instalar --legado MOTIVO` antes de ter ficha)"
    modelo = (MODELOS / "arte.toml").read_text(encoding="utf-8")
    gravar("arte/arte.toml", modelo.replace("@MODID@", modid).replace("@LEGADO@", legado))
    gravar("arte/DIRECAO.md", (MODELOS / "DIRECAO.md").read_text(encoding="utf-8"))
    for pasta in ("arte/fichas", "arte/paletas", "arte/modelos"):
        (raiz / pasta).mkdir(parents=True, exist_ok=True)
        gravar(f"{pasta}/.gitkeep", "")
    gravar(CAMINHOS_PADRAO["inventario"], INVENTARIO)
    for agente in sorted((MODELOS / "agentes").glob("*.md")):
        gravar(f".claude/agents/{agente.name}", agente.read_text(encoding="utf-8").replace("@MODID@", modid))
    gravar(f".claude/skills/{modid}-textures/SKILL.md",
           (MODELOS / "skill/SKILL.md").read_text(encoding="utf-8").replace("@MODID@", modid))

    van = raiz / CAMINHOS_PADRAO["vanilla"]
    if van.exists():
        saida.append(f"mantido  | {CAMINHOS_PADRAO['vanilla']}")
    else:
        achados = sorted(glob.glob(str(jar) if jar else str(raiz / CAMINHOS_PADRAO["jar_vanilla"])))
        if achados:
            calibrar.escrever(calibrar.calibrar(achados[-1]), van)
            saida.append(f"criado   | {CAMINHOS_PADRAO['vanilla']} (calibrado com {Path(achados[-1]).name})")
        else:
            saida.append(f"aviso    | {CAMINHOS_PADRAO['vanilla']} não criado: nenhum jar de recursos vanilla; "
                         "rode `arte.py calibrar --jar JAR`")
    return saida
