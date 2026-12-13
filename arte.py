#!/usr/bin/env python3
"""CLI do mc-arte-kit. Só biblioteca padrão. Uso: `python3 arte.py <comando> --help`."""

import argparse
import glob
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

if sys.argv[1:2] == ["hook"]:  # caminho rápido dos hooks: não importa o validador à toa
    from artekit.hook import MODOS, principal
    if len(sys.argv) == 3 and sys.argv[2] in MODOS:
        sys.exit(principal(sys.argv[2]))
    sys.exit(f"uso: arte.py hook {'|'.join(MODOS)}  (JSON do hook em stdin)")

from artekit import calibrar as cal  # noqa: E402
from artekit import decompor as dec  # noqa: E402
from artekit import entrega as ent  # noqa: E402
from artekit import instalar as ins  # noqa: E402
from artekit import prancha as pra  # noqa: E402
from artekit.config import ConfigErro, carregar_config, carregar_ficha, carregar_paleta  # noqa: E402
from artekit.grade import compilar_ficha  # noqa: E402
from artekit.png import PngErro, ler_png  # noqa: E402

PADRAO_JAR = "build/moddev/artifacts/*client-extra*.jar"


def _config(args):
    caminho = Path(args.config)
    return carregar_config(caminho) if caminho.exists() else None


def cmd_compilar(args):
    ficha = carregar_ficha(args.ficha)
    cfg = _config(args)
    pasta_paletas = Path(args.paletas) if args.paletas else (cfg.caminho("paletas") if cfg else None)
    if pasta_paletas is None:
        raise ConfigErro(args.config, "(paletas)", "não existe; passe --paletas DIR")
    paleta = carregar_paleta(pasta_paletas / (ficha.familia + ".toml"))
    saidas = compilar_ficha(ficha, paleta)
    if args.rascunho:
        if cfg is None:
            raise ConfigErro(args.config, "(arquivo)", "não existe; --rascunho precisa dele")
        gravados = ent.gravar_rascunho(cfg, saidas)
    else:
        saida = Path(args.saida) if args.saida else (
            (cfg.caminho("saida") if cfg else Path("build/arte")) / "compilado")
        gravados = ent.gravar_saidas(saida, saidas)
    for destino in gravados:
        print(destino)
    return 0


def _projeto(args):
    return ent.Projeto(carregar_config(args.config))


def imprimir_achados(achados):
    """Bloqueantes, depois avisos, no formato ID | local | medido | esperado | correção."""
    grupos = [("BLOQUEIA", [a for a in achados if a.bloqueia]), ("AVISA", [a for a in achados if not a.bloqueia])]
    for titulo, grupo in grupos:
        if grupo:
            print(f"{titulo} ({len(grupo)})")
            for a in grupo:
                print("  " + a.linha())
    if not achados:
        print("arte: nada a corrigir")
    return 1 if grupos[0][1] else 0


def cmd_verificar(args):
    if args.perfil:
        if args.tudo or len(args.alvos) != 1:
            raise ent.EntregaErro("--perfil verifica um PNG solto: passe só o caminho dele")
        cfg = carregar_config(args.config)
        return imprimir_achados(ent.verificar_png(cfg, args.alvos[0], args.perfil, args.familia))
    if args.tudo == bool(args.alvos):
        raise ent.EntregaErro("passe os alvos ou --tudo")
    proj = _projeto(args)
    return imprimir_achados(proj.verificar(None if args.tudo else [proj.resolver(a) for a in args.alvos]))


def _peca(proj, texto):
    alvo = proj.resolver(texto)
    if alvo not in proj.pecas:
        ruins = [a.linha() for a in proj.erros if a.alvo == alvo]
        raise ent.EntregaErro("\n".join(ruins) or f"'{texto}' não é uma ficha")
    return proj.pecas[alvo]


def cmd_prancha(args):
    proj = _projeto(args)
    peca = _peca(proj, args.ficha)
    if args.cega:
        folha, _ = pra.prancha_cega(proj, peca, args.jar)
        print(folha)  # só a folha: quem inspeciona não pode saber a posição
        return 0
    print(pra.prancha(proj, peca, args.jar))
    print("\n".join(pra.LEGENDA))
    return 0


def cmd_aprovar(args):
    for alvo in args.alvos:
        print(ent.aprovar(_projeto(args), alvo))
    return 0


def cmd_promover(args):
    for destino in ent.promover(_projeto(args), args.ficha):
        print(destino)
    return 0


def cmd_decompor(args):
    img = ler_png(Path(args.png).read_bytes())
    ficha, paleta = dec.decompor(img, args.id, args.perfil, args.saida, args.quadros,
                                 args.frametime, args.familia, args.forcar)
    print(ficha)
    print(paleta)
    return 0


def cmd_calibrar(args):
    jar = args.jar
    if not jar:
        achados = sorted(glob.glob(PADRAO_JAR))
        if not achados:
            raise ConfigErro("(jar)", PADRAO_JAR, "nenhum jar de recursos vanilla; passe --jar")
        jar = achados[-1]
    dados = cal.calibrar(jar)
    cal.escrever(dados, args.saida)
    print(cal.tabela(dados))
    print(f"escrito: {args.saida}")
    return 0


def cmd_instalar(args):
    for linha in ins.instalar(args.raiz, args.modid, args.legado, args.jar):
        print(linha)
    return 0


def cmd_hook(args):
    from artekit.hook import principal
    return principal(args.modo)


def montar_parser():
    p = argparse.ArgumentParser(prog="arte.py", description="Kit de direção de arte")
    p.add_argument("--config", default="arte/arte.toml", help="arte.toml (padrão: arte/arte.toml)")
    sub = p.add_subparsers(dest="comando", required=True)

    c = sub.add_parser("compilar", help="ficha -> PNG(s) em build/arte/compilado")
    c.add_argument("ficha")
    c.add_argument("--paletas", help="pasta das paletas (padrão: a do arte.toml)")
    c.add_argument("--saida", help="pasta de saída")
    c.add_argument("--rascunho", action="store_true", help="grava como resource pack, para ver no jogo (F3+T)")
    c.set_defaults(func=cmd_compilar)

    v = sub.add_parser("verificar", help="aplica as regras; sai 1 se alguma bloquear")
    v.add_argument("alvos", nargs="*", help="id ou caminho de ficha, família, PNG publicado, modelo 3D, 'direcao' ou 'config'")
    v.add_argument("--tudo", action="store_true")
    v.add_argument("--perfil", help="trata o alvo como PNG solto deste perfil")
    v.add_argument("--familia", help="com --perfil: confere as cores contra esta paleta")
    v.set_defaults(func=cmd_verificar)

    r = sub.add_parser("prancha", help="folha de contato da peça em build/arte/pranchas")
    r.add_argument("ficha")
    r.add_argument("--cega", action="store_true", help="a peça entre 3 âncoras; gabarito em build/arte/gabaritos")
    r.add_argument("--jar", help="jar de recursos vanilla (padrão: caminhos.jar_vanilla)")
    r.set_defaults(func=cmd_prancha)

    a = sub.add_parser("aprovar", help="registra a aprovação DO USUÁRIO em aprovados.lock")
    a.add_argument("alvos", nargs="+", help="'direcao', 'config', família ou id de ficha")
    a.set_defaults(func=cmd_aprovar)

    o = sub.add_parser("promover", help="publica a ficha em textures/; recusa qualquer bloqueio")
    o.add_argument("ficha")
    o.set_defaults(func=cmd_promover)

    d = sub.add_parser("decompor", help="PNG -> ficha + paleta (para ida e volta ou migração)")
    d.add_argument("png")
    d.add_argument("--id", required=True, help="categoria/nome, ex.: item/exemplo")
    d.add_argument("--perfil", required=True)
    d.add_argument("--saida", required=True, help="grava <saida>/fichas e <saida>/paletas")
    d.add_argument("--quadros", type=int, default=1, help="quadros empilhados na vertical")
    d.add_argument("--frametime", type=int, default=1)
    d.add_argument("--familia")
    d.add_argument("--forcar", action="store_true")
    d.set_defaults(func=cmd_decompor)

    i = sub.add_parser("instalar", help="cria arte/ no mod (arte.toml, DIRECAO.md, vanilla.json); nunca sobrescreve")
    i.add_argument("--modid", required=True)
    i.add_argument("--raiz", default=".", help="raiz do mod (padrão: pasta atual)")
    i.add_argument("--legado", metavar="MOTIVO", help="registra os PNGs que já existem como [[legado]] com este motivo")
    i.add_argument("--jar", help="jar de recursos vanilla para calibrar (padrão: caminhos.jar_vanilla)")
    i.set_defaults(func=cmd_instalar)

    h = sub.add_parser("hook", help="adaptador dos hooks do Claude Code (JSON em stdin; sempre sai 0)")
    h.add_argument("modo", choices=["pre", "pos", "parar"])
    h.set_defaults(func=cmd_hook)

    k = sub.add_parser("calibrar", help="mede o vanilla e escreve vanilla.json")
    k.add_argument("--jar", help=f"jar de recursos (padrão: {PADRAO_JAR})")
    k.add_argument("--saida", default="arte/vanilla.json")
    k.set_defaults(func=cmd_calibrar)
    return p


def main(argv=None):
    args = montar_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ConfigErro, PngErro, dec.DecomporErro, ent.EntregaErro) as e:
        print(f"ERRO | {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
