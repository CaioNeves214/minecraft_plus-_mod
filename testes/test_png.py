import unittest

from artekit.png import Imagem, PngErro, gravar_png, ler_png
from testes.ajuda import empacotar, montar_png


class TestPng(unittest.TestCase):
    def test_ida_e_volta_rgba(self):
        pix = [(i * 10 % 256, 255 - i, i * 3 % 256, 255 if i % 3 else 0) for i in range(12)]
        img = Imagem(4, 3, pix)
        self.assertEqual(ler_png(gravar_png(img)), img)

    def test_todos_os_filtros(self):
        linhas = [bytes((x * 7 + y * 31 + c) & 255 for x in range(5) for c in range(4)) for y in range(10)]
        for f in range(5):
            img = ler_png(montar_png(5, linhas, 6, 8, filtros=(f,)))
            esperado = [tuple(l[i:i + 4]) for l in linhas for i in range(0, 20, 4)]
            self.assertEqual(img.pixels, esperado, f"filtro {f}")
        misto = ler_png(montar_png(5, linhas, 6, 8, filtros=(0, 1, 2, 3, 4)))
        self.assertEqual(misto.pixels, [tuple(l[i:i + 4]) for l in linhas for i in range(0, 20, 4)])

    def test_rgb_e_cinza_alfa(self):
        rgb = ler_png(montar_png(2, [bytes([1, 2, 3, 4, 5, 6])], 2, 8))
        self.assertEqual(rgb.pixels, [(1, 2, 3, 255), (4, 5, 6, 255)])
        ga = ler_png(montar_png(2, [bytes([10, 255, 20, 128])], 4, 8))
        self.assertEqual(ga.pixels, [(10, 10, 10, 255), (20, 20, 20, 128)])

    def test_cinza_baixa_profundidade(self):
        for prof in (1, 2, 4, 8):
            maximo = (1 << prof) - 1
            vals = [i % (maximo + 1) for i in range(5)]
            dados = bytes(vals) if prof == 8 else empacotar(vals, prof)
            img = ler_png(montar_png(5, [dados], 0, prof))
            self.assertEqual([p[0] for p in img.pixels], [v * (255 // maximo) for v in vals], prof)

    def test_indexado_com_trns(self):
        plte = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 9, 9, 9])
        for prof in (2, 4, 8):
            vals = [0, 1, 2, 3, 1]
            dados = bytes(vals) if prof == 8 else empacotar(vals, prof)
            img = ler_png(montar_png(5, [dados], 3, prof, plte=plte, trns=bytes([255, 128, 0])))
            self.assertEqual(img.pixels, [(255, 0, 0, 255), (0, 255, 0, 128), (0, 0, 255, 0),
                                          (9, 9, 9, 255), (0, 255, 0, 128)])

    def test_chave_de_transparencia(self):
        img = ler_png(montar_png(2, [bytes([1, 2, 3, 9, 9, 9])], 2, 8, trns=bytes([0, 9, 0, 9, 0, 9])))
        self.assertEqual([p[3] for p in img.pixels], [255, 0])

    def test_recusa_entrelacado_e_16_bits(self):
        with self.assertRaises(PngErro):
            ler_png(montar_png(1, [bytes(4)], 6, 8, entrelacado=1))
        with self.assertRaises(PngErro):
            ler_png(montar_png(1, [bytes(8)], 6, 16))
        with self.assertRaises(PngErro):
            ler_png(b"nao e png")

    def test_normalizada(self):
        img = Imagem(2, 1, [(5, 6, 7, 0), (1, 2, 3, 255)]).normalizada()
        self.assertEqual(img.pixels, [(0, 0, 0, 0), (1, 2, 3, 255)])


if __name__ == "__main__":
    unittest.main()
