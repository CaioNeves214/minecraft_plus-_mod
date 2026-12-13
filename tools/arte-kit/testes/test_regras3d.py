"""Um caso bom e um ruim por regra M, e o aceite contra os modelos vanilla."""

import base64
import json
import math
import unittest
import zipfile
from collections import Counter
from pathlib import Path

from artekit import calibrar, entrega
from artekit import modelo3d as m3
from artekit import regras2d as r2
from artekit import regras3d as r3
from artekit.config import ConfigErro, FichaModelo
from artekit.png import Imagem, gravar_png
from testes.ajuda import jar_vanilla
from testes.mod_exemplo import ARTE, Mod, vanilla

LADOS = ("north", "south", "east", "west", "up", "down")
CONTRATO = '[ossos.bicho]\ncorpo = ""\ncabeca = "corpo"\n'


def png(largura, altura=None):
    altura = altura or largura
    return gravar_png(Imagem(largura, altura, [(90, 90, 90, 255)] * (largura * altura)))


def elemento(de, ate, uv=None, lados=LADOS, textura="#t", **k):
    """Elemento de JSON do jogo; sem `uv`, o jogo deduz da posição."""
    face = {"texture": textura} | ({"uv": uv} if uv else {})
    return {"from": de, "to": ate, "faces": {l: dict(face) for l in lados}, **k}


def faces_justas(tam, canto=(0, 0), textura=0):
    """UV por face com densidade 1, empilhado a partir de `canto`."""
    (x, y, z), (u, v), out = tam, canto, {}
    for lado, (w, h) in {"north": (x, y), "south": (x, y), "east": (z, y), "west": (z, y), "up": (x, z), "down": (x, z)}.items():
        out[lado] = {"uv": [u, v, u + w, v + h], "texture": textura}
        u += w
    return out


def cubo_bb(nome, de, ate, canto=(0, 0), **k):
    tam = [b - a for a, b in zip(de, ate)]
    return {"name": nome, "uuid": nome, "type": "cube", "from": de, "to": ate, "faces": faces_justas(tam, canto), **k}


def bbmodel(elementos, formato="modded_entity", outliner=None, px=64, uv=64, grupos=None):
    """`outliner`: [(osso, [filhos])]; um filho é nome de cubo ou outra tupla."""
    def no(f):
        return f if isinstance(f, str) else {"name": f[0], "uuid": "g" + f[0], "origin": [0, 0, 0], "children": [no(x) for x in f[1]]}
    d = {"meta": {"format_version": "4.10", "model_format": formato, "box_uv": False}, "resolution": {"width": uv, "height": uv},
         "elements": elementos, "outliner": [no(f) for f in outliner or []],
         "textures": [{"uuid": "t", "uv_width": uv, "uv_height": uv, "width": uv, "height": uv,  # mente: vale o PNG
                       "source": "data:image/png;base64," + base64.b64encode(png(px)).decode()}]}
    return d | ({"groups": grupos} if grupos else {})


class ComMod(unittest.TestCase):
    def setUp(self):
        self.mod = Mod()
        self.addCleanup(self.mod.apagar)

    def bloco(self, *elementos, nome="block/x", **k):
        """Regras que o JSON de modelo reprova."""
        return self.regras(self.mod.escrever(f"src/main/resources/assets/exemplo/models/{nome}.json",
                                             json.dumps({"textures": {"t": "exemplo:block/t"}, "elements": list(elementos)} | k)))

    def bb(self, *a, ficha="", nome="bicho", **k):
        """Regras que o .bbmodel reprova, com a ficha de modelo opcional."""
        if ficha:
            self.mod.escrever(f"arte/modelos/{nome}.toml", ficha)
        return self.regras(self.mod.escrever(f"arte/modelos/{nome}.bbmodel", json.dumps(bbmodel(*a, **k))))

    def regras(self, arq):
        p = self.mod.projeto
        self.achados = p.verificar([p.resolver(str(arq))])
        return [a.regra for a in self.achados]

    def config(self, texto):
        self.mod.escrever("arte/arte.toml", ARTE + texto)


class TestM(ComMod):
    def test_toda_regra_m_tem_teste_aqui(self):
        texto = Path(__file__).read_text(encoding="utf-8")
        for regra in (r for r in r2.CATALOGO if r.startswith("M")):
            self.assertRegex(texto, rf"def test_{regra.lower()}_", regra)

    def test_m01_limites(self):
        self.assertEqual(self.bloco(elemento([-16, 0, 0], [0, 16, 16], [0, 0, 16, 16])), [])
        self.assertEqual(self.bloco(elemento([0, 0, 0], [16, 33, 16], lados=())), ["M01"])
        self.assertEqual(self.bloco(elemento([-17, 0, 0], [16, 16, 16], lados=())), ["M01"])
        self.assertTrue(self.achados[0].bloqueia)
        self.assertIn("-17", self.achados[0].medido)
        # no Blockbench o inflate conta; em entidade não há esse limite
        grande = cubo_bb("a", [0, 0, 0], [32, 32, 32], inflate=.5)
        grande["faces"] = {}
        self.assertEqual(self.bb([grande], formato="java_block", ficha='[inflate]\na = "teste"\n'), ["M01"])
        self.assertEqual(self.bb([grande], ficha='[inflate]\na = "teste"\n'), [])

    def test_m02_rotacao(self):
        def com(**rot):
            return self.bloco(elemento([0, 0, 0], [4, 4, 4], lados=(), rotation={"origin": [8, 8, 8], **rot}))
        for ok in (-45, -22.5, 0, 22.5, 45):
            self.assertEqual(com(axis="y", angle=ok), [], ok)
        for ruim in (30, 90, -22):
            self.assertEqual(com(axis="y", angle=ruim), ["M02"], ruim)
        self.assertEqual(com(x=10, y=20), ["ERRO"])  # sintaxe de versões novas: o 1.21.1 não lê

        def girado(formato, *rotacao):
            return self.bb([cubo_bb("a", [0, 0, 0], [4, 4, 4], rotation=rotacao)], formato=formato, uv=16, px=16, nome=formato)
        self.assertNotIn("M02", girado("java_block", 0, 45, 0))
        self.assertIn("M02", girado("java_block", 22.5, 45, 0))
        self.assertIn("M02", girado("java_block", 0, 10, 0))
        self.assertNotIn("M02", girado("modded_entity", 22.5, 10, 0))

    def test_m03_contrato(self):
        self.config(CONTRATO)
        c = [cubo_bb("a", [0, 0, 0], [4, 4, 4])]
        declara = 'ossos = "bicho"\n'
        self.assertEqual(self.bb(c, outliner=[("corpo", ["a", ("cabeca", [])])], ficha=declara), [])
        self.assertEqual(self.bb(c, outliner=[("corpo", ["a", ("cabeca", []), ("enfeite", [])])]), [])  # osso a mais pode
        self.assertEqual(self.bb(c, outliner=[("corpo", ["a", ("Cabeca", [])])]), ["M03"])
        self.assertIn("Cabeca", self.achados[0].medido)
        self.assertEqual(self.bb(c, outliner=[("corpo", ["a"]), ("cabeca", [])]), ["M03"])
        self.assertTrue(self.achados[0].bloqueia)
        self.assertEqual(self.bb(c, ficha='ossos = "outro"\n', outliner=[("corpo", ["a"])]), ["M03"])

    def test_m03_sem_contrato_so_avisa(self):
        c, o = [cubo_bb("a", [0, 0, 0], [4, 4, 4])], [("corpo", ["a"])]
        self.assertEqual(self.bb(c, outliner=o), [])  # o mod não tem contratos
        self.config(CONTRATO)
        self.assertEqual(self.bb(c, outliner=o), ["M03"])
        self.assertFalse(self.achados[0].bloqueia)
        self.assertEqual(self.bb(c, outliner=o, ficha='ossos = "livre"\n'), [])

    def test_m03_nomes(self):
        c = [cubo_bb("a", [0, 0, 0], [4, 4, 4])]
        self.assertEqual(self.bb(c, outliner=[("perna", ["a"]), ("perna", [])]), ["M03"])
        self.assertEqual(self.bb(c, outliner=[("perna direita", ["a"])]), ["M03"])
        # em bloco o grupo só organiza
        self.assertEqual(self.bb(c, formato="java_block", px=16, uv=16, outliner=[("perna direita", ["a"])], nome="b"), [])

    def test_m04_malha(self):
        malha = {"name": "bola", "uuid": "m", "type": "mesh", "vertices": {}, "faces": {}}
        a = cubo_bb("a", [0, 0, 0], [4, 4, 4])
        self.assertEqual(self.bb([a, {"name": "ponto", "uuid": "l", "type": "locator"}]), [])
        self.assertEqual(self.bb([a, malha]), ["M04"])
        self.assertTrue(self.achados[0].bloqueia)
        self.assertEqual(self.bloco(loader="neoforge:obj", model="exemplo:models/x.obj"), ["M04"])

    def test_m05_textura_de_16_num_uv_de_64(self):
        cubo = [cubo_bb("a", [0, 0, 0], [8, 8, 8])]
        self.assertEqual(self.bb(cubo, px=64, uv=64), [])
        self.assertEqual(self.bb(cubo, px=16, uv=64), ["M05"])  # o UV sozinho diria que está certo
        self.assertIn("0.25 x 0.25 (6 de 6", self.achados[0].medido)
        self.assertFalse(self.achados[0].bloqueia)
        self.assertEqual(self.bb(cubo, px=128, uv=64), ["M05"])

    def test_m05_bloco(self):
        tex = self.mod.textura("block/t.png")
        self.mod.png("block/t.png", Imagem(16, 16, [(90, 90, 90, 255)] * 256))
        self.assertEqual(self.bloco(elemento([0, 0, 0], [8, 4, 8])), [])  # UV deduzido
        self.assertEqual(self.bloco(elemento([0, 0, 0], [8, 8, 8], [0, 0, 16, 16])), ["M05"])
        self.assertEqual(self.bloco(elemento([.8, 0, 8], [15.2, 16, 8], [0, 0, 16, 16], ("north", "south"))), [])  # cruz
        giro = elemento([0, 0, 8], [8, 4, 8], [0, 0, 4, 8], ("north",))
        self.assertEqual(self.bloco(giro), ["M05"])
        giro["faces"]["north"]["rotation"] = 90
        self.assertEqual(self.bloco(giro), [])
        tex.write_bytes(png(32))
        self.assertEqual(self.bloco(elemento([0, 0, 0], [8, 8, 8])), ["M05"])
        tex.write_bytes(png(16, 64))  # quatro quadros de animação
        self.assertEqual(self.bloco(elemento([0, 0, 0], [8, 8, 8])), [])

    def test_m05_textura_do_filho_no_molde_do_pai(self):
        self.mod.png("block/grande.png", Imagem(32, 32, [(90, 90, 90, 255)] * 1024))
        self.assertEqual(self.bloco(elemento([0, 0, 0], [8, 8, 40], textura="#all"), nome="block/molde"), ["M01"])
        filho = self.mod.escrever("src/main/resources/assets/exemplo/models/block/filho.json",
                                  '{"parent": "exemplo:block/molde", "textures": {"all": "exemplo:block/grande"}}')
        self.assertEqual(self.regras(filho), ["M05"])  # a M01 é do molde, não do filho

    def test_m05_uv_de_caixa_sem_uv_nas_faces(self):
        c = cubo_bb("a", [0, 0, 0], [8, 8, 8], uv_offset=[0, 0], box_uv=True)
        c["faces"] = {l: {"texture": 0} for l in LADOS}
        self.assertEqual(self.bb([c]), [])
        self.assertEqual(self.bb([c], px=16), ["M05"])

    def test_m06_coplanares(self):
        a = elemento([0, 0, 0], [8, 8, 8])
        self.assertEqual(self.bloco(a, elemento([8, 0, 0], [16, 8, 8])), [])          # encostados
        self.assertEqual(self.bloco(a, elemento([4, 0, 4], [12, 6, 12])), ["M06"])    # dividem a base
        self.assertIn("16 unidades", self.achados[0].medido)
        self.assertEqual(self.bloco(a, elemento([4, 1, 4], [12, 6, 12])), [])          # atravessa sem face comum
        self.assertEqual(self.bloco(a, elemento([4, 0, 4], [12, 6, 12], lados=("up",))), [])  # face apagada

    def test_m06_coplanares_com_rotacao(self):
        giro = {"origin": [8, 0, 8], "axis": "y", "angle": 45}
        a = elemento([4, 0, 4], [12, 4, 12], lados=("up",))
        self.assertEqual(self.bloco(a, elemento([4, 0, 4], [12, 4, 12], lados=("up",), rotation=giro)), ["M06"])
        octogono = 2 * (math.sqrt(2) - 1) * 64  # área comum de um quadrado com ele mesmo girado 45 graus
        (par,) = m3.coplanares(m3.de_json({"elements": [a, elemento([4, 0, 4], [12, 4, 12], lados=("up",), rotation=giro)]}).cubos)
        self.assertAlmostEqual(par[0], octogono, 6)
        lado = [elemento([4, 0, 4], [12, 4, 12], lados=("north",), rotation=r) for r in ({**giro, "angle": 0}, giro)]
        self.assertEqual(self.bloco(*lado), [])

    def test_m06_osso_girado(self):
        """O osso (formato 5: dados em `groups`) tira o cubo do plano do outro."""
        cubos = [cubo_bb("a", [0, 0, 0], [8, 8, 8]), cubo_bb("b", [0, 0, 0], [8, 8, 8], (0, 20))]
        o = [("um", ["a"]), ("dois", ["b"])]
        self.assertEqual(self.bb(cubos, outliner=o), ["M06"])
        grupos = [{"name": n, "uuid": "g" + n, "origin": [0, 0, 0], "rotation": r} for n, r in (("um", [0, 0, 0]), ("dois", [20, 30, 0]))]
        self.assertEqual(self.bb(cubos, outliner=o, grupos=grupos), [])

    def test_m06_uv_sobreposto(self):
        cubos = [cubo_bb("perna_d", [0, 0, 0], [4, 8, 4]), cubo_bb("perna_e", [6, 1, 0], [10, 9, 4])]
        self.assertEqual(self.bb(cubos), ["M06"])
        self.assertIn("UV sobreposto", self.achados[0].medido)
        self.assertEqual(self.bb(cubos, ficha='uv_compartilhado = [["perna_d", "perna_e"]]\n'), [])
        cubos[1] = cubo_bb("perna_e", [6, 1, 0], [10, 9, 4], (0, 20))
        self.assertEqual(self.bb(cubos, nome="separado"), [])

    def test_m06_inflate(self):
        c = [cubo_bb("chapeu", [0, 0, 0], [8, 8, 8], inflate=.5)]
        self.assertEqual(self.bb(c), ["M06"])
        self.assertEqual(self.bb(c, ficha='[inflate]\nchapeu = "camada externa da cabeça"\n'), [])

    def test_m07_cubos(self):
        torres = [elemento([x, y, 0], [x + 1, 1 + y, 1], lados=("north",)) for x in range(0, 10, 2) for y in (0, 2)]
        self.assertEqual(self.bloco(*torres[:9]), [])
        self.assertEqual(self.bloco(*torres), ["M07"])


class TestCiclo(ComMod):
    def test_verificar_tudo_e_ignorar(self):
        self.bb([cubo_bb("a", [0, 0, 0], [8, 8, 8])], px=16)
        self.assertEqual(self.mod.regras(), ["M05"])
        self.config('[modelos]\nignorar = ["arte/modelos/bicho*"]\n')
        self.mod.aprovar("config")
        self.assertEqual(self.mod.regras(), [])
        with self.assertRaisesRegex(entrega.EntregaErro, "ignorar"):
            self.mod.projeto.resolver(str(self.mod.raiz / "arte/modelos/bicho.bbmodel"))

    def test_modelo_nao_se_aprova_nem_se_promove(self):
        self.bb([cubo_bb("a", [0, 0, 0], [8, 8, 8])])
        alvo = str(self.mod.raiz / "arte/modelos/bicho.bbmodel")
        for acao in (self.mod.aprovar, self.mod.promover):
            with self.assertRaises(entrega.EntregaErro):
                acao(alvo)

    def test_a_ficha_vale_para_o_bbmodel_e_o_json(self):
        dois = [elemento([0, 0, 0], [8, 8, 8]), elemento([4, 0, 4], [12, 6, 12])]
        self.assertEqual(self.bloco(*dois), ["M06"])
        ficha = self.mod.escrever("arte/modelos/block/x.toml", '[[excecao]]\nregra = "M06"\nmotivo = "sobreposição de propósito"\n')
        self.assertEqual(self.regras(ficha), [])
        ficha.write_text('[[excecao]]\nregra = "M01"\nmotivo = "não pode"\n', encoding="utf-8")
        self.assertEqual(sorted(self.regras(ficha)), ["ERRO", "M06"])
        for ruim in ('osso = "x"\n', 'uv_compartilhado = [["a"]]\n', '[inflate]\na = " "\n', "osso = [[["):
            ficha.write_text(ruim, encoding="utf-8")
            self.assertIn("ERRO", self.regras(ficha), ruim)

    def test_modelo_ilegivel(self):
        arq = self.mod.escrever("arte/modelos/x.bbmodel", "{}")
        for ruim in ("{}", "[]", "{", '{"meta": {}, "elements": [{"from": [0, 0], "to": [1, 1, 1]}]}',
                     '{"meta": {}, "elements": [{"from": [0, 0, "a"], "to": [1, 1, 1]}]}'):
            arq.write_text(ruim, encoding="utf-8")
            self.assertEqual(self.regras(arq), ["ERRO"], ruim)
        arq.write_bytes(b"\xff\xfe\x00")
        self.assertEqual(self.regras(arq), ["ERRO"])

    def test_config_invalida(self):
        for texto in ('[ossos.livre]\na = ""\n', "[ossos.x]\n", '[ossos.x]\na = "b"\n', "[ossos.x]\na = 1\n",
                      "[modelos]\nignorar = [1]\n", '[severidade]\nM05 = "B"\n', '[severidade]\nM06 = "B"\n', '[severidade]\nM07 = "B"\n'):
            self.config(texto)
            with self.assertRaises(ConfigErro, msg=texto):
                self.mod.projeto

    def test_vanilla_json_antigo_pede_calibrar(self):
        self.mod.escrever("arte/vanilla.json", json.dumps({"categorias": vanilla()["categorias"]}))
        self.assertEqual(self.mod.projeto.verificar(), [])  # sem modelo, não faz falta
        with self.assertRaisesRegex(ConfigErro, "calibrar"):
            self.bb([cubo_bb("a", [0, 0, 0], [8, 8, 8])])


@unittest.skipUnless(jar_vanilla(), "defina ARTE_MOD_DIR ou ARTE_VANILLA_JAR para usar o jar vanilla")
class TestModelosVanilla(unittest.TestCase):
    def test_aceite(self):
        dados = calibrar.calibrar(jar_vanilla())
        lim = r3.Limites3D(dados)
        self.assertEqual((dados["modelos"]["n"], lim.cubos, dados["modelos"]["cubos"]["max"]), (309, 9, 16))
        with zipfile.ZipFile(jar_vanilla()) as zf:
            modelos = calibrar.modelos_vanilla(zf)
        bloqueios, avisos = Counter(), Counter()
        for nome, m in modelos.items():
            for a in r3.regras_de_modelo(nome, nome, m, FichaModelo(), {}, lim):
                (bloqueios if a.bloqueia else avisos)[a.regra] += 1
        self.assertEqual(bloqueios, {})
        n = len(modelos)
        self.assertLessEqual(avisos["M05"] / n, .13)  # quase tudo é fio, fogo e folha esticados de propósito
        self.assertLessEqual(avisos["M06"] / n, .05)
        self.assertLessEqual(avisos["M07"] / n, .05)
        for regra in ("M05", "M06", "M07"):
            self.assertAlmostEqual(lim.taxa(regra), avisos[regra] / n, 6, regra)


if __name__ == "__main__":
    unittest.main()
