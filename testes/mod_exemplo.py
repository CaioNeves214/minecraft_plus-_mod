"""Um mod mínimo em pasta temporária, com vanilla.json sintético, para testar regras e ciclo."""

import json
import shutil
import tempfile
from pathlib import Path

from artekit import entrega
from artekit.config import carregar_config
from artekit.png import gravar_png

ARTE = '''[mod]
id = "exemplo"
[perfis.item]
tamanho = [16, 16]
[perfis.item_vidro]
tamanho = [16, 16]
alfa_parcial = true
categoria_vanilla = "item"
[perfis.bloco]
tamanho = [16, 16]
categoria_vanilla = "block"
'''

PALETA = '''resumo = "teste"
[rampas]
metal = ["#181410", "#5c4e44", "#8a7c70", "#b4aca0", "#dcdad0"]
vidro = ["#6a86c8", "#8ab0e0", "#b4dcf4"]
[alfa]
vidro = 128
'''

SIMBOLOS = {"a": "metal.1", "b": "metal.2", "c": "metal.3", "d": "metal.4", "e": "metal.5", "v": "vidro.2"}

# Gema 16x16: contorno escuro, luz em cima à esquerda, sombra embaixo à direita. Passa em tudo.
GEMA = """
................
................
.....aaaaaa.....
....addeccca....
...addeeccbba...
..addeeccccbba..
..adeecccccbba..
..adeccccccbba..
..adccccccbbba..
...accccccbba...
....acccbbba....
.....acbbba.....
......abba......
.......aa.......
................
................
""".strip()

INVENTARIO = "# Inventário\n\n| Arquivo | Tamanho | Usada em | Como é gerada |\n| :--- | :--- | :--- | :--- |\n\nFim.\n"


def vanilla():
    """100 amostras por medida; os limites ficam em números redondos."""
    amostras = {
        "cores": [5] * 94 + [10] * 2 + [12] * 3 + [30],              # p95 = 10, p99 = 12
        "orfaos": [0.0] * 94 + [0.2] + [0.5] * 5,                           # p95 = 0,2
        "contraste": [10.0] * 4 + [50.0] + [120.0] * 95,             # p5 = 50
        "ocupacao": [.05] * 4 + [.15] + [.45] * 90 + [.75] + [1.0] * 4,
        "luz": [-40.0] * 4 + [-20.0] + [15.0] * 95,                  # p5 = -20; mediana absoluta = 15
        "travesseiro": [.2] * 94 + [.8] + [.9] * 5,                      # p95 = 0,8
        "banding": [0.0] * 94 + [.1] + [.3] * 5,
        "emenda": [],
    }
    bloco = dict(amostras, ocupacao=[1.0] * 100, emenda=[.8] * 94 + [1.7] + [2.5] * 5)
    return {"categorias": {"item": {"n": 100, "amostras": amostras}, "block": {"n": 100, "amostras": bloco}},
            "modelos": {"n": 100, "amostras": {                      # M07: p95 = 9; M06: p95 = 0
                "cubos": [2] * 94 + [9] + [14] * 5, "estiramento": [1.0] * 90 + [2.0] * 10,
                "coplanares": [0.0] * 95 + [64.0] * 5}}}


def texto_ficha(grade=GEMA, fid="item/gema", perfil="item", familia="ferro", luz="topo-esquerda", extra="",
                simbolos=None, ancoras="[]"):
    grades = [grade] if isinstance(grade, str) else grade
    simb = "".join(f'{k} = "{v}"\n' for k, v in (simbolos or SIMBOLOS).items())
    return (f'id = "{fid}"\nperfil = "{perfil}"\nfamilia = "{familia}"\nuso = "teste"\nluz = "{luz}"\nancoras = {ancoras}\n'
            f'{extra}\n[simbolos]\n{simb}' + "".join(f'\n[[quadro]]\ngrade = """\n{g}\n"""\n' for g in grades))


class Mod:
    """Pasta de um mod. `aprovado`: direção, configuração e paleta já na trava."""

    def __init__(self, aprovado=True):
        self.raiz = Path(tempfile.mkdtemp(prefix="arte_teste_")).resolve()
        self.escrever("arte/arte.toml", ARTE)
        self.escrever("arte/DIRECAO.md", "# Direção\n")
        self.escrever("arte/paletas/ferro.toml", PALETA)
        self.escrever("arte/vanilla.json", json.dumps(vanilla()))
        self.escrever("docs/texturas/README.md", INVENTARIO)
        if aprovado:
            for alvo in ("direcao", "config", "ferro"):
                self.aprovar(alvo)

    def apagar(self):
        shutil.rmtree(self.raiz)

    def escrever(self, rel, conteudo):
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(conteudo if isinstance(conteudo, bytes) else conteudo.encode("utf-8"))
        return p

    def acrescentar(self, rel, texto):
        p = self.raiz / rel
        p.write_text(p.read_text(encoding="utf-8") + texto, encoding="utf-8")

    def ficha(self, **k):
        fid = k.get("fid", "item/gema")
        self.escrever(f"arte/fichas/{fid}.toml", texto_ficha(**k))
        return fid

    def png(self, nome, img):
        return self.escrever(f"src/main/resources/assets/exemplo/textures/{nome}", gravar_png(img))

    def textura(self, nome):
        return self.raiz / "src/main/resources/assets/exemplo/textures" / nome

    @property
    def cfg(self):
        return carregar_config(self.raiz / "arte/arte.toml")

    @property
    def projeto(self):
        return entrega.Projeto(self.cfg)

    def aprovar(self, alvo):
        return entrega.aprovar(self.projeto, alvo)

    def promover(self, alvo="item/gema"):
        return entrega.promover(self.projeto, alvo)

    def entregar(self, **k):
        """Ficha aprovada e publicada."""
        fid = self.ficha(**k)
        self.aprovar(fid)
        self.promover(fid)
        return fid

    def regras(self, *alvos, severidade=None):
        """IDs achados, ordenados e sem repetição."""
        p = self.projeto
        achados = p.verificar([p.resolver(a) for a in alvos] if alvos else None)
        return sorted({a.regra for a in achados if severidade in (None, a.severidade)})
