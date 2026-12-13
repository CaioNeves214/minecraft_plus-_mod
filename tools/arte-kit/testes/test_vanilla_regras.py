"""Aceite das regras: a arte da Mojang não pode ser barrada (só P01 e P03, que são contrato do perfil)."""

import unittest
import zipfile
from collections import Counter

from artekit import calibrar, medidas
from artekit import regras2d as r2
from artekit.config import Perfil
from artekit.png import PngErro, ler_png
from testes.ajuda import jar_vanilla


@unittest.skipUnless(jar_vanilla(), "defina ARTE_MOD_DIR ou ARTE_VANILLA_JAR para usar o jar vanilla")
class TestRegrasNoVanilla(unittest.TestCase):
    def test_nenhum_bloqueio_acima_de_1_por_cento(self):
        vanilla = calibrar.calibrar(jar_vanilla())
        with zipfile.ZipFile(jar_vanilla()) as zf:
            nomes = [n for n in zf.namelist() if n.endswith(".png")]
            for cat, prefixo in calibrar.CATEGORIAS.items():
                perfil = Perfil(cat, None, False, None, cat)
                lim = r2.Limites(perfil, vanilla)
                total, bloqueios, avisos = 0, Counter(), Counter()
                for nome in nomes:
                    if not nome.startswith(calibrar.PREFIXO + prefixo):
                        continue
                    try:
                        img = ler_png(zf.read(nome))
                    except PngErro:
                        continue
                    if medidas.vazia(img):
                        continue
                    total += 1
                    achados = r2.regras_estatisticas(nome, nome, img, perfil, lim, "topo-esquerda")
                    achados += r2.p01_nome(nome, nome.removeprefix(calibrar.PREFIXO))
                    bloqueios.update({a.regra for a in achados if a.bloqueia})
                    avisos.update({a.regra for a in achados if not a.bloqueia})
                self.assertEqual(total, vanilla["categorias"][cat]["n"])
                for regra, n in bloqueios.items():
                    self.assertLessEqual(n / total, r2.LIMITE_VANILLA, f"{cat} {regra}")
                for regra, n in avisos.items():  # cada limite corta 5%; P08 e P10 somam dois
                    self.assertLessEqual(n / total, .16, f"{cat} {regra}")


if __name__ == "__main__":
    unittest.main()
