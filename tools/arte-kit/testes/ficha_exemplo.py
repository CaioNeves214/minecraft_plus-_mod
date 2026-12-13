"""Fichas e paletas sintéticas usadas nos testes (texto TOML)."""

PALETA = '''resumo = "teste"
[rampas]
metal = ["#101010", "#606060", "#a0a0a0", "#e0e0e0"]
ouro = ["#403000", "#a08000", "#ffe040"]
vidro = ["#88aaff", "#cceeff"]
[alfa]
vidro = 128
'''

SIMBOLOS = 'a = "metal.2"\nb = "metal.4"'

# 8x8; a de 0° tem simetria horizontal, as de 22,5° e 45° não
SETA_0 = "...bb...\n..baab..\n.baaaab.\n...aa...\n...aa...\n...aa...\n...aa...\n...bb..."
SETA_22 = "....bb..\n...baab.\n..baaab.\n..baa...\n...aa...\n...aa...\n..aa....\n..bb...."
SETA_45 = ".....bb.\n....baab\n...baaab\n..baaab.\n.baab...\n.baa....\nbaa.....\nbb......"


def ficha(quadros, simbolos=SIMBOLOS, extra="", luz="neutra", fid="item/exemplo"):
    grades = "".join(f'\n[[quadro]]\ngrade = """\n{q}\n"""\n' for q in quadros)
    cab = f'id = "{fid}"\nperfil = "item"\nfamilia = "teste"\nuso = "teste"\nluz = "{luz}"\n'
    # tabelas de topo (extra) vêm antes de [simbolos]; tudo antes dos [[quadro]]
    return f'{cab}\n{extra}\n[simbolos]\n{simbolos}\n{grades}'
