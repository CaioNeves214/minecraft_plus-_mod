"""Um caso bom e um ruim por regra, sobre o mod sintético."""

import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from artekit import regras2d as r2
from artekit.config import ConfigErro, carregar_paleta
from artekit.estado import sha_bytes
from artekit.png import Imagem, gravar_png
from testes.ajuda import montar_png
from testes.ficha_exemplo import SETA_0, SETA_22, SETA_45
from testes.mod_exemplo import ARTE, GEMA, PALETA, SIMBOLOS, Mod

TONS = "abcde"


def cheio(linha):
    """Grade 16x16 a partir de `linha(x, y)` -> símbolo."""
    return "\n".join("".join(linha(x, y) for x in range(16)) for y in range(16))


def girar180(grade):
    return "\n".join(l[::-1] for l in reversed(grade.splitlines()))


class ComMod(unittest.TestCase):
    def setUp(self):
        self.mod = Mod()
        self.addCleanup(self.mod.apagar)

    def com(self, regra, **ficha):
        """A ficha reprova na regra? (a gema padrão nunca reprova)"""
        return regra in self.mod.regras(self.mod.ficha(**ficha))


class TestBase(ComMod):
    def test_a_gema_passa_em_todas_as_regras(self):
        self.mod.ficha()
        self.assertEqual(self.mod.regras(), [])
        self.mod.aprovar("item/gema")
        self.mod.promover()
        self.assertEqual(self.mod.regras(), [])

    def test_formato_da_mensagem(self):
        self.mod.ficha(grade=GEMA.replace("...", "..", 1).replace("\n................", "", 1))
        for a in self.mod.projeto.verificar():
            self.assertEqual(a.linha().count(" | "), 4)
            self.assertNotIn("\n", a.linha())

    def test_toda_regra_do_catalogo_tem_teste_aqui(self):
        texto = Path(__file__).read_text(encoding="utf-8")
        for regra in (r for r in r2.CATALOGO if not r.startswith("M")):  # as M ficam em test_regras3d
            self.assertRegex(texto, rf"def test_{regra.lower()}_", regra)


class TestC(ComMod):
    def test_c01_png_sem_ficha(self):
        self.mod.png("item/colado.png", Imagem(1, 1, [(1, 2, 3, 255)]))
        self.assertEqual(self.mod.regras(self.mod.textura("item/colado.png")), ["C01", "C04"])

    def test_c01_legado(self):
        png = gravar_png(Imagem(1, 1, [(1, 2, 3, 255)]))
        self.mod.escrever("src/main/resources/assets/exemplo/textures/item/velho.png", png)
        sha = sha_bytes(png)
        self.mod.acrescentar("arte/arte.toml", f'[[legado]]\narquivo = "item/velho.png"\nsha256 = "{sha}"\nmotivo = "x"\n')
        self.assertNotIn("C01", self.mod.regras())
        self.mod.png("item/velho.png", Imagem(1, 1, [(9, 2, 3, 255)]))
        self.assertIn("C01", self.mod.regras())
        self.mod.textura("item/velho.png").unlink()
        self.assertIn("C01", self.mod.regras())  # entrada sobrando

    def test_c02_png_editado(self):
        self.mod.entregar()
        arq = self.mod.textura("item/gema.png")
        img = self.mod.projeto.imagens["item/gema.png"]
        # recomprimir não muda pixel: continua passando
        linhas = [b"".join(bytes(p) for p in img.linha(y)) for y in range(16)]
        arq.write_bytes(montar_png(16, linhas, 6, 8, filtros=(4, 1)))
        self.assertEqual(self.mod.regras(), [])
        pix = list(img.pixels)
        pix[7 * 16 + 7] = (0x5C, 0x4E, 0x44, 255)
        self.mod.png("item/gema.png", Imagem(16, 16, pix))
        (a,) = self.mod.projeto.verificar()
        self.assertEqual(a.regra, "C02")
        self.assertIn("(7,7)", a.local)

    def test_c02_mcmeta_e_saida_faltando(self):
        extra = '[animacao]\nframetime = 2\n'
        self.mod.entregar(grade=[GEMA, GEMA], extra=extra)
        self.assertEqual(self.mod.regras(), [])
        meta = self.mod.textura("item/gema.png.mcmeta")
        meta.write_text("{}")
        self.assertEqual(self.mod.regras(), ["C02"])

    def test_c03_arquivo_aprovado_mudou(self):
        self.assertEqual(self.mod.regras(), [])
        for rel in ("arte/DIRECAO.md", "arte/arte.toml", "arte/paletas/ferro.toml"):
            antes = (self.mod.raiz / rel).read_bytes()
            self.mod.acrescentar(rel, "# mudou\n")
            (a,) = self.mod.projeto.verificar()
            self.assertEqual((a.regra, a.severidade, a.local), ("C03", "B", rel))
            self.mod.escrever(rel, antes)

    def test_c03_paleta_nova_so_bloqueia_em_uso(self):
        outra = PALETA.replace("#5c4e44", "#205080").replace("#8a7c70", "#3080b0").replace("#b4aca0", "#60b0e0")
        self.mod.escrever("arte/paletas/gelo.toml", outra)
        achados = [a for a in self.mod.projeto.verificar() if a.regra == "C03"]
        self.assertEqual([a.severidade for a in achados], ["A"])

    def test_c04_inventario(self):
        self.mod.entregar()
        inv = self.mod.raiz / "docs/texturas/README.md"
        bom = inv.read_text(encoding="utf-8")
        linha = next(l for l in bom.splitlines() if "gema.png" in l)
        for ruim in (bom.replace(linha, ""), bom.replace("16×16", "16×32"), bom.replace(linha, linha + "\n" + linha),
                     bom.replace(linha, linha + "\n" + linha.replace("gema", "outra"))):
            inv.write_text(ruim, encoding="utf-8")
            self.assertEqual(self.mod.regras(), ["C04"])
        inv.write_text(bom, encoding="utf-8")
        self.assertEqual(self.mod.regras(), [])

    def test_c05_familia_sem_peca_aprovada(self):
        self.mod.entregar()
        trava = self.mod.raiz / "arte/aprovados.lock"
        texto = trava.read_text(encoding="utf-8")
        trava.write_text(texto.split("[familias")[0], encoding="utf-8")
        self.assertEqual(self.mod.regras(), ["C05"])
        trava.write_text(re.sub('pixels = ".', 'pixels = "x', texto), encoding="utf-8")
        self.assertEqual(self.mod.regras(), ["C05"])


class TestP(ComMod):
    def test_p01_tamanho_e_nome(self):
        self.assertFalse(self.com("P01"))
        self.assertTrue(self.com("P01", grade=SETA_0))
        self.assertEqual(r2.p01_nome("x", "item/ok_1.png"), [])
        for ruim in ("item/Ruim.png", "item/a b.png", "item/a:b.png"):
            self.assertEqual([a.regra for a in r2.p01_nome("x", ruim)], ["P01"])

    def test_p01_id_invalido(self):
        self.mod.escrever("arte/fichas/item/X.toml", 'id = "item/X"\n')
        self.assertEqual(self.mod.regras(), ["P01"])

    def test_p02_cor_fora_da_paleta(self):
        self.assertTrue(self.com("P02", simbolos=dict(SIMBOLOS, c="metal.9")))
        self.assertFalse(self.com("P02"))
        self.mod.entregar()
        pix = list(self.mod.projeto.imagens["item/gema.png"].pixels)
        pix[7 * 16 + 7] = (255, 0, 255, 255)
        self.mod.png("item/gema.png", Imagem(16, 16, pix))
        self.assertEqual(self.mod.regras(), ["C02", "P02"])

    def test_p03_alfa_parcial(self):
        vidro = dict(SIMBOLOS, c="vidro.1", d="vidro.2", e="vidro.3")
        self.assertTrue(self.com("P03", simbolos=vidro))
        self.assertFalse(self.com("P03", simbolos=vidro, perfil="item_vidro"))
        self.assertFalse(self.com("P03"))

    def test_p04_escala_no_java(self):
        desenho = '[desenho]\njava = "Tela.java"\nconstante_escala = "SCALE"\n'
        casos = {"private static final float SCALE = 2.0F;": False, "static final int SCALE = 1;": False,
                 "static final float SCALE = 0.75F;": True, "static final float SCALE = 1.5F;": True,
                 "static final int SCALE = 0;": True, "static final float SCALE = BASE / 4F;": True,
                 "static final float OUTRA = 1F;": True,
                 "// float SCALE = 1F;\n/* int SCALE = 1; */ static final float SCALE = 0.5F;": True}
        for java, ruim in casos.items():
            self.mod.escrever("src/main/java/Tela.java", f"class Tela {{\n{java}\n}}\n")
            self.assertEqual(self.com("P04", extra=desenho), ruim, java)
        self.assertTrue(self.com("P04", extra=desenho.replace("Tela", "Sumiu")))
        self.assertTrue(self.com("P04", extra='[desenho]\njava = "Tela.java"\n'))

    def test_p04_linha_do_java(self):
        texto = 'String s = "/* x";\n/* a\n b */\nfloat SCALE = 3F;'
        self.assertEqual(r2.constante_java(texto, "SCALE"), ("3F", 4))

    def test_p05_rotacao_livre(self):
        self.mod.escrever("src/main/java/Tela.java", "class Tela { static final int SCALE = 1; }")
        base = '[desenho]\njava = "Tela.java"\nconstante_escala = "SCALE"\nrotacao = "{}"\n'
        self.assertTrue(self.com("P05", extra=base.format("livre")))
        self.assertFalse(self.com("P05", extra=base.format("quadros")))

    def estatistica(self, img, perfil="item", luz=None):
        p = self.mod.projeto
        return {(a.regra, a.severidade): a for a in r2.regras_estatisticas(
            "x", "x", img, p.cfg.perfis[perfil], p.limites(p.cfg.perfis[perfil]), luz)}

    def listras(self, n):
        """16x16 com `n` cores, em listras verticais."""
        return Imagem(16, 16, [(v := x % n * 8, v, v, 255) for _ in range(16) for x in range(16)])

    def test_p06_numero_de_cores(self):
        self.assertNotIn("P06", {r for r, _ in self.estatistica(self.listras(10))})
        self.assertIn(("P06", "A"), self.estatistica(self.listras(11)))
        self.assertIn(("P06", "B"), self.estatistica(self.listras(13)))

    def test_p07_orfaos(self):
        xadrez = cheio(lambda x, y: TONS[(x + 2 * y) % 5] if 3 <= x < 13 and 3 <= y < 13 else ".")
        self.assertTrue(self.com("P07", grade=xadrez))
        self.assertFalse(self.com("P07"))

    def test_p08_contraste_e_ocupacao(self):
        self.assertFalse(self.com("P08"))
        self.assertTrue(self.com("P08", simbolos=dict(SIMBOLOS, a="metal.2", e="metal.2", d="metal.2", c="metal.2")))
        self.assertTrue(self.com("P08", grade=cheio(lambda x, y: "ae"[x > 7])))
        self.assertTrue(self.com("P08", grade=cheio(lambda x, y: "ae"[x > 7] if y == 8 else ".")))

    def test_p09_luz(self):
        self.assertFalse(self.com("P09"))
        self.assertTrue(self.com("P09", grade=girar180(GEMA)))       # luz embaixo à direita
        self.assertTrue(self.com("P09", luz="neutra"))               # diz neutra, mas tem luz
        listras = cheio(lambda x, y: TONS[y % 3] if 3 <= x < 13 and 3 <= y < 13 else ".")
        self.assertFalse(self.com("P09", grade=listras, luz="neutra"))

    def test_p10_travesseiro(self):
        almofada = cheio(lambda x, y: TONS[min(4, min(x, y, 15 - x, 15 - y) - 2)]
                         if min(x, y, 15 - x, 15 - y) >= 2 else ".")
        self.mod.ficha(grade=almofada, luz="neutra")
        a = [a.medido for a in self.mod.projeto.verificar() if a.regra == "P10"]
        self.assertTrue(any("travesseiro" in m for m in a), a)
        self.assertFalse(self.com("P10"))

    def test_p10_banding(self):
        faixas = cheio(lambda x, y: TONS[(y - 3) // 2] if 3 <= x < 13 and 3 <= y < 13 else ".")
        self.assertFalse(self.com("P10", grade=faixas, luz="neutra"))  # 2 linhas por tom: degrau, não pilha
        pilha = cheio(lambda x, y: TONS[(y - 3) % 5] if 3 <= x < 13 and 3 <= y < 13 else ".")
        self.mod.ficha(grade=pilha)
        a = [a.medido for a in self.mod.projeto.verificar() if a.regra == "P10"]
        self.assertTrue(any("banding" in m for m in a), a)

    def test_p11_emenda(self):
        rampa = cheio(lambda x, y: TONS[x * 5 // 16])
        bom = cheio(lambda x, y: TONS[1 + (x // 4 + y // 4) % 2])
        self.assertTrue(self.com("P11", grade=rampa, perfil="bloco", fid="block/pedra"))
        self.assertFalse(self.com("P11", grade=bom, perfil="bloco", fid="block/pedra"))
        self.assertFalse(self.com("P11", grade=rampa))  # item não vira mosaico

    def test_p12_silhueta_repetida(self):
        self.mod.ficha(fid="item/outra", simbolos=dict(SIMBOLOS, c="metal.4"))
        self.assertTrue(self.com("P12"))
        self.mod.ficha(fid="item/outra", grade=SETA_0)
        self.assertFalse(self.com("P12"))
        self.mod.ficha(fid="gui/outra")  # outra categoria
        self.assertFalse(self.com("P12"))
        variante = '[[variante]]\nid = "clara"\n[variante.simbolos]\nc = "metal.4"\n'
        self.assertFalse(self.com("P12", extra=variante))

    def test_p13_destoa_da_familia(self):
        chapada = dict(SIMBOLOS, a="metal.2", b="metal.2", c="metal.2", d="metal.3", e="metal.3")
        for i in range(4):
            self.mod.ficha(fid=f"item/i{i}", simbolos=chapada)
        self.assertFalse(self.com("P13"))  # só 4 irmãs: sem base
        self.mod.ficha(fid="item/i4", simbolos=chapada)
        self.assertTrue(self.com("P13"))
        self.assertFalse(self.com("P13", simbolos=chapada))

    def test_direcoes_juntam_o_mesmo_achado(self):
        self.mod.ficha(grade=[SETA_0, SETA_22, SETA_45], luz="neutra", extra="[direcoes]\ntotal = 16\n",
                       simbolos={"a": "vidro.2", "b": "vidro.3"})
        p03 = [a for a in self.mod.projeto.verificar() if a.regra == "P03"]
        self.assertEqual(len(p03), 1)
        self.assertIn("mais 15", p03[0].medido)

    def test_excecao_so_perdoa_aviso(self):
        ex = '[[excecao]]\nregra = "{}"\nmotivo = "teste"\n'
        virada = girar180(GEMA)
        self.assertFalse(self.com("P09", grade=virada, extra=ex.format("P09")))
        self.mod.ficha(grade=SETA_0, extra=ex.format("P01"))
        self.assertTrue({"P01", "ERRO"} <= set(self.mod.regras(severidade="B")))
        self.assertTrue(self.com("ERRO", extra=ex.format("P99")))


class TestR(unittest.TestCase):
    def paleta(self, rampas, nome="p", extra=""):
        with tempfile.TemporaryDirectory() as d:
            arq = Path(d) / f"{nome}.toml"
            arq.write_text(f"{extra}\n[rampas]\n{rampas}\n", encoding="utf-8")
            return carregar_paleta(arq)

    def rampas(self, texto):
        return [a.regra for a in r2.r01_r02_rampas(self.paleta(texto), "p.toml")]

    def test_r01_tamanho_e_ordem(self):
        self.assertEqual(self.rampas('m = ["#101010", "#505050", "#909090", "#d0d0d0"]'), [])
        self.assertEqual(self.rampas('m = ["#101010", "#909090"]'), ["R01"])
        self.assertEqual(self.rampas('m = ["#101010","#202020","#303030","#404040","#505050","#606060","#707070"]'), ["R01"])
        self.assertEqual(self.rampas('m = ["#101010", "#909090", "#505050"]'), ["R01"])
        self.assertEqual(self.rampas('m = ["#101010", "#505050", "#505050"]'), ["R01"])

    def test_r02_passos_e_matiz(self):
        self.assertEqual(self.rampas('m = ["#101010", "#505050", "#545454", "#d0d0d0"]'), ["R02"])
        self.assertEqual(self.rampas('m = ["#400000", "#900000", "#e00000"]'), ["R02"])   # matiz parado
        self.assertEqual(self.rampas('m = ["#400010", "#900800", "#e03000"]'), [])

    def test_r03_familias_parecidas(self):
        a = self.paleta('m = ["#401010", "#904030", "#e08060"]', "a")
        b = self.paleta('m = ["#421011", "#914131", "#e18160"]', "b")
        c = self.paleta('m = ["#102040", "#3060a0", "#80b0f0"]', "c")
        self.assertEqual([x.alvo for x in r2.r03_parecidas([a, b, c], lambda p: p.nome)], ["paleta:a", "paleta:b"])
        self.assertEqual(r2.r03_parecidas([a, c], lambda p: p.nome), [])
        mesmo = [replace(a, bioma="deserto"), replace(b, bioma="deserto")]
        self.assertEqual(r2.r03_parecidas(mesmo, lambda p: p.nome), [])


class TestSeveridade(ComMod):
    def recusa(self, texto):
        self.mod.escrever("arte/arte.toml", ARTE + texto)
        with self.assertRaises(ConfigErro) as e:
            self.mod.projeto
        return e.exception

    def test_bloquear_estatistica_acima_de_1_por_cento_e_recusado(self):
        for regra in ("P06", "P07", "P08", "P09", "P10", "P11"):
            self.assertIn("1%", self.recusa(f'[severidade]\n{regra} = "B"\n').motivo, regra)

    def test_max_cores_rigido_demais_e_recusado(self):
        self.assertIn("max_cores", self.recusa('[perfis.x]\ncategoria_vanilla = "item"\nmax_cores = 9\n').campo)

    def test_invalidas(self):
        for texto in ('C03 = "A"', 'P12 = "B"', 'Z01 = "A"', 'P07 = "nao"'):
            self.recusa(f"[severidade]\n{texto}\n")

    def test_troca_vale(self):
        self.mod.escrever("arte/arte.toml", ARTE + '[severidade]\nR02 = "B"\nP01 = "A"\n')
        self.mod.ficha(grade=SETA_0)
        self.assertIn("P01", self.mod.regras(severidade="A"))

    def test_sem_vanilla_json(self):
        (self.mod.raiz / "arte/vanilla.json").unlink()
        self.assertEqual(self.mod.regras(), [])  # sem ficha, não faz falta
        self.mod.ficha()
        with self.assertRaises(ConfigErro):
            self.mod.projeto.verificar()


if __name__ == "__main__":
    unittest.main()
