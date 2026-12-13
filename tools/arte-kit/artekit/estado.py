"""Instantâneo de arquivos, contagem de tentativas (antiloop) e a trava `aprovados.lock`.

O instantâneo e as tentativas são estado local (`build/arte/estado.json`, fora do git). A trava
é versionada: qualquer aprovação aparece no diff.
"""

import hashlib
import json
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .config import ConfigErro


def sha_bytes(dados):
    return hashlib.sha256(dados).hexdigest()


def sha_texto(caminho):
    """Hash de arquivo de texto; o fim de linha (CRLF ou LF) não conta."""
    return sha_bytes(Path(caminho).read_bytes().replace(b"\r\n", b"\n"))


def sha_saidas(saidas):
    """Hash dos pixels (e da animação) de todas as saídas de uma ficha."""
    h = hashlib.sha256()
    for s in sorted(saidas, key=lambda s: s.nome):
        im = s.imagem.normalizada()
        h.update(f"{s.nome} {im.largura}x{im.altura} {json.dumps(s.mcmeta, sort_keys=True)}\n".encode())
        h.update(b"".join(bytes(p) for p in im.pixels))
    return h.hexdigest()


def gravar_atomico(caminho, texto):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
    tmp.write_text(texto, encoding="utf-8", newline="\n")
    os.replace(tmp, caminho)


# ---------------------------------------------------------------- trava de aprovação

@dataclass
class Trava:
    arquivos: dict = field(default_factory=dict)  # caminho relativo à raiz -> sha256 do texto
    familias: dict = field(default_factory=dict)  # família -> {"peca": id, "pixels": sha256}


def ler_trava(caminho):
    caminho = Path(caminho)
    if not caminho.exists():
        return Trava()
    try:
        d = tomllib.loads(caminho.read_text(encoding="utf-8"))
        arquivos = {str(k): str(v) for k, v in d.get("arquivos", {}).items()}
        familias = {k: {"peca": v["peca"], "pixels": v["pixels"]} for k, v in d.get("familias", {}).items()}
    except (tomllib.TOMLDecodeError, KeyError, TypeError, AttributeError) as e:
        raise ConfigErro(caminho.name, "(trava)", f"ilegível ({e}); restaure pelo git") from e
    return Trava(arquivos, familias)


def gravar_trava(caminho, trava):
    out = ["# Gerado por `arte.py aprovar`. Só o usuário aprova; não edite à mão.", "", "[arquivos]"]
    out += [f'"{k}" = "{v}"' for k, v in sorted(trava.arquivos.items())]
    for fam, v in sorted(trava.familias.items()):
        out += ["", f"[familias.{fam}]", f'peca = "{v["peca"]}"', f'pixels = "{v["pixels"]}"']
    gravar_atomico(caminho, "\n".join(out) + "\n")


# ---------------------------------------------------------------- instantâneo

def fotografar(raiz, pastas, anterior=None):
    """{caminho relativo: [mtime_ns, tamanho, sha256]} dos arquivos em `pastas` (ou arquivos soltos).

    O hash só é recalculado quando mtime ou tamanho mudou desde `anterior`.
    """
    raiz, anterior, foto = Path(raiz), anterior or {}, {}
    for pasta in pastas:
        base = raiz / pasta
        arquivos = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())
        for p in arquivos:
            rel = p.relative_to(raiz).as_posix()
            try:
                st = p.stat()
                velho = anterior.get(rel)
                if velho and velho[0] == st.st_mtime_ns and velho[1] == st.st_size:
                    foto[rel] = list(velho)
                else:
                    foto[rel] = [st.st_mtime_ns, st.st_size, sha_bytes(p.read_bytes())]
            except FileNotFoundError:
                continue  # apagado entre a listagem e a leitura
    return foto


def mudancas(antes, depois):
    """Caminhos criados, alterados (pelo hash) ou apagados."""
    return sorted(k for k in antes.keys() | depois.keys()
                  if k not in antes or k not in depois or antes[k][2] != depois[k][2])


# ---------------------------------------------------------------- tentativas

NORMAL, ESCALAR, PARAR = "normal", "escalar", "parar"


def registrar_tentativa(estado, alvo, sha, regras):
    """Conta uma tentativa de `alvo` e diz o que fazer: NORMAL, ESCALAR (Opus) ou PARAR (usuário).

    `regras`: IDs que bloqueiam agora, com repetição. Só conta se o conteúdo (`sha`) mudou.
    Duas falhas seguidas da mesma regra escalam. Três, ou o total sem cair por duas tentativas
    seguidas, param. Regra corrigida zera a própria conta; alvo limpo é esquecido.
    """
    tentativas = estado.setdefault("tentativas", {})
    regras = list(regras)
    if not regras:
        tentativas.pop(alvo, None)
        return NORMAL
    t = tentativas.setdefault(alvo, {"sha": None, "falhas": {}, "totais": []})
    if t["sha"] != sha:
        t["sha"] = sha
        t["falhas"] = {r: t["falhas"].get(r, 0) + 1 for r in sorted(set(regras))}
        t["totais"] = (t["totais"] + [len(regras)])[-3:]
    tot = t["totais"]
    if max(t["falhas"].values()) >= 3 or (len(tot) == 3 and tot[0] <= tot[1] <= tot[2]):
        return PARAR
    return ESCALAR if max(t["falhas"].values()) == 2 else NORMAL


def ler_estado(caminho):
    """Estado local; ausente ou corrompido vira vazio (ele é descartável)."""
    try:
        d = json.loads(Path(caminho).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def gravar_estado(caminho, estado):
    gravar_atomico(caminho, json.dumps(estado, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
