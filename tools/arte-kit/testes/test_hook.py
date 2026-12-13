import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

from artekit import hook
from testes.mod_exemplo import SIMBOLOS, Mod, texto_ficha

ARTE_PY = Path(__file__).resolve().parent.parent / "arte.py"


class Base(unittest.TestCase):
    def setUp(self):
        self.mod = Mod()
        self.addCleanup(self.mod.apagar)
        self.n = 0
        self.rodar("pos")  # ponto de partida do instantâneo

    def rodar(self, modo, texto=None, **payload):
        payload.setdefault("session_id", "s1")
        saida = io.StringIO()
        codigo = hook.principal(modo, io.StringIO(texto if texto is not None else json.dumps(payload)),
                                saida, raiz=self.mod.raiz)
        self.assertEqual(codigo, 0)
        return json.loads(saida.getvalue()) if saida.getvalue() else None

    def ficha_ruim(self, fid="item/ruim"):
        """Símbolo fora da rampa (P02): o conteúdo muda a cada chamada, a regra é sempre a mesma."""
        self.n += 1
        self.mod.escrever(f"arte/fichas/{fid}.toml", texto_ficha(
            fid=fid, simbolos={**SIMBOLOS, "a": "metal.9"}, extra="# tentativa " + "x" * self.n))

    def ficha_boa(self, fid="item/gema"):
        self.n += 1
        self.mod.escrever(f"arte/fichas/{fid}.toml", texto_ficha(fid=fid, extra="# ok " + "x" * self.n))

    def contexto(self, saida):
        return saida["hookSpecificOutput"]["additionalContext"]


class TestModelo(Base):
    ALVO = "modelo:arte/modelos/block/x.bbmodel"

    def modelo(self, rotacao):
        self.mod.escrever("arte/modelos/block/x.bbmodel", json.dumps({
            "meta": {"model_format": "java_block"}, "textures": [],
            "elements": [{"name": "a", "type": "cube", "from": [0, 0, 0], "to": [4, 4, 4],
                          "rotation": [0, rotacao, 0], "faces": {}}]}))

    def test_modelo_ruim_avisa_no_pos_e_segura_o_parar(self):
        self.modelo(30)
        texto = self.contexto(self.rodar("pos"))
        self.assertIn(self.ALVO, texto)
        self.assertIn("BLOQUEIA M02", texto)
        self.assertEqual(self.rodar("parar")["decision"], "block")
        self.modelo(45)
        self.assertIn("corrigido", self.contexto(self.rodar("pos")))
        self.assertIsNone(self.rodar("parar"))

    def test_json_publicado_e_apagado(self):
        rel = "src/main/resources/assets/exemplo/models/block/x.json"
        self.mod.escrever(rel, "{ruim")
        self.assertIn("BLOQUEIA ERRO", self.contexto(self.rodar("pos")))
        (self.mod.raiz / rel).unlink()
        self.rodar("pos")
        self.assertIsNone(self.rodar("parar"))


class TestPre(Base):
    def pre(self, nome, **entrada):
        return self.rodar("pre", tool_name=nome, tool_input=entrada)

    def decisao(self, saida):
        return saida["hookSpecificOutput"]["permissionDecision"]

    def test_blockbench_negado_e_com_confirmacao(self):
        self.assertEqual(self.decisao(self.pre("mcp__blockbench__risky_eval", code="1")), "deny")
        self.assertEqual(self.decisao(self.pre("mcp__blockbench__create_sphere")), "deny")
        self.assertEqual(self.decisao(self.pre("mcp__blockbench__emulate_clicks")), "ask")
        self.assertIsNone(self.pre("mcp__blockbench__add_cube"))
        self.assertIsNone(self.pre("mcp__outro__risky_eval"))

    def test_lista_vem_do_arte_toml(self):
        arte = (self.mod.raiz / "arte/arte.toml")
        arte.write_text(arte.read_text() + '\n[mcp]\nnegar = ["add_cube"]\nconfirmar = []\n')
        self.assertEqual(self.decisao(self.pre("mcp__blockbench__add_cube")), "deny")
        self.assertIsNone(self.pre("mcp__blockbench__risky_eval"))

    def test_arte_toml_quebrado_usa_a_lista_padrao(self):
        (self.mod.raiz / "arte/arte.toml").write_text("isto não é toml [[[")
        self.assertEqual(self.decisao(self.pre("mcp__blockbench__risky_eval")), "deny")

    def test_aprovar_pede_confirmacao(self):
        ask = self.pre("Bash", command="python3 tools/arte-kit/arte.py aprovar item/x")
        self.assertEqual(self.decisao(ask), "ask")
        self.assertEqual(self.decisao(self.pre("Bash", command="echo x > arte/aprovados.lock")), "ask")
        self.assertEqual(self.decisao(self.pre("Write", file_path="/m/arte/aprovados.lock", content="")), "ask")
        self.assertIsNone(self.pre("Bash", command="python3 tools/arte-kit/arte.py verificar --tudo"))
        self.assertIsNone(self.pre("Write", file_path="/m/arte/fichas/item/x.toml", content=""))

    def test_sem_o_kit_instalado_fica_calado(self):
        outro = Path(self.mod.raiz.parent / "sem_kit_vazio")
        outro.mkdir(exist_ok=True)
        self.addCleanup(outro.rmdir)
        saida = io.StringIO()
        old = os.environ.pop("CLAUDE_PROJECT_DIR", None)
        cwd = os.getcwd()
        try:
            os.chdir(outro)
            hook.principal("pos", io.StringIO(json.dumps({"cwd": str(outro)})), saida)
        finally:
            os.chdir(cwd)
            if old is not None:
                os.environ["CLAUDE_PROJECT_DIR"] = old
        self.assertEqual(saida.getvalue(), "")


class TestPos(Base):
    def test_nada_mudou_silencio_e_rapido(self):
        t = time.perf_counter()
        self.assertIsNone(self.rodar("pos"))
        self.assertLess(time.perf_counter() - t, 0.15)

    def test_nada_mudou_no_processo_real(self):
        """`arte.py hook pos` de ponta a ponta, como o Claude Code o chama."""
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.mod.raiz))
        entrada = json.dumps({"session_id": "s1", "cwd": str(self.mod.raiz)})
        subprocess.run([sys.executable, "-B", str(ARTE_PY), "hook", "pos"], input=entrada, text=True, env=env, check=True)
        t = time.perf_counter()
        r = subprocess.run([sys.executable, "-B", str(ARTE_PY), "hook", "pos"], input=entrada, text=True,
                           capture_output=True, env=env)
        self.assertLess(time.perf_counter() - t, 0.15)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_so_a_data_mudou_nao_e_mudanca(self):
        self.ficha_ruim()
        self.rodar("pos")
        os.utime(self.mod.raiz / "arte/fichas/item/ruim.toml", (1, 1))
        self.assertIsNone(self.rodar("pos"))

    def test_ficha_ruim_devolve_a_regra(self):
        self.ficha_ruim()
        texto = self.contexto(self.rodar("pos"))
        self.assertIn("ARTE | item/ruim", texto)
        self.assertIn("BLOQUEIA P02 |", texto)
        self.assertLessEqual(len(texto.splitlines()), hook.MAX_LINHAS)
        self.assertIsNone(self.rodar("pos"))  # já avisou: sem mudança, sem repetir

    def test_ficha_boa_fica_calada(self):
        self.ficha_boa()
        self.assertIsNone(self.rodar("pos"))

    def test_corrigir_avisa_que_ficou_ok(self):
        self.ficha_ruim()
        self.rodar("pos")
        self.ficha_boa("item/ruim")
        self.assertIn("corrigido", self.contexto(self.rodar("pos")))

    def test_mesma_falha_1_2_3_vezes(self):
        textos = []
        for _ in range(3):
            self.ficha_ruim()
            textos.append(self.contexto(self.rodar("pos")))
        self.assertNotIn("Opus", textos[0])
        self.assertNotIn("PARE", textos[0])
        self.assertIn("Opus", textos[1])
        self.assertIn("PARE", textos[2])

    def test_voltar_ao_mesmo_conteudo_nao_e_tentativa(self):
        self.ficha_ruim()
        self.rodar("pos")
        p = self.mod.raiz / "arte/fichas/item/ruim.toml"
        original = p.read_bytes()
        p.write_bytes(original + b"\n")  # mexeu e desfez antes do próximo hook
        p.write_bytes(original)
        self.assertIsNone(self.rodar("pos"))
        estado = json.loads((self.mod.raiz / "build/arte/estado.json").read_text())
        self.assertEqual(estado["tentativas"]["item/ruim"]["falhas"], {"P02": 1})

    def test_mudar_o_inventario_verifica_o_projeto(self):
        self.mod.acrescentar("docs/texturas/README.md", "| `gui/fantasma.png` | 16×16 | x | y |\n")
        self.assertIn("C04", self.contexto(self.rodar("pos")))

    def test_arte_toml_quebrado_vira_erro_e_nao_trava(self):
        (self.mod.raiz / "arte/arte.toml").write_text("isto não é toml [[[")
        texto = self.contexto(self.rodar("pos"))
        self.assertIn("ERRO", texto)

    def test_erro_interno_nao_trava(self):
        saida = self.rodar("pos", texto="{isto não é json")
        self.assertIn("erro interno", saida["systemMessage"])
        self.assertTrue((self.mod.raiz / "build/arte/hook.log").exists())

    def test_erro_dentro_do_validador_nao_trava(self):
        (self.mod.raiz / "arte/vanilla.json").write_text("{")
        saida = self.rodar("pos")
        self.assertIsNotNone(saida)  # ou a mensagem de ERRO, ou o aviso de erro interno; nunca exceção


class TestParar(Base):
    def test_sessao_que_nao_tocou_em_arte(self):
        self.ficha_ruim()
        self.rodar("pos", session_id="outra")
        self.assertIsNone(self.rodar("parar", session_id="s1"))

    def test_sessao_limpa(self):
        self.ficha_boa()
        self.rodar("pos")
        self.assertIsNone(self.rodar("parar"))

    def test_bloqueia_com_pendencia(self):
        self.ficha_ruim()
        self.rodar("pos")
        saida = self.rodar("parar")
        self.assertEqual(saida["decision"], "block")
        self.assertIn("item/ruim", saida["reason"])
        self.assertLessEqual(len(saida["reason"].splitlines()), hook.MAX_LINHAS + 1)

    def test_stop_hook_active_libera_com_aviso(self):
        self.ficha_ruim()
        self.rodar("pos")
        saida = self.rodar("parar", stop_hook_active=True)
        self.assertNotIn("decision", saida)
        self.assertEqual(saida["systemMessage"], "ARTE REPROVADA, pendente: item/ruim (P02)")

    def test_depois_de_tres_falhas_libera(self):
        for _ in range(3):
            self.ficha_ruim()
            self.rodar("pos")
        self.assertIn("ARTE REPROVADA", self.rodar("parar")["systemMessage"])

    def test_corrigido_a_mao_libera(self):
        self.ficha_ruim()
        self.rodar("pos")
        self.ficha_boa("item/ruim")  # o usuário (ou o Blockbench) arruma sem passar por um hook
        self.assertIsNone(self.rodar("parar"))
        self.assertIsNone(self.rodar("parar"))

    def test_apagar_a_ficha_libera(self):
        self.ficha_ruim()
        self.rodar("pos")
        (self.mod.raiz / "arte/fichas/item/ruim.toml").unlink()
        self.assertIsNone(self.rodar("parar"))

    def test_pendencia_e_so_da_sessao_que_causou(self):
        self.ficha_ruim()
        self.rodar("pos", session_id="a")
        self.assertEqual(self.rodar("parar", session_id="a")["decision"], "block")
        self.assertIsNone(self.rodar("parar", session_id="b"))


if __name__ == "__main__":
    unittest.main()
