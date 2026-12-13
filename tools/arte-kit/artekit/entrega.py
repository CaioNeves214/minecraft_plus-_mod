"""Ciclo de entrega: carrega o projeto, verifica, aprova e promove.

`promover` é o único caminho até `textures/` e recusa qualquer regra que bloqueia.
"""

import fnmatch
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import medidas, modelo3d
from . import regras2d as r2
from . import regras3d as r3
from .config import ConfigErro, FichaModelo, carregar_ficha, carregar_ficha_modelo, carregar_paleta
from .estado import gravar_atomico, gravar_trava, ler_trava, sha_bytes, sha_saidas, sha_texto
from .grade import compilar_ficha, mcmeta_texto
from .png import PngErro, gravar_png, ler_png
from .regras2d import ERRO, achado


class EntregaErro(ValueError):
    """Pedido que não dá para atender (alvo desconhecido, recusa)."""


@dataclass
class Peca:
    ficha: object
    caminho: Path
    local: str       # caminho da ficha relativo à raiz
    paleta: object = None
    saidas: list = field(default_factory=list)

    @property
    def id(self):
        return self.ficha.id

    @property
    def categoria(self):
        return self.ficha.id.rsplit("/", 1)[0]

    @property
    def imagem(self):
        """Primeiro quadro da peça base: a que representa a ficha nas comparações."""
        return self.quadros(self.saidas[0])[0]

    def quadros(self, saida):
        return medidas.fatiar(saida.imagem, self.ficha.altura)


class Projeto:
    """Tudo que o arte.toml aponta, carregado uma vez. Problemas de leitura viram `erros`."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.erros, self.paletas, self.pecas, self.quebradas = [], {}, {}, set()
        self.trava = ler_trava(cfg.caminho("lock"))
        van = cfg.caminho("vanilla")
        try:
            self.vanilla = json.loads(van.read_text(encoding="utf-8")) if van.exists() else None
        except ValueError as e:
            raise ConfigErro(van.name, "(JSON)", f"{e}; rode `arte.py calibrar`") from e
        r2.conferir_severidades(cfg, self.vanilla)
        r3.conferir_severidades(cfg, self.vanilla)
        self._limites, self._limites3d = {}, None
        self._ler_paletas()
        self._ler_fichas()
        self._ler_texturas()
        self.modelos = self._listar_modelos()

    def rel(self, caminho):
        caminho = Path(caminho)
        try:
            return caminho.relative_to(self.cfg.raiz).as_posix()
        except ValueError:
            return caminho.as_posix()

    def limites(self, perfil):
        if self.vanilla is None:
            raise ConfigErro(self.rel(self.cfg.caminho("vanilla")), "(arquivo)", "não existe; rode `arte.py calibrar`")
        if perfil.nome not in self._limites:
            self._limites[perfil.nome] = r2.Limites(perfil, self.vanilla)
        return self._limites[perfil.nome]

    def _erro(self, alvo, local, e, regra=ERRO):
        self.erros.append(achado(regra, alvo, f"{local} {e.campo}", e.motivo, "campo válido", "corrija o arquivo"))

    def _ler_paletas(self):
        for arq in sorted(self.cfg.caminho("paletas").rglob("*.toml")):
            try:
                self.paletas[arq.stem] = carregar_paleta(arq)
            except ConfigErro as e:
                self._erro(f"paleta:{arq.stem}", self.rel(arq), e)

    def _ler_fichas(self):
        pasta, donos = self.cfg.caminho("fichas"), {}
        for arq in sorted(pasta.rglob("*.toml")):
            fid, local = arq.relative_to(pasta).with_suffix("").as_posix(), self.rel(arq)
            antes = len(self.erros)
            try:
                ficha = carregar_ficha(arq)
            except ConfigErro as e:
                self._erro(fid, local, e, "P01" if e.campo == "id" else ERRO)
                self.quebradas.add(fid)
                continue
            if ficha.id != fid:
                self._erro(fid, local, ConfigErro(arq.name, "id", f"'{ficha.id}', mas o arquivo está em '{fid}'"))
            if ficha.perfil not in self.cfg.perfis:
                self._erro(fid, local, ConfigErro(arq.name, "perfil", f"'{ficha.perfil}' não está em {self.cfg.arquivo}"))
            peca = Peca(ficha, arq, local, self.paletas.get(ficha.familia))
            if peca.paleta is None:
                self._erro(fid, local, ConfigErro(arq.name, "familia", f"paleta '{ficha.familia}' não existe ou é inválida"))
            elif len(self.erros) == antes:
                try:
                    peca.saidas = compilar_ficha(ficha, peca.paleta)
                except ConfigErro as e:
                    self._erro(fid, local, e, "P02" if e.campo.startswith("símbolo") else ERRO)
            for s in peca.saidas:
                if donos.setdefault(s.nome, fid) != fid:
                    self._erro(fid, local, ConfigErro(arq.name, "(saída)", f"'{s.nome}' também sai de '{donos[s.nome]}'"))
            if len(self.erros) > antes:
                self.quebradas.add(fid)
            else:
                self.pecas[fid] = peca
        self.saidas = {s.nome + ".png": (p, s) for p in self.pecas.values() for s in p.saidas}

    def _ler_texturas(self):
        pasta = self.cfg.caminho("texturas")
        self.texturas, self.imagens = {}, {}
        for arq in sorted(p for p in pasta.rglob("*") if p.suffix.lower() == ".png"):
            nome = arq.relative_to(pasta).as_posix()
            self.texturas[nome] = arq
            try:
                self.imagens[nome] = ler_png(arq.read_bytes())
            except PngErro as e:
                self._erro(f"textura:{nome}", self.rel(arq), ConfigErro(nome, "(PNG)", str(e)))

    # ------------------------------------------------------------ modelos 3D

    def _listar_modelos(self):
        """'modelo:<caminho relativo>' -> arquivo, sem os ignorados."""
        achados = {}
        for chave, sufixo in (("modelos", ".bbmodel"), ("modelos_json", ".json")):
            for arq in sorted(p for p in self.cfg.caminho(chave).rglob("*") if p.suffix.lower() == sufixo):
                rel = self.rel(arq)
                if not any(fnmatch.fnmatchcase(rel, i) for i in self.cfg.modelos_ignorados):
                    achados[f"modelo:{rel}"] = arq
        return achados

    def _ficha_do_modelo(self, arq):
        """Caminho da ficha: `arte/modelos/<mesmo caminho>.toml`, seja o modelo .bbmodel ou JSON do jogo."""
        pasta = self.cfg.caminho("modelos_json" if arq.suffix.lower() == ".json" else "modelos")
        return self.cfg.caminho("modelos") / arq.relative_to(pasta).with_suffix(".toml")

    def _modelo_pai(self, mid):
        """JSON de um modelo deste mod, para resolver `parent`; de fora do mod, None."""
        ns, _, nome = mid.partition(":")
        arq = self.cfg.caminho("modelos_json") / f"{nome}.json"
        return modelo3d.ler_json(arq.read_text(encoding="utf-8")) if ns == self.cfg.modid and arq.is_file() else None

    def _tamanho_textura(self, tid):
        """(w, h) de um quadro: do PNG publicado ou, sem ele, do que a ficha compila."""
        ns, _, nome = tid.partition(":")
        if ns != self.cfg.modid:
            return None
        nome += ".png"
        img = self.imagens.get(nome) or (self.saidas[nome][1].imagem if nome in self.saidas else None)
        if img is None:
            return None
        quadro = medidas.quadros_quadrados(img)[0]
        return (quadro.largura, quadro.altura)

    def verificar_modelo(self, alvo):
        arq = self.modelos[alvo]
        local, caminho_ficha = self.rel(arq), self._ficha_do_modelo(arq)
        ficha, out = FichaModelo(alvo), []
        if caminho_ficha.is_file():
            try:
                ficha = carregar_ficha_modelo(caminho_ficha, alvo)
            except ConfigErro as e:
                out.append(achado(ERRO, alvo, f"{self.rel(caminho_ficha)} {e.campo}", e.motivo, "campo válido", "corrija o arquivo"))
        try:
            bruto = modelo3d.ler_json(arq.read_text(encoding="utf-8"))
            modelo = (modelo3d.de_bbmodel(bruto) if arq.suffix.lower() == ".bbmodel"
                      else modelo3d.de_json(bruto, self._modelo_pai, self._tamanho_textura))
        except (modelo3d.ModeloErro, UnicodeDecodeError) as e:
            return out + [r3.ilegivel(alvo, local, e)]
        if self._limites3d is None:
            self._limites3d = r3.Limites3D(self.vanilla)
        achados = r3.regras_de_modelo(alvo, local, modelo, ficha, self.cfg.ossos, self._limites3d)
        return out + r2.excecoes(ficha, self.rel(caminho_ficha), r2.aplicar_severidade(achados, self.cfg), self.cfg)

    def publicada(self, peca):
        return any(s.nome + ".png" in self.texturas and s.nome + ".png" not in self.cfg.legado for s in peca.saidas)

    # ------------------------------------------------------------ alvos

    def resolver(self, texto):
        """Caminho, id, família, 'direcao' ou 'config' -> nome do alvo."""
        fixos = {"direcao": "projeto:direcao", "config": "projeto:config"}
        if texto in fixos:
            return fixos[texto]
        caminho = Path(texto).resolve()
        for chave, alvo in (("direcao", "projeto:direcao"), (None, "projeto:config")):
            if caminho == (self.cfg.caminho(chave) if chave else self.cfg.origem):
                return alvo
        for chave, forma, tirar in (("fichas", "{}", True), ("paletas", "paleta:{}", True), ("texturas", "textura:{}", False)):
            base = self.cfg.caminho(chave)
            if caminho.is_relative_to(base) and caminho != base:
                rel = caminho.relative_to(base)
                return forma.format((rel.with_suffix("") if tirar else rel).as_posix())
        alvo = self._resolver_modelo(caminho)
        if alvo:
            return alvo
        if texto in self.pecas or texto in self.quebradas or texto in self.modelos:
            return texto
        nome = texto.removeprefix("paleta:")
        if nome in self.paletas:
            return f"paleta:{nome}"
        raise EntregaErro(f"alvo desconhecido: '{texto}' (use o id ou o caminho da ficha, a família, "
                          "o caminho do modelo 3D, 'direcao' ou 'config')")

    def _resolver_modelo(self, caminho):
        """Alvo do modelo em `caminho` (que pode já ter sido apagado) ou dono da ficha de modelo; senão None."""
        pasta, publicados = self.cfg.caminho("modelos"), self.cfg.caminho("modelos_json")
        sufixo = caminho.suffix.lower()
        if any(fnmatch.fnmatchcase(self.rel(caminho), i) for i in self.cfg.modelos_ignorados):
            raise EntregaErro(f"'{self.rel(caminho)}' está em [modelos] ignorar do {self.cfg.arquivo}")
        if caminho.is_relative_to(pasta) and sufixo == ".bbmodel" or caminho.is_relative_to(publicados) and sufixo == ".json":
            return f"modelo:{self.rel(caminho)}"
        if caminho.is_relative_to(pasta) and sufixo == ".toml":
            donos = [a for a, arq in self.modelos.items() if self._ficha_do_modelo(arq) == caminho]
            return donos[0] if donos else None
        return None

    # ------------------------------------------------------------ verificação

    def verificar_peca(self, peca):
        """Regras P de uma ficha (publicada ou rascunho)."""
        f, cfg = peca.ficha, self.cfg
        perfil = cfg.perfis[f.perfil]
        lim = self.limites(perfil)
        out = r2.p01_tamanho(f.id, peca.local, f.largura, f.altura, perfil)
        out += r2.p04_p05_desenho(f, peca.local, cfg.caminho("java"))
        soltas = []
        for i, s in enumerate(peca.saidas):
            local = peca.local if len(peca.saidas) == 1 else f"{peca.local} [{s.nome.rsplit('/', 1)[1]}]"
            soltas += r2.p03_alfa(f.id, local, s.imagem, perfil)
            # nas direções, a luz se mede só no desenho de 0 grau: girado, ela muda de lado
            luz = f.luz if f.direcoes is None or s.nome.endswith("_dir00") else None
            soltas += r2.regras_estatisticas(f.id, local, s.imagem, perfil, lim, luz, peca.quadros(s))
        out += r2.juntar(soltas)
        outras = [p for p in self.pecas.values() if p.id != f.id]
        proprias = {s.nome + ".png" for s in peca.saidas}
        vizinhas = [(p.id, p.imagem) for p in outras if p.categoria == peca.categoria]
        vizinhas += [(n, self.imagens[n]) for n in cfg.legado
                     if n in self.imagens and n not in proprias and n.rpartition("/")[0] == peca.categoria]
        out += r2.p12_silhueta(f.id, peca.local, peca.imagem, vizinhas)
        out += r2.p13_familia(f.id, peca.local, peca.imagem,
                              [p.imagem for p in outras if p.ficha.familia == f.familia])
        return r2.excecoes(f, peca.local, r2.aplicar_severidade(out, cfg), cfg)

    def c03_trava(self):
        out, usadas = [], {p.ficha.familia for p in self.pecas.values() if self.publicada(p)}
        fixos = [("projeto:direcao", self.cfg.caminho("direcao")), ("projeto:config", self.cfg.origem)]
        for alvo, arq in fixos:
            rel = self.rel(arq)
            if not arq.exists():
                out.append(achado("C03", alvo, rel, "não existe", "arquivo aprovado", "crie o arquivo e peça a aprovação do usuário"))
            else:
                out += self._c03(alvo, arq, rel, True)
        pasta = self.cfg.caminho("paletas")
        arquivos = {self.rel(a): a for a in sorted(pasta.rglob("*.toml"))}
        for rel, arq in arquivos.items():
            out += self._c03(f"paleta:{arq.stem}", arq, rel, arq.stem in usadas)
        prefixo = self.rel(pasta) + "/"
        for rel in self.trava.arquivos:
            if rel.startswith(prefixo) and rel not in arquivos:
                out.append(achado("C03", f"paleta:{Path(rel).stem}", rel, "aprovada, mas apagada", "arquivo aprovado",
                                  "restaure pelo git, ou peça ao usuário `arte.py aprovar` deste caminho para esquecê-la"))
        return out

    def _c03(self, alvo, arq, rel, em_uso):
        aprovado = self.trava.arquivos.get(rel)
        if aprovado == sha_texto(arq):
            return []
        medido = "mudou depois da aprovação" if aprovado else "nunca aprovado"
        return [achado("C03", alvo, rel, medido, "versão aprovada pelo usuário",
                       "desfaça a mudança ou peça ao usuário `arte.py aprovar`", "B" if aprovado or em_uso else "A")]

    def c05_familia(self, familia, alvo, local):
        ref = self.trava.familias.get(familia)
        if ref is None:
            medido = f"família '{familia}' sem peça aprovada"
        elif ref["peca"] not in self.pecas:
            medido = f"a peça aprovada '{ref['peca']}' não existe mais ou está quebrada"
        elif sha_saidas(self.pecas[ref["peca"]].saidas) != ref["pixels"]:
            medido = f"a peça aprovada '{ref['peca']}' mudou depois da aprovação"
        else:
            return []
        return [achado("C05", alvo, local, medido, "primeira peça aprovada pelo usuário",
                       "gere a prancha e peça ao usuário `arte.py aprovar <id>`")]

    def _quebrada_dona(self, nome):
        base = nome.removesuffix(".png")
        return any(base == q or base.startswith(q + "_") for q in self.quebradas)

    def verificar_texturas(self):
        """C01, C02, P01 (nome), e P02/P03 no PNG publicado."""
        out, cfg = [], self.cfg
        for nome, arq in self.texturas.items():
            alvo, rel = f"textura:{nome}", self.rel(arq)
            out += r2.p01_nome(alvo, nome)
            if nome in cfg.legado:
                if sha_bytes(arq.read_bytes()) != cfg.legado[nome]:
                    out.append(achado("C01", alvo, rel, "PNG legado mudou", "SHA-256 da entrada [[legado]]",
                                      "restaure pelo git; para trocar a arte, faça uma ficha"))
                continue
            if nome not in self.saidas:
                if not self._quebrada_dona(nome):
                    out.append(achado("C01", alvo, rel, "PNG sem ficha", "ficha ou entrada [[legado]]",
                                      "apague o PNG e entregue pela ficha (`arte.py promover`)"))
                continue
            if nome in self.imagens:
                peca, saida = self.saidas[nome]
                out += r2.c02_publicado(alvo, rel, arq, saida, self.imagens[nome])
                out += r2.p02_cores(alvo, rel, self.imagens[nome], peca.paleta)
                if any(a.regra == "C02" and a.alvo == alvo for a in out):
                    out += r2.p03_alfa(alvo, rel, self.imagens[nome], cfg.perfis[peca.ficha.perfil])
        for nome in cfg.legado.keys() - self.texturas.keys():
            out.append(achado("C01", f"textura:{nome}", cfg.arquivo, f"[[legado]] cita {nome}, que não existe",
                              "PNG presente", "apague a entrada e peça nova aprovação do arquivo"))
        for p in self.pecas.values():
            if self.publicada(p):
                for s in p.saidas:
                    if s.nome + ".png" not in self.texturas:
                        out.append(achado("C02", p.id, p.local, f"{s.nome}.png não foi publicado", "todas as saídas da ficha",
                                          "rode `arte.py promover`"))
        return out

    def c04(self):
        inv = self.cfg.caminho("inventario")
        publicados = {n: (i.largura, i.altura) for n, i in self.imagens.items()}
        return r2.c04_inventario(self.rel(inv), inv.read_text(encoding="utf-8") if inv.exists() else "", publicados)

    def verificar(self, alvos=None):
        """Todos os achados (bloqueantes primeiro), ou só os dos `alvos` e do que depende deles."""
        if alvos is not None:
            alvos = set(alvos)
            familias = {a.removeprefix("paleta:") for a in alvos if a.startswith("paleta:")}
            for p in self.pecas.values():
                if p.ficha.familia in familias:
                    alvos.add(p.id)
            for a in list(alvos):
                if a in self.pecas:
                    alvos.add(f"paleta:{self.pecas[a].ficha.familia}")
                    alvos |= {f"textura:{s.nome}.png" for s in self.pecas[a].saidas}
            for a in list(alvos):  # a ficha de modelo vale para o .bbmodel e para o JSON exportado dele
                if a in self.modelos:
                    dono = self._ficha_do_modelo(self.modelos[a])
                    alvos |= {o for o, arq in self.modelos.items() if self._ficha_do_modelo(arq) == dono}
        out = list(self.erros)
        soltos = []
        for nome, pal in self.paletas.items():
            soltos += r2.r01_r02_rampas(pal, self._local_paleta(pal))
        soltos += r2.r03_parecidas(list(self.paletas.values()), self._local_paleta)
        soltos += self.verificar_texturas() + self.c04() + self.c03_trava()
        out += r2.aplicar_severidade([a for a in soltos if not a.regra.startswith("C")], self.cfg)
        out += [a for a in soltos if a.regra.startswith("C")]
        for p in self.pecas.values():
            if alvos is None or p.id in alvos:
                out += self.verificar_peca(p)
                if self.publicada(p):
                    out += self.c05_familia(p.ficha.familia, p.id, p.local)
        for alvo in self.modelos:
            if alvos is None or alvo in alvos:
                out += self.verificar_modelo(alvo)
        if alvos is not None:
            out = [a for a in out if a.alvo in alvos]
        return sorted(out, key=lambda a: (not a.bloqueia, a.alvo, a.regra, a.local))

    def _local_paleta(self, pal):
        return self.rel(self.cfg.caminho("paletas") / pal.arquivo)


def verificar_png(cfg, caminho, perfil, familia=None):
    """Regras de pixel sobre um PNG solto, sem ficha (ex.: rascunho feito fora do kit)."""
    proj = Projeto(cfg)
    if perfil not in cfg.perfis:
        raise EntregaErro(f"perfil '{perfil}' não está em {cfg.arquivo}")
    if familia is not None and familia not in proj.paletas:
        raise EntregaErro(f"paleta '{familia}' não existe ou é inválida")
    img, p, alvo = ler_png(Path(caminho).read_bytes()), cfg.perfis[perfil], str(caminho)
    quadros = medidas.quadros_quadrados(img)
    out = r2.p01_nome(alvo, Path(caminho).name)
    out += r2.p01_tamanho(alvo, caminho, quadros[0].largura, quadros[0].altura, p)
    if familia:
        out += r2.p02_cores(alvo, caminho, img, proj.paletas[familia])
    out += r2.p03_alfa(alvo, caminho, img, p)
    out += r2.regras_estatisticas(alvo, caminho, img, p, proj.limites(p), quadros=quadros)
    return sorted(r2.aplicar_severidade(out, cfg), key=lambda a: not a.bloqueia)


# ---------------------------------------------------------------- aprovar

def _recusar(acao, achados):
    raise EntregaErro(f"{acao} recusado:\n" + "\n".join(a.linha() for a in achados))


def aprovar(proj, texto):
    """Registra na trava que o usuário aprovou o alvo. Devolve a frase do que foi gravado."""
    cfg, trava = proj.cfg, proj.trava
    alvo = proj.resolver(texto)
    fixos = {"projeto:direcao": cfg.caminho("direcao"), "projeto:config": cfg.origem}
    if alvo in fixos or alvo.startswith("paleta:"):
        nome = alvo.removeprefix("paleta:")
        arq = fixos.get(alvo) or cfg.caminho("paletas") / f"{nome}.toml"
        rel = proj.rel(arq)
        if not arq.exists():
            if trava.arquivos.pop(rel, None) is None:
                raise EntregaErro(f"{rel} não existe")
            trava.familias.pop(nome, None)
            gravar_trava(cfg.caminho("lock"), trava)
            return f"esquecido: {rel}"
        ruins = [a for a in proj.verificar([alvo]) if a.alvo == alvo and a.bloqueia and a.regra != "C03"]
        if ruins:
            _recusar("aprovar", ruins)
        trava.arquivos[rel] = sha_texto(arq)
        gravar_trava(cfg.caminho("lock"), trava)
        return f"aprovado: {rel}"
    if alvo.startswith("textura:"):
        raise EntregaErro("PNG não se aprova; aprove a ficha que o gera")
    if alvo.startswith("modelo:"):
        raise EntregaErro("modelo 3D não entra na trava; use `arte.py verificar`")
    ruins = [a for a in proj.verificar([alvo]) if a.bloqueia and a.alvo == alvo and a.regra not in ("C02", "C05")]
    if ruins:
        _recusar("aprovar", ruins)
    peca = proj.pecas[alvo]
    fam = peca.ficha.familia
    ruins = _paleta_aprovada(proj, fam)
    if ruins:
        _recusar("aprovar", ruins)
    trava.familias[fam] = {"peca": alvo, "pixels": sha_saidas(peca.saidas)}
    gravar_trava(cfg.caminho("lock"), trava)
    return f"aprovado: {alvo} como peça de referência da família '{fam}'"


def _paleta_aprovada(proj, familia):
    arq = proj.cfg.caminho("paletas") / f"{familia}.toml"
    return proj._c03(f"paleta:{familia}", arq, proj.rel(arq), True)


# ---------------------------------------------------------------- promover

def _linhas_inventario(peca):
    uso = " ".join(peca.ficha.uso.split()).replace("|", "/")
    ficha = f"ficha `{peca.local}`"
    grupos, vistos = [], set()
    for s in peca.saidas:
        nome = s.nome + ".png"
        if peca.ficha.direcoes is not None:
            nome = s.nome[:-2] + "00..15.png"
        if nome not in vistos:
            vistos.add(nome)
            grupos.append((nome, f"| `{nome}` | {s.imagem.largura}×{s.imagem.altura} | {uso} | {ficha} |"))
    return grupos


def atualizar_inventario(texto, peca):
    """Troca as linhas da peça no lugar e acrescenta as novas no fim da tabela."""
    linhas = texto.splitlines()
    existentes = {escrito: n - 1 for n, escrito, _, _ in r2.ler_inventario(texto)}
    fim = max(existentes.values(), default=None)
    if fim is None:  # tabela ainda vazia: depois do separador da tabela cujo cabeçalho fala de arquivo
        fim = next((i + 1 for i, l in enumerate(linhas[:-1]) if l.lower().startswith("| arquivo")
                    and set(linhas[i + 1]) <= set("|:- ")), None)
    if fim is None:
        return None
    novas = []
    for nome, linha in _linhas_inventario(peca):
        if nome in existentes:
            linhas[existentes[nome]] = linha
        else:
            novas.append(linha)
    linhas[fim + 1:fim + 1] = novas
    return "\n".join(linhas) + "\n"


def promover(proj, texto):
    """Publica as saídas da ficha em `textures/` e atualiza o inventário. Devolve os arquivos gravados."""
    cfg, alvo = proj.cfg, proj.resolver(texto)
    if alvo not in proj.pecas and alvo not in proj.quebradas:
        raise EntregaErro(f"só se promove ficha; '{texto}' não é uma")
    # C01, C02 e C04 das próprias texturas são justamente o que esta publicação resolve
    achados = [a for a in proj.verificar([alvo]) if not a.alvo.startswith("textura:") and a.regra not in ("C02", "C03", "C05")]
    if alvo in proj.pecas:
        peca = proj.pecas[alvo]
        achados += [a for a in proj.c03_trava() if a.alvo in ("projeto:direcao", "projeto:config")]
        achados += _paleta_aprovada(proj, peca.ficha.familia)
        achados += proj.c05_familia(peca.ficha.familia, alvo, peca.local)
        for s in peca.saidas:
            if s.nome + ".png" in cfg.legado:
                achados.append(achado("C01", alvo, proj.rel(cfg.origem), f"{s.nome}.png ainda está em [[legado]]",
                                      "entrada retirada", "apague a entrada [[legado]] e peça ao usuário para aprovar o arte.toml"))
    ruins = [a for a in achados if a.bloqueia]
    if ruins:
        _recusar("promover", ruins)
    inv = cfg.caminho("inventario")
    novo = atualizar_inventario(inv.read_text(encoding="utf-8"), peca) if inv.exists() else None
    if novo is None:
        raise EntregaErro(f"promover recusado:\nC04 | {proj.rel(inv)} | sem tabela de inventário | "
                          "tabela que começa com '| Arquivo' | crie a tabela")
    gravados = gravar_saidas(cfg.caminho("texturas"), peca.saidas)
    gravar_atomico(inv, novo)
    return gravados + [inv]


# ---------------------------------------------------------------- rascunho no jogo

PACK_FORMAT = 34  # 1.21.1


def gravar_rascunho(cfg, saidas):
    """Grava as saídas como resource pack, para ver no jogo (F3+T) sem promover."""
    pack = cfg.caminho("rascunho")
    gravar_atomico(pack / "pack.mcmeta", json.dumps(
        {"pack": {"pack_format": PACK_FORMAT, "description": f"Rascunhos de arte: {cfg.modid}"}}, indent=2) + "\n")
    return gravar_saidas(pack / "assets" / cfg.modid / "textures", saidas)


def gravar_saidas(pasta, saidas):
    gravados = []
    for s in saidas:
        destino = Path(pasta) / (s.nome + ".png")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(gravar_png(s.imagem))
        meta = destino.with_name(destino.name + ".mcmeta")
        if s.mcmeta:
            gravar_atomico(meta, mcmeta_texto(s.mcmeta))
        elif meta.exists():
            meta.unlink()
        gravados.append(destino)
    return gravados
