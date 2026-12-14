import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from artekit import instalar
from artekit.config import ConfigErro, carregar_config
from artekit.png import Imagem, gravar_png

ARTE_PY = Path(__file__).resolve().parent.parent / "arte.py"


def rodar(*args, cwd):
    return subprocess.run([sys.executable, str(ARTE_PY), *args], cwd=cwd, capture_output=True, text=True)


class TesteInstalar(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="arte_inst_")).resolve()
        self.addCleanup(shutil.rmtree, self.raiz)

    def jar(self):
        import zipfile
        caminho = self.raiz / "vanilla.jar"
        with zipfile.ZipFile(caminho, "w") as zf:
            for pasta in ("item", "block", "entity", "gui/sprites/hud", "mob_effect"):
                img = Imagem(16, 16, [(10, 20, 30, 255) if i % 3 else (200, 90, 40, 255) for i in range(256)])
                zf.writestr(f"assets/minecraft/textures/{pasta}/a.png", gravar_png(img))
        return caminho

    def test_cria_o_esqueleto_e_o_verificar_so_cobra_a_aprovacao(self):
        linhas = instalar.instalar(self.raiz, "outro_mod", jar=self.jar())
        self.assertTrue(all(l.startswith("criado") for l in linhas), linhas)
        cfg = carregar_config(self.raiz / "arte/arte.toml")
        self.assertEqual(cfg.modid, "outro_mod")
        self.assertIn("item", cfg.perfis)
        self.assertTrue((self.raiz / "arte/vanilla.json").exists())
        r = rodar("verificar", "--tudo", cwd=self.raiz)
        self.assertEqual(r.returncode, 1)
        self.assertEqual({l.split("|")[0].strip() for l in r.stdout.splitlines() if l.startswith("  ")}, {"C03"})
        self.assertEqual(rodar("aprovar", "direcao", "config", cwd=self.raiz).returncode, 0)
        r = rodar("verificar", "--tudo", cwd=self.raiz)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nao_sobrescreve_nada(self):
        instalar.instalar(self.raiz, "outro_mod", jar=self.jar())
        (self.raiz / "arte/DIRECAO.md").write_text("meu texto", encoding="utf-8")
        linhas = instalar.instalar(self.raiz, "outro_mod", jar=self.jar())
        self.assertTrue(all(l.startswith("mantido") for l in linhas), linhas)
        self.assertEqual((self.raiz / "arte/DIRECAO.md").read_text(encoding="utf-8"), "meu texto")

    def test_legado_registra_o_sha256_dos_pngs_existentes(self):
        tex = self.raiz / "src/main/resources/assets/outro_mod/textures/gui"
        tex.mkdir(parents=True)
        (tex / "x.png").write_bytes(gravar_png(Imagem(2, 2, [(1, 2, 3, 255)] * 4)))
        instalar.instalar(self.raiz, "outro_mod", legado_motivo="placeholder", jar=self.jar())
        cfg = carregar_config(self.raiz / "arte/arte.toml")
        self.assertEqual(list(cfg.legado), ["gui/x.png"])

    def test_instala_agentes_e_skill_com_o_modid(self):
        instalar.instalar(self.raiz, "outro_mod", jar=self.jar())
        produtor = (self.raiz / ".claude/agents/arte-produtor.md").read_text(encoding="utf-8")
        self.assertIn("model: opus\neffort: high\n", produtor)
        self.assertIn("- outro_mod-textures", produtor)
        self.assertNotIn("blockbench", produtor.split("---")[1])
        inspetor = (self.raiz / ".claude/agents/arte-inspetor.md").read_text(encoding="utf-8")
        self.assertIn("model: opus\neffort: high\ntools: Read\n", inspetor)
        skill = (self.raiz / ".claude/skills/outro_mod-textures/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: outro_mod-textures", skill)
        for texto in (produtor, inspetor, skill):
            self.assertNotIn("@MODID@", texto)

    def test_modid_invalido(self):
        with self.assertRaises(ConfigErro):
            instalar.instalar(self.raiz, "Mod Ruim")

    def test_sem_jar_avisa_e_nao_quebra(self):
        linhas = instalar.instalar(self.raiz, "outro_mod")
        self.assertTrue(any(l.startswith("aviso") for l in linhas), linhas)


if __name__ == "__main__":
    unittest.main()
