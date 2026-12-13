import tempfile
import unittest
from pathlib import Path

from artekit.config import ConfigErro, carregar_ficha, carregar_paleta
from artekit.grade import compilar_ficha, espelhar, gerar_16, rotacionar90
from artekit.png import Imagem
from testes.ficha_exemplo import PALETA, SETA_0, SETA_22, SETA_45, ficha


def carregar(texto):
    pasta = Path(tempfile.mkdtemp())
    (pasta / "teste.toml").write_text(PALETA, encoding="utf-8")
    (pasta / "f.toml").write_text(texto, encoding="utf-8")
    return carregar_ficha(pasta / "f.toml"), carregar_paleta(pasta / "teste.toml")


class TestGrade(unittest.TestCase):
    def test_pixels_vem_da_paleta(self):
        f, p = carregar(ficha(["a.\n.b"]))
        (s,) = compilar_ficha(f, p)
        self.assertEqual(s.nome, "item/exemplo")
        self.assertEqual(s.imagem.pixels, [(0x60, 0x60, 0x60, 255), (0, 0, 0, 0),
                                           (0, 0, 0, 0), (0xe0, 0xe0, 0xe0, 255)])
        self.assertIsNone(s.mcmeta)

    def test_rampa_translucida(self):
        f, p = carregar(ficha(["v"], simbolos='v = "vidro.2"'))
        self.assertEqual(compilar_ficha(f, p)[0].imagem.pixels, [(0xcc, 0xee, 0xff, 128)])

    def test_variante_troca_cores_e_mantem_silhueta(self):
        extra = '[[variante]]\nid = "ouro"\n[variante.simbolos]\na = "ouro.2"\n'
        f, p = carregar(ficha(["ab\n.a"], extra=extra))
        base, ouro = compilar_ficha(f, p)
        self.assertEqual([s.nome for s in (base, ouro)], ["item/exemplo", "item/exemplo_ouro"])
        self.assertEqual(ouro.imagem.pixels[0], (0xa0, 0x80, 0, 255))
        self.assertEqual(ouro.imagem.pixels[1], base.imagem.pixels[1])  # b não mudou
        self.assertEqual([q[3] > 0 for q in base.imagem.pixels], [q[3] > 0 for q in ouro.imagem.pixels])

    def test_animacao_empilha_quadros_e_gera_mcmeta(self):
        f, p = carregar(ficha(["a.", "b."], extra="[animacao]\nframetime = 3\n"))
        (s,) = compilar_ficha(f, p)
        self.assertEqual((s.imagem.largura, s.imagem.altura), (2, 2))
        self.assertEqual(s.mcmeta, {"animation": {"frametime": 3}})

    def test_dezesseis_direcoes_de_tres_bases(self):
        f, p = carregar(ficha([SETA_0, SETA_22, SETA_45], extra="[direcoes]\ntotal = 16\n"))
        saidas = compilar_ficha(f, p)
        self.assertEqual([s.nome for s in saidas], [f"item/exemplo_dir{i:02d}" for i in range(16)])
        quadros = [s.imagem for s in saidas]
        distintos = {tuple(q.pixels) for q in quadros}
        self.assertEqual(len(distintos), 16)
        for i in range(16):  # giro de 90° leva o quadro i ao i+4
            self.assertEqual(rotacionar90(quadros[i]).pixels, quadros[(i + 4) % 16].pixels, i)
        # os três desenhos de base estão intactos e o 15 é o espelho do 22,5°
        self.assertEqual(quadros[1].pixels, compilar_ficha(*carregar(ficha([SETA_22])))[0].imagem.pixels)
        self.assertEqual(quadros[15].pixels, espelhar(quadros[1]).pixels)

    def test_base_zero_assimetrica_e_recusada(self):
        f, p = carregar(ficha([SETA_22, SETA_22, SETA_45], extra="[direcoes]\ntotal = 16\n"))
        with self.assertRaises(ConfigErro) as e:
            compilar_ficha(f, p)
        self.assertIn("simétrica", str(e.exception))

    def test_dezesseis_desenhados_a_mao(self):
        quadros = [SETA_0] * 16
        f, p = carregar(ficha(quadros, extra="[direcoes]\ntotal = 16\n", luz="topo-esquerda"))
        self.assertEqual(len(compilar_ficha(f, p)), 16)

    def test_tres_quadros_com_luz_direcional_e_erro(self):
        with self.assertRaises(ConfigErro) as e:
            carregar(ficha([SETA_0, SETA_22, SETA_45], extra="[direcoes]\ntotal = 16\n", luz="topo-esquerda"))
        self.assertIn("luz", str(e.exception))

    def test_variante_com_direcoes(self):
        extra = '[direcoes]\ntotal = 16\n[[variante]]\nid = "ouro"\n[variante.simbolos]\na = "ouro.2"\n'
        f, p = carregar(ficha([SETA_0, SETA_22, SETA_45], extra=extra))
        self.assertEqual(len(compilar_ficha(f, p)), 32)

    def test_rotacao_e_espelho(self):
        img = Imagem(2, 2, [(1, 0, 0, 255), (2, 0, 0, 255), (3, 0, 0, 255), (4, 0, 0, 255)])
        self.assertEqual([p[0] for p in rotacionar90(img).pixels], [3, 1, 4, 2])
        self.assertEqual([p[0] for p in espelhar(img).pixels], [2, 1, 4, 3])
        r = img
        for _ in range(4):
            r = rotacionar90(r)
        self.assertEqual(r, img)

    def test_familia_errada(self):
        f, p = carregar(ficha(["a"]))
        p.nome = "outra"
        with self.assertRaises(ConfigErro):
            compilar_ficha(f, p)


class TestFichaErros(unittest.TestCase):
    def erro(self, texto):
        with self.assertRaises(ConfigErro) as e:
            carregar(texto)
        return e.exception

    def test_simbolo_sem_definicao(self):
        e = self.erro(ficha(["az"]))
        self.assertEqual(e.arquivo, "f.toml")
        self.assertIn("z", e.motivo)

    def test_grade_irregular(self):
        e = self.erro(ficha(["aa\na"]))
        self.assertIn("linha 2", e.campo)

    def test_rampa_ou_tom_inexistente(self):
        f, p = carregar(ficha(["a"], simbolos='a = "metal.9"'))
        with self.assertRaises(ConfigErro) as e:
            compilar_ficha(f, p)
        self.assertIn("4 tons", str(e.exception))
        f, p = carregar(ficha(["a"], simbolos='a = "latao.1"'))
        with self.assertRaises(ConfigErro):
            compilar_ficha(f, p)

    def test_id_luz_e_campos(self):
        self.assertEqual(self.erro(ficha(["a"], fid="Item/Exemplo")).campo, "id")
        self.assertEqual(self.erro(ficha(["a"], luz="norte")).campo, "luz")
        self.assertEqual(self.erro("id = \"item/x\"\n").campo, "perfil")

    def test_varios_quadros_sem_animacao(self):
        self.assertEqual(self.erro(ficha(["a", "a"])).campo, "quadro")

    def test_simbolo_ponto_e_proibido(self):
        self.assertIn("simbolos", self.erro(ficha(["a"], simbolos='"." = "metal.1"')).campo)

    def test_paleta_cor_invalida(self):
        pasta = Path(tempfile.mkdtemp())
        (pasta / "p.toml").write_text('[rampas]\nm = ["#12345"]\n', encoding="utf-8")
        with self.assertRaises(ConfigErro) as e:
            carregar_paleta(pasta / "p.toml")
        self.assertEqual((e.exception.arquivo, e.exception.campo), ("p.toml", "rampas.m[1]"))


if __name__ == "__main__":
    unittest.main()
