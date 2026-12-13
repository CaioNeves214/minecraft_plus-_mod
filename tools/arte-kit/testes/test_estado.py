import os
import tempfile
import unittest
from pathlib import Path

from artekit import estado as est
from artekit.config import ConfigErro


class TestTrava(unittest.TestCase):
    def test_ida_e_volta_e_ilegivel(self):
        arq = Path(tempfile.mkdtemp()) / "arte/x.lock"
        self.assertEqual(est.ler_trava(arq), est.Trava())
        t = est.Trava({"arte/DIRECAO.md": "ab"}, {"ferro": {"peca": "item/x", "pixels": "cd"}})
        est.gravar_trava(arq, t)
        self.assertEqual(est.ler_trava(arq), t)
        arq.write_text("[familias.x]\npeca = 'y'\n")
        with self.assertRaises(ConfigErro):
            est.ler_trava(arq)

    def test_fim_de_linha_nao_muda_o_hash(self):
        d = Path(tempfile.mkdtemp())
        (d / "a").write_bytes(b"x\ny\n")
        (d / "b").write_bytes(b"x\r\ny\r\n")
        self.assertEqual(est.sha_texto(d / "a"), est.sha_texto(d / "b"))


class TestInstantaneo(unittest.TestCase):
    def test_mudancas(self):
        d = Path(tempfile.mkdtemp())
        for n in "abc":
            (d / n).write_text(n)
        f1 = est.fotografar(d, ["."])
        self.assertEqual(est.mudancas(f1, est.fotografar(d, ["."], f1)), [])
        (d / "a").write_text("outro")
        (d / "b").unlink()
        (d / "novo").write_text("n")
        os.utime(d / "c", (1, 1))  # só a data: não é mudança
        f2 = est.fotografar(d, ["."], f1)
        self.assertEqual(est.mudancas(f1, f2), ["a", "b", "novo"])
        self.assertEqual(est.fotografar(d, ["nao_existe", "novo"]).keys(), {"novo"})


class TestTentativas(unittest.TestCase):
    def test_mesma_regra_escala_e_para(self):
        e = {}
        passos = [est.registrar_tentativa(e, "x", sha, ["P03"]) for sha in "112233"]
        self.assertEqual(passos, ["normal", "normal", "escalar", "escalar", "parar", "parar"])

    def test_regra_corrigida_zera(self):
        e = {}
        est.registrar_tentativa(e, "x", "1", ["P01", "P03", "P04"])
        est.registrar_tentativa(e, "x", "2", ["P03", "P04"])
        self.assertEqual(est.registrar_tentativa(e, "x", "3", ["P01"]), "normal")
        self.assertEqual(est.registrar_tentativa(e, "x", "4", []), "normal")
        self.assertEqual(e["tentativas"], {})

    def test_total_que_nao_cai_em_duas_tentativas_para(self):
        e = {}
        self.assertEqual([est.registrar_tentativa(e, "x", s, [r]) for s, r in (("1", "P01"), ("2", "P02"), ("3", "P04"))],
                         ["normal", "normal", "parar"])

    def test_estado_corrompido_vira_vazio(self):
        arq = Path(tempfile.mkdtemp()) / "estado.json"
        self.assertEqual(est.ler_estado(arq), {})
        arq.write_text("{lixo")
        self.assertEqual(est.ler_estado(arq), {})
        est.gravar_estado(arq, {"a": 1})
        self.assertEqual(est.ler_estado(arq), {"a": 1})


if __name__ == "__main__":
    unittest.main()
