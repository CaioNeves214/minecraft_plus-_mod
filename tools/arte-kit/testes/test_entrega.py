"""Ciclo de entrega e prancha: aprovar, promover, rascunho, linha de comando."""

import contextlib
import io
import json
import random
import unittest
import zipfile

import arte
from artekit import entrega, prancha
from artekit.config import ConfigErro
from artekit.entrega import EntregaErro
from artekit.png import Imagem, gravar_png, ler_png
from testes.ficha_exemplo import SETA_0, SETA_22, SETA_45
from testes.mod_exemplo import GEMA, SIMBOLOS, Mod

VIDRO = dict(SIMBOLOS, c="vidro.2")


class ComMod(unittest.TestCase):
    def setUp(self):
        self.mod = Mod()
        self.addCleanup(self.mod.apagar)

    def recusa(self, func, *args):
        """IDs citados na recusa; e nada pode ter sido publicado."""
        with self.assertRaises(EntregaErro) as e:
            func(*args)
        self.assertFalse(self.mod.textura("item/gema.png").exists())
        return [l.split(" | ")[0] for l in str(e.exception).splitlines()[1:]]


class TestAprovarPromover(ComMod):
    def test_familia_nao_aprovada(self):
        self.mod.ficha()
        self.assertEqual(self.recusa(self.mod.promover), ["C05"])

    def test_paleta_nao_aprovada(self):
        mod = self.mod
        mod.aprovar(mod.ficha())
        mod.acrescentar("arte/paletas/ferro.toml", "# mudou\n")
        self.assertEqual(self.recusa(mod.promover), ["C03"])

    def test_direcao_e_config_nao_aprovadas(self):
        mod = Mod(aprovado=False)
        self.addCleanup(mod.apagar)
        mod.ficha()
        with self.assertRaises(EntregaErro) as e:
            mod.promover()
        self.assertEqual(str(e.exception).count("C03 |"), 3)
        with self.assertRaises(EntregaErro):
            mod.aprovar("item/gema")  # peça antes da paleta

    def test_regra_bloqueante_recusa_aprovar_e_promover(self):
        self.mod.aprovar(self.mod.ficha())
        self.mod.ficha(simbolos=VIDRO)
        self.assertEqual(self.recusa(self.mod.aprovar, "item/gema"), ["P03"])
        self.assertIn("P03", self.recusa(self.mod.promover))

    def test_segunda_peca_da_familia_nao_precisa_de_aprovacao(self):
        self.mod.entregar()
        self.mod.ficha(fid="item/outra", simbolos=dict(SIMBOLOS, c="metal.4"))
        self.mod.promover("item/outra")
        self.assertEqual(self.mod.regras(severidade="B"), [])

    def test_mudar_a_peca_de_referencia_exige_nova_aprovacao(self):
        self.mod.entregar()
        self.mod.ficha(simbolos=dict(SIMBOLOS, c="metal.4"))
        with self.assertRaises(EntregaErro) as e:
            self.mod.promover()
        self.assertIn("C05", str(e.exception))
        self.mod.aprovar("item/gema")
        self.mod.promover()
        self.assertEqual(self.mod.regras(), [])

    def test_ficha_quebrada(self):
        self.mod.aprovar(self.mod.ficha())
        self.mod.ficha(simbolos={"a": "metal.1"})
        self.assertEqual(self.recusa(self.mod.promover), ["ERRO"])

    def test_legado_precisa_sair_do_arte_toml(self):
        from artekit.estado import sha_bytes
        png = gravar_png(Imagem(1, 1, [(1, 2, 3, 255)]))
        self.mod.escrever("src/main/resources/assets/exemplo/textures/item/gema.png", png)
        antes = (self.mod.raiz / "arte/arte.toml").read_text()
        self.mod.acrescentar("arte/arte.toml", f'[[legado]]\narquivo = "item/gema.png"\nsha256 = "{sha_bytes(png)}"\nmotivo = "x"\n')
        self.mod.aprovar("config")
        self.mod.aprovar(self.mod.ficha())
        with self.assertRaises(EntregaErro) as e:
            self.mod.promover()
        self.assertIn("[[legado]]", str(e.exception))
        self.assertEqual(self.mod.textura("item/gema.png").read_bytes(), png)
        self.mod.escrever("arte/arte.toml", antes)
        self.mod.aprovar("config")
        self.mod.promover()
        self.assertEqual(self.mod.regras(), [])

    def test_sem_tabela_de_inventario_nao_publica(self):
        self.mod.escrever("docs/texturas/README.md", "# nada\n")
        self.mod.aprovar(self.mod.ficha())
        self.assertEqual(self.recusa(self.mod.promover), ["C04"])

    def test_direcoes_e_variantes_no_inventario(self):
        extra = '[direcoes]\ntotal = 16\n[[variante]]\nid = "clara"\n[variante.simbolos]\nb = "metal.4"\n'
        self.mod.escrever("arte/arte.toml", (self.mod.raiz / "arte/arte.toml").read_text().replace("[16, 16]", "[8, 8]"))
        self.mod.aprovar("config")
        self.mod.entregar(fid="item/seta", grade=[SETA_0, SETA_22, SETA_45], luz="neutra", extra=extra,
                          simbolos={"a": "metal.2", "b": "metal.5"})
        self.assertEqual(self.mod.regras(severidade="B"), [])
        texto = (self.mod.raiz / "docs/texturas/README.md").read_text(encoding="utf-8")
        self.assertIn("`item/seta_dir00..15.png` | 8×8", texto)
        self.assertIn("`item/seta_clara_dir00..15.png`", texto)
        self.assertEqual(len(list(self.mod.textura("item").iterdir())), 32)
        self.mod.promover("item/seta")  # repetir não duplica linha
        self.assertEqual((self.mod.raiz / "docs/texturas/README.md").read_text(encoding="utf-8"), texto)

    def test_paleta_apagada_pode_ser_esquecida(self):
        arq = self.mod.raiz / "arte/paletas/ferro.toml"
        arq.unlink()
        self.assertEqual(self.mod.regras(), ["C03"])
        self.mod.aprovar(str(arq))
        self.assertEqual(self.mod.regras(), [])

    def test_alvo_desconhecido(self):
        with self.assertRaises(EntregaErro):
            self.mod.aprovar("nada")


def jar_falso(mod, n=3):
    arq = mod.raiz / "client-extra.jar"
    with zipfile.ZipFile(arq, "w") as z:
        for i in range(n):
            z.writestr(f"assets/minecraft/textures/item/a{i}.png", gravar_png(Imagem(16, 16, [(i * 40, 9, 9, 255)] * 256)))
    return str(arq)


ANCORAS = '["minecraft:item/a0", "minecraft:item/a1", "item/a2"]'


class TestPrancha(ComMod):
    def test_prancha_completa(self):
        self.mod.ficha(ancoras=ANCORAS)
        p = self.mod.projeto
        folha = prancha.prancha(p, p.pecas["item/gema"], jar_falso(self.mod))
        img = ler_png(folha.read_bytes())
        self.assertEqual(folha, self.mod.raiz / "build/arte/pranchas/item/gema.png")
        m = prancha.MARGEM
        for k, fundo in enumerate((prancha.CLARO, prancha.ESCURO)):  # (2,0) é transparente; (5,2) é contorno
            x = m + k * (128 + m)
            self.assertEqual(img.pixel(x + 16, m)[:3], fundo)
            for dx, dy in ((0, 0), (7, 7)):
                self.assertEqual(img.pixel(x + 5 * 8 + dx, m + 2 * 8 + dy), (0x18, 0x14, 0x10, 255))
        self.assertEqual(img.pixel(m + 3 * (128 + m) + 7 * 8, m + 7 * 8), (0, 0, 0, 255))  # silhueta

    def test_mosaico_so_em_bloco(self):
        self.mod.ficha()
        self.mod.ficha(fid="block/x", perfil="bloco")
        p = self.mod.projeto
        alturas = [ler_png(prancha.prancha(p, p.pecas[i]).read_bytes()).altura for i in ("item/gema", "block/x")]
        self.assertEqual(alturas[1] - alturas[0], 16 * 3 * 4 + prancha.MARGEM)

    def test_cega_sorteia_e_esconde_a_posicao(self):
        self.mod.ficha(ancoras=ANCORAS)
        jar, p = jar_falso(self.mod), self.mod.projeto
        posicoes = set()
        for semente in range(30):
            folha, gab = prancha.prancha_cega(p, p.pecas["item/gema"], jar, random.Random(semente))
            g = json.loads(gab.read_text(encoding="utf-8"))
            posicoes.add(g["posicao"])
            self.assertNotIn("gema", folha.name)
            self.assertNotEqual(folha.parent, gab.parent)
            x = prancha.MARGEM + (g["posicao"] - 1) * (128 + prancha.MARGEM)
            img = ler_png(folha.read_bytes())
            self.assertEqual(img.pixel(x + 5 * 8, prancha.MARGEM + 2 * 8), (0x18, 0x14, 0x10, 255))
        self.assertEqual(posicoes, {1, 2, 3, 4})

    def test_cega_precisa_de_tres_ancoras_que_existam(self):
        self.mod.ficha()
        p = self.mod.projeto
        with self.assertRaises(ConfigErro):
            prancha.prancha_cega(p, p.pecas["item/gema"], jar_falso(self.mod))
        self.mod.ficha(ancoras=ANCORAS)
        p = self.mod.projeto
        with self.assertRaises(ConfigErro):
            prancha.prancha_cega(p, p.pecas["item/gema"], jar_falso(self.mod, 2))


class TestLinhaDeComando(ComMod):
    def rodar(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            cod = arte.main(["--config", str(self.mod.raiz / "arte/arte.toml"), *args])
        return cod, out.getvalue() + err.getvalue()

    def test_ciclo(self):
        self.mod.ficha(ancoras=ANCORAS)
        ficha = str(self.mod.raiz / "arte/fichas/item/gema.toml")
        self.assertEqual(self.rodar("verificar", "--tudo"), (0, "arte: nada a corrigir\n"))
        self.assertEqual(self.rodar("verificar", ficha)[0], 0)
        self.assertEqual(self.rodar("promover", ficha)[0], 1)
        cod, texto = self.rodar("prancha", ficha, "--cega", "--jar", jar_falso(self.mod))
        self.assertEqual((cod, texto.count("\n")), (0, 1))
        self.assertNotIn("gabarito", texto)
        self.assertEqual(self.rodar("aprovar", "item/gema")[0], 0)
        self.assertEqual(self.rodar("promover", "item/gema")[0], 0)
        self.assertEqual(self.rodar("verificar", "--tudo")[0], 0)

    def test_bloqueio_sai_com_1_e_aviso_com_0(self):
        self.mod.ficha(simbolos=VIDRO)
        cod, texto = self.rodar("verificar", "--tudo")
        self.assertEqual(cod, 1)
        self.assertIn("BLOQUEIA (1)\n  P03 | ", texto)
        self.mod.ficha(luz="neutra")
        cod, texto = self.rodar("verificar", "item/gema")
        self.assertEqual(cod, 0)
        self.assertIn("AVISA (1)\n  P09 | ", texto)

    def test_uso_errado(self):
        self.assertEqual(self.rodar("verificar")[0], 1)
        self.assertEqual(self.rodar("verificar", "--tudo", "item/gema")[0], 1)

    def test_png_solto(self):
        arq = self.mod.raiz / "solto.png"
        arq.write_bytes(gravar_png(Imagem(16, 16, [(200, 10, 10, 128)] * 256)))
        cod, texto = self.rodar("verificar", str(arq), "--perfil", "item", "--familia", "ferro")
        self.assertEqual(cod, 1)
        self.assertIn("P02 |", texto)
        self.assertIn("P03 |", texto)

    def test_rascunho_vira_resource_pack(self):
        self.mod.ficha()
        self.assertEqual(self.rodar("compilar", str(self.mod.raiz / "arte/fichas/item/gema.toml"), "--rascunho")[0], 0)
        pack = self.mod.raiz / "run/resourcepacks/arte-rascunho"
        self.assertEqual(json.loads((pack / "pack.mcmeta").read_text())["pack"]["pack_format"], 34)
        self.assertTrue((pack / "assets/exemplo/textures/item/gema.png").exists())
        self.assertFalse(self.mod.textura("item/gema.png").exists())


class TestProjetoVazio(unittest.TestCase):
    def test_mod_sem_nenhuma_textura(self):
        mod = Mod()
        self.addCleanup(mod.apagar)
        (mod.raiz / "arte/vanilla.json").unlink()
        (mod.raiz / "docs/texturas/README.md").unlink()
        self.assertEqual(entrega.Projeto(mod.cfg).verificar(), [])
        self.assertTrue(GEMA)


if __name__ == "__main__":
    unittest.main()
