import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import arte
from artekit import calibrar, decompor
from artekit.config import carregar_ficha, carregar_paleta
from artekit.grade import compilar_ficha
from artekit.png import Imagem, PngErro, gravar_png, ler_png
from testes.ajuda import jar_vanilla

T = (0, 0, 0, 0)


def imagem_exemplo():
    pix = [T] * 16
    for i, c in enumerate([(10, 10, 10, 255), (200, 50, 50, 255), (200, 50, 50, 128), (30, 200, 90, 255)]):
        pix[5 + i] = c
    pix[0] = (7, 7, 7, 0)  # RGB sob alfa 0 se perde, de propósito
    return Imagem(4, 4, pix)


def ida_e_volta(img, fid="item/x", quadros=1):
    with tempfile.TemporaryDirectory() as pasta:
        f, p = decompor.decompor(img, fid, "item", pasta, quadros)
        return compilar_ficha(carregar_ficha(f), carregar_paleta(p))


class TestDecompor(unittest.TestCase):
    def test_ida_e_volta_pixels_identicos(self):
        img = imagem_exemplo()
        (s,) = ida_e_volta(img)
        self.assertEqual(s.imagem.pixels, img.normalizada().pixels)

    def test_alfa_parcial_vira_rampa_com_alfa(self):
        pasta = Path(tempfile.mkdtemp())
        _, p = decompor.decompor(imagem_exemplo(), "item/x", "item", pasta)
        pal = carregar_paleta(p)
        self.assertEqual(sorted(pal.alfa.values()), [128])

    def test_rampas_de_no_maximo_seis_tons(self):
        pix = [(i * 3, i * 2, i, 255) for i in range(1, 15)]
        img = Imagem(7, 2, pix)
        rampas, _, _, _ = decompor.montar(img)
        self.assertEqual(sorted(len(r) for r in rampas.values()), [4, 5, 5])

    def test_animacao_em_tira_vertical(self):
        a = [(1, 1, 1, 255)] * 4 + [(9, 9, 9, 255)] * 4
        img = Imagem(2, 4, a)
        saidas = ida_e_volta(img, quadros=2)
        self.assertEqual(saidas[0].imagem.pixels, img.pixels)
        self.assertEqual(saidas[0].mcmeta, {"animation": {"frametime": 1}})

    def test_recusa_sobrescrever_e_imagem_vazia(self):
        pasta = Path(tempfile.mkdtemp())
        decompor.decompor(imagem_exemplo(), "item/x", "item", pasta)
        with self.assertRaises(decompor.DecomporErro):
            decompor.decompor(imagem_exemplo(), "item/x", "item", pasta)
        with self.assertRaises(decompor.DecomporErro):
            decompor.decompor(Imagem(1, 1, [T]), "item/y", "item", pasta)

    def test_cli_compilar_e_decompor(self):
        pasta = Path(tempfile.mkdtemp())
        png = pasta / "x.png"
        png.write_bytes(gravar_png(imagem_exemplo()))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(arte.main(["decompor", str(png), "--id", "item/x", "--perfil", "item",
                                        "--saida", str(pasta / "d")]), 0)
            self.assertEqual(arte.main(["--config", str(pasta / "nada.toml"), "compilar",
                                        str(pasta / "d/fichas/item/x.toml"),
                                        "--paletas", str(pasta / "d/paletas"),
                                        "--saida", str(pasta / "o")]), 0)
        self.assertEqual(ler_png((pasta / "o/item/x.png").read_bytes()).pixels,
                         imagem_exemplo().normalizada().pixels)

    def test_cli_erro_tem_codigo_1(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(arte.main(["--config", "/nao/existe.toml", "compilar", "/nao/existe.toml",
                                        "--paletas", "/tmp"]), 1)
        self.assertIn("ERRO |", err.getvalue())


def _jar_sintetico():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        base = calibrar.PREFIXO + "item/"
        for i in range(20):
            pix = [(i * 5, 0, 0, 255), (255, 255, 255, 255)] * 8
            z.writestr(f"{base}t{i}.png", gravar_png(Imagem(4, 4, pix)))
        z.writestr(base + "vazio.png", gravar_png(Imagem(1, 1, [T])))
        z.writestr(base + "ruim.png", b"lixo")
    buf.seek(0)
    return buf


class TestCalibrar(unittest.TestCase):
    def test_jar_sintetico(self):
        dados = calibrar.calibrar(_jar_sintetico())
        item = dados["categorias"]["item"]
        self.assertEqual(item["n"], 20)
        self.assertEqual(item["vazios_ignorados"], 1)
        self.assertEqual(len(item["recusados"]), 1)
        self.assertEqual(item["cores"]["p50"], 2)
        self.assertEqual(len(item["amostras"]["cores"]), 20)
        self.assertEqual(dados["categorias"]["block"], {"n": 0, "vazios_ignorados": 0})
        json.dumps(dados)  # serializável
        self.assertIn("sem imagens", calibrar.tabela(dados))


@unittest.skipUnless(jar_vanilla(), "defina ARTE_MOD_DIR ou ARTE_VANILLA_JAR para usar o jar vanilla")
class TestComVanilla(unittest.TestCase):
    def test_tabela_do_plano(self):
        d = calibrar.calibrar(jar_vanilla())["categorias"]
        esperado = {
            "item": (604, (10, 17, 20), 2, .28, 53),
            "block": (1011, (8, 42, 206), 60, .68, 7),
            "entity": (524, (17, 62, 86), 98, .50, 20),
            "gui_hud": (75, (4, 93, 188), 12, .50, 11),
            "mob_effect": (39, (8, 16, 29), 0, .22, 79),
        }
        for nome, (n, cores, parcial, orf, contr) in esperado.items():
            c = d[nome]
            self.assertEqual(c["n"], n, nome)
            self.assertEqual((c["cores"]["p50"], c["cores"]["p95"], c["cores"]["p99"]), cores, nome)
            self.assertEqual(c["alfa_parcial"], parcial, nome)
            self.assertAlmostEqual(c["orfaos_p95"], orf, 2, nome)
            self.assertEqual(round(c["contraste_p5"]), contr, nome)
        self.assertAlmostEqual(d["item"]["luz"]["mediana"], 9.6, 1)
        self.assertAlmostEqual(d["item"]["luz"]["p5"], -19.7, 1)

    def test_ida_e_volta_de_todos_os_itens_vanilla(self):
        total = 0
        with zipfile.ZipFile(jar_vanilla()) as zf:
            nomes = [n for n in sorted(zf.namelist())
                     if n.startswith(calibrar.PREFIXO + "item/") and n.endswith(".png")]
            for nome in nomes:
                img = ler_png(zf.read(nome))
                if (img.largura, img.altura) != (16, 16):
                    continue
                total += 1
                if not any(p[3] for p in img.pixels):
                    continue  # item totalmente transparente não tem ficha
                (s,) = ida_e_volta(img, "item/" + Path(nome).stem)
                self.assertEqual(s.imagem.pixels, img.normalizada().pixels, nome)
        self.assertEqual(total, 605)


if __name__ == "__main__":
    unittest.main()
