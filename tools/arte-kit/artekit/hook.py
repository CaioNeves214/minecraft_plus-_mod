"""Adaptador dos hooks do Claude Code: `arte.py hook pre|pos|parar`, JSON do hook em stdin.

- `pre`   (PreToolUse): nega ou pede confirmação para ferramentas do Blockbench MCP listadas em `[mcp]`
          do arte.toml, e para qualquer tentativa de aprovar arte sem o usuário (`arte.py aprovar`,
          escrita direta em `aprovados.lock`).
- `pos`   (PostToolUse): compara o instantâneo dos arquivos de arte; nada mudou = silêncio; mudou =
          valida só o alterado e devolve o resultado como `additionalContext`.
- `parar` (Stop): bloqueia o fim do turno se ESTA sessão deixou bloqueio pendente. Com
          `stop_hook_active` (ou depois de 3 falhas) libera e avisa com `systemMessage`.

Regras de ouro: erro interno nunca trava a sessão (vai para `build/arte/hook.log`, avisa, sai 0), e o
caminho "nada mudou" não importa o validador (só `estado` e `config`).
"""

import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

from .config import ConfigErro, carregar_config
from .estado import (ESCALAR, PARAR, fotografar, gravar_estado, ler_estado, mudancas,
                     registrar_tentativa, sha_bytes)

MODOS = ("pre", "pos", "parar")
PREFIXO_MCP = "mcp__blockbench__"
PADRAO_NEGAR = ("risky_eval", "place_mesh", "create_sphere", "create_cylinder", "create_polyhedron")
PADRAO_CONFIRMAR = ("trigger_action", "emulate_clicks", "gradient_tool")
MAX_LINHAS = 10
TUDO = "(tudo)"
PROJETO = "projeto"
RE_APROVAR = re.compile(r"arte\.py\b.*\baprovar\b")

AVISO_ESCALAR = ("2ª falha da mesma regra: escale para Opus (rode o agente com model opus, "
                 "ou peça ao usuário para trocar o modelo).")
AVISO_PARAR = ("PARE: 3ª falha da mesma regra, ou os bloqueios não diminuíram em 2 tentativas. "
               "Entregue ao usuário o relatório abaixo; não tente de novo.")


class Contexto:
    """Raiz do mod, `arte.toml` (ou o erro de lê-lo) e os caminhos do estado local."""

    def __init__(self, raiz, cfg, erro):
        self.raiz, self.cfg, self.erro = raiz, cfg, erro
        saida = cfg.caminho("saida") if cfg else raiz / "build" / "arte"
        self.estado = saida / "estado.json"
        self.log = saida / "hook.log"

    def rel(self, caminho):
        try:
            return Path(caminho).resolve().relative_to(self.raiz).as_posix()
        except ValueError:
            return Path(caminho).as_posix()

    def pastas(self):
        """O que o instantâneo observa: arte/, as texturas, os modelos e o inventário."""
        if self.cfg is None:
            return ["arte"]
        cfg, pastas = self.cfg, {self.rel(self.cfg.origem.parent)}
        for chave in ("texturas", "modelos", "modelos_json", "inventario"):
            pastas.add(self.rel(cfg.caminho(chave)))
        return sorted(pastas)

    def inteiros(self):
        """Arquivos cuja mudança pede a verificação do projeto todo (não mapeiam para uma peça)."""
        return {self.rel(self.cfg.caminho(c)) for c in ("lock", "vanilla", "inventario")}


def achar_raiz(*dicas):
    for dica in dicas:
        if not dica:
            continue
        base = Path(dica).resolve()
        for pasta in (base, *base.parents):
            if (pasta / "arte" / "arte.toml").is_file():
                return pasta
    return None


def contexto(payload, raiz=None):
    pasta = achar_raiz(raiz, os.environ.get("CLAUDE_PROJECT_DIR"), payload.get("cwd"), os.getcwd())
    if pasta is None:
        return None  # o kit não está instalado aqui: os hooks ficam em silêncio
    try:
        return Contexto(pasta, carregar_config(pasta / "arte" / "arte.toml"), None)
    except ConfigErro as e:
        return Contexto(pasta, None, e)


# ---------------------------------------------------------------- pre

def _decisao(decisao, motivo):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decisao,
                                   "permissionDecisionReason": motivo}}


def _aprovacao(ctx, nome, entrada):
    """Aprovar arte é decisão do usuário: pede confirmação em vez de deixar o agente aprovar sozinho."""
    if nome == "Bash":
        cmd = str(entrada.get("command", ""))
        mexe = "aprovados.lock" in cmd or RE_APROVAR.search(cmd)
    elif nome in ("Write", "Edit"):
        mexe = Path(str(entrada.get("file_path", ""))).name == "aprovados.lock"
    else:
        return None
    if not mexe:
        return None
    return _decisao("ask", "ARTE | aprovados.lock | aprovação pelo agente | só o usuário aprova arte | "
                           "mostre a prancha ao usuário e deixe-o confirmar")


def pre(ctx, payload):
    nome, entrada = str(payload.get("tool_name", "")), payload.get("tool_input") or {}
    if nome.startswith(PREFIXO_MCP):
        ferramenta = nome[len(PREFIXO_MCP):]
        mcp = ctx.cfg.bruto.get("mcp", {}) if ctx and ctx.cfg else {}
        if ferramenta in mcp.get("negar", PADRAO_NEGAR):
            return _decisao("deny", f"ARTE | {ferramenta} | ferramenta negada em [mcp] negar do arte.toml | "
                                    "malha livre e eval arbitrário não passam pelo kit | use cubos e planos")
        if ferramenta in mcp.get("confirmar", PADRAO_CONFIRMAR):
            return _decisao("ask", f"ARTE | {ferramenta} | ferramenta com confirmação em [mcp] confirmar | "
                                   "pode alterar o modelo sem passar pelo kit | confirme com o usuário")
        return None
    if ctx is None:
        return None
    return _aprovacao(ctx, nome, entrada)


# ---------------------------------------------------------------- validação

def _validar(ctx, alvos):
    """Achados dos `alvos` (nomes de alvo; `TUDO` = projeto inteiro). Erro de leitura vira achado ERRO."""
    from .entrega import Projeto
    from .regras2d import ERRO, achado
    cfg = ctx.cfg
    try:
        if cfg is None:
            cfg = carregar_config(ctx.raiz / "arte" / "arte.toml")
        proj = Projeto(cfg)
    except ConfigErro as e:
        return [achado(ERRO, PROJETO, e.arquivo, f"{e.campo} {e.motivo}", "arquivo legível", "corrija o arquivo")]
    if TUDO in alvos:
        return proj.verificar()
    return proj.verificar([a for a in alvos if a != PROJETO]) if alvos != [PROJETO] else []


def _alvos_mudados(ctx, rels):
    """{alvo: [arquivos]} dos arquivos mudados. Fora de ficha, paleta, direção, config, textura e modelo: ignora."""
    from .entrega import EntregaErro, Projeto
    mapa, inteiros = {}, ctx.inteiros() if ctx.cfg else set()
    proj = None
    for rel in rels:
        if ctx.cfg is None:
            mapa.setdefault(PROJETO, []).append(rel)
        elif rel in inteiros:
            mapa.setdefault(TUDO, []).append(rel)
        else:
            try:
                proj = proj or Projeto(ctx.cfg)
                mapa.setdefault(proj.resolver(str(ctx.raiz / rel)), []).append(rel)
            except ConfigErro:
                mapa.setdefault(PROJETO, []).append(rel)
            except EntregaErro:
                continue
    return mapa


def _resumo(achados):
    b = [a for a in achados if a.bloqueia]
    return b, [a for a in achados if not a.bloqueia]


def _atualizar_pendentes(estado, sessao, alvo, bloqueios):
    """Alvo limpo sai de todas as sessões; alvo com bloqueio fica pendente na sessão que o tocou."""
    pend = estado.setdefault("pendentes", {})
    for s in list(pend):
        pend[s].pop(alvo, None)
        if not pend[s]:
            del pend[s]
    if bloqueios and sessao:
        pend.setdefault(sessao, {})[alvo] = sorted({a.regra for a in bloqueios})


def _texto(blocos):
    """Junta blocos (cabeçalho, avisos, achados) respeitando o teto de linhas."""
    linhas = [l for bloco in blocos for l in bloco]
    if len(linhas) > MAX_LINHAS:
        corte = len(linhas) - MAX_LINHAS + 1
        linhas = linhas[:MAX_LINHAS - 1] + [f"... e mais {corte} linha(s): rode `arte.py verificar <alvo>`"]
    return "\n".join(linhas)


def _bloco(alvo, achados, nivel):
    b, a = _resumo(achados)
    cab = f"ARTE | {alvo} | {len(b)} bloqueio(s), {len(a)} aviso(s)"
    linhas = [cab]
    if nivel == ESCALAR:
        linhas.append(AVISO_ESCALAR)
    elif nivel == PARAR:
        linhas.append(AVISO_PARAR)
    return linhas + [("BLOQUEIA " if x.bloqueia else "AVISA ") + x.linha() for x in b + a]


def _contexto_pos(texto):
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": texto}}


def pos(ctx, payload):
    """Instantâneo antes/depois; valida só o que mudou. Devolve o JSON de saída ou None (silêncio)."""
    estado = ler_estado(ctx.estado)
    antes = estado.get("foto")
    depois = fotografar(ctx.raiz, ctx.pastas(), antes)
    if antes is None:  # primeira vez: só marca o ponto de partida
        estado["foto"] = depois
        gravar_estado(ctx.estado, estado)
        return None
    mud = mudancas(antes, depois)
    if not mud:
        if depois != antes:  # só a data mudou: guarda, para não recalcular hash na próxima
            estado["foto"] = depois
            gravar_estado(ctx.estado, estado)
        return None
    sessao = str(payload.get("session_id", ""))
    estado["foto"] = depois
    blocos = []
    for alvo, rels in sorted(_alvos_mudados(ctx, mud).items()):
        achados = _validar(ctx, [alvo])
        bloqueios, _ = _resumo(achados)
        sha = sha_bytes("\n".join(f"{r}:{depois[r][2] if r in depois else 'apagado'}" for r in sorted(rels)).encode())
        falhava = alvo in estado.get("tentativas", {})
        nivel = registrar_tentativa(estado, alvo, sha, [a.regra for a in bloqueios])
        _atualizar_pendentes(estado, sessao, alvo, bloqueios)
        if achados:
            blocos.append(_bloco(alvo, achados, nivel))
        elif falhava:
            blocos.append([f"ARTE | {alvo} | corrigido: nenhum bloqueio, nenhum aviso"])
    gravar_estado(ctx.estado, estado)
    return _contexto_pos(_texto(blocos)) if blocos else None


# ---------------------------------------------------------------- parar

def parar(ctx, payload):
    """Fim do turno: bloqueia se esta sessão deixou bloqueio pendente (revalidado agora)."""
    sessao = str(payload.get("session_id", ""))
    estado = ler_estado(ctx.estado)
    pendentes = list(estado.get("pendentes", {}).get(sessao, {}))
    if not pendentes:
        return None  # sessão que não tocou em arte, ou já resolveu tudo
    ainda, niveis, blocos = {}, [], []
    for alvo in sorted(pendentes):
        achados = _validar(ctx, [alvo])
        bloqueios, _ = _resumo(achados)
        sha = estado.get("tentativas", {}).get(alvo, {}).get("sha") or "parar"
        nivel = registrar_tentativa(estado, alvo, sha, [a.regra for a in bloqueios])
        _atualizar_pendentes(estado, sessao, alvo, bloqueios)
        if bloqueios:
            ainda[alvo] = sorted({a.regra for a in bloqueios})
            niveis.append(nivel)
            blocos.append(_bloco(alvo, bloqueios, nivel))
    gravar_estado(ctx.estado, estado)
    if not ainda:
        return None
    resumo = "; ".join(f"{alvo} ({', '.join(regras)})" for alvo, regras in ainda.items())
    if payload.get("stop_hook_active") or PARAR in niveis:
        return {"systemMessage": f"ARTE REPROVADA, pendente: {resumo}"}
    razao = ("ARTE: esta sessão deixou bloqueio pendente. Corrija e rode `arte.py verificar <alvo>`, "
             "ou explique ao usuário por que não dá.\n" + _texto(blocos))
    return {"decision": "block", "reason": razao}


# ---------------------------------------------------------------- entrada

FUNCOES = {"pre": pre, "pos": pos, "parar": parar}


def executar(modo, payload, raiz=None):
    """Roda um hook e devolve o dicionário de saída (ou None). Exceções sobem; `principal` as trata."""
    ctx = contexto(payload, raiz)
    if modo == "pre":
        return pre(ctx, payload)
    if ctx is None:
        return None
    return FUNCOES[modo](ctx, payload)


def _registrar_erro(payload, raiz=None):
    try:
        pasta = achar_raiz(raiz, os.environ.get("CLAUDE_PROJECT_DIR"), payload.get("cwd"), os.getcwd())
        if pasta is not None:
            log = pasta / "build" / "arte" / "hook.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')}\n{traceback.format_exc()}\n")
            return "build/arte/hook.log"
    except OSError:
        pass
    return "stderr"


def principal(modo, entrada=None, saida=None, raiz=None):
    """Lê o JSON do hook, escreve a resposta e devolve o código de saída (sempre 0)."""
    entrada, saida = entrada or sys.stdin, saida or sys.stdout
    payload = {}
    try:
        texto = entrada.read()
        payload = json.loads(texto) if texto.strip() else {}
        if not isinstance(payload, dict):
            raise ValueError("o JSON do hook não é um objeto")
        resposta = executar(modo, payload, raiz)
    except Exception:  # noqa: BLE001 - um hook com defeito não pode travar a sessão
        onde = _registrar_erro(payload, raiz)
        resposta = {"systemMessage": f"arte hook ({modo}): erro interno, nada foi validado (ver {onde})"}
        if onde == "stderr":
            traceback.print_exc()
    if resposta:
        saida.write(json.dumps(resposta, ensure_ascii=False) + "\n")
    return 0
