#!/usr/bin/env python3
"""Atalho para a regra C04 do kit de arte: o inventário de docs/texturas/README.md bate com os PNGs de textures/.

    python3 docs/texturas/verificar.py

Roda `tools/arte-kit/arte.py verificar --tudo` e mostra só as linhas C04. Sai 1 se houver alguma.
Para todas as regras, rode o comando do kit direto.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTE = ROOT / "tools/arte-kit/arte.py"


def main():
    r = subprocess.run([sys.executable, "-B", str(ARTE), "verificar", "--tudo"], cwd=ROOT,
                       capture_output=True, text=True)
    c04 = [l.strip() for l in (r.stdout + r.stderr).splitlines() if l.strip().startswith(("C04", "AVISA C04"))]
    for l in c04:
        print(l, file=sys.stderr)
    if r.returncode not in (0, 1):
        print(f"o kit falhou (saída {r.returncode}):\n{r.stderr[-500:]}", file=sys.stderr)
        return 2
    print(f"C04: {len(c04)} problema(s)")
    return 1 if c04 else 0


if __name__ == "__main__":
    sys.exit(main())
