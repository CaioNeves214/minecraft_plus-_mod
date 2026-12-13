#!/usr/bin/env python3
"""Mede as poses dos `cover_*.json` e reprova as que soltam, flutuam, atravessam a parede ou patinam.

Monta a caixa de cada parte do corpo em cada keyframe e no meio do caminho entre eles (de meio em meio tick) e
confere. Não vê o item na mão nem armadura: isso só no jogo.

Uso: python3 docs/animacoes/verificar_poses.py [--olhar GRAUS] [--detalhe] [nome ...]
  nome       animação sem `.json` (padrão: as geradas: `cover_wall_*`, `cover_low_*`, `cover_corner_*`, `cover_trans_*`, `cover_enter_wall_*`)
  --olhar    nas quinas, quanto o jogador olha para fora (+) ou para dentro (-) da reta que passa pela parede
  --detalhe  mostra o instante e a parte do pior caso de cada medida

Sai com código 1 se alguma pose for reprovada.
"""
import json
import math
import pathlib
import sys

import rig

DIR = pathlib.Path(__file__).resolve().parents[2] / "src/main/resources/assets/stealthcover/player_animations"
TICK = 0.05

# Geometria da cobertura, em px do modelo (CoverScanner, CoverTrack.LEAN).
TO_WALL = 0.31 * rig.PX_PER_BLOCK          # do centro do jogador à face da parede
PAST_CORNER = 0.15 * rig.PX_PER_BLOCK      # do centro à quina, com o passo completo para fora
WALL_THICKNESS = rig.PX_PER_BLOCK
WALK_SPEED = 0.09 * rig.PX_PER_BLOCK       # px por tick (CoverMovementHandler.STRAFE_SPEED)
AIM_SPEED_SCALE = 0.5                      # CoverMovementHandler.AIM_SPEED_SCALE
# Ângulos da trava (CoverBodyLock): do corpo e da cabeça, a partir de "costas para a parede".
BODY_ANGLE = 75
HEAD_ANGLE = 90

# Limites.
MAX_IN_WALL = 0.5
MAX_IN_CORNER = 1.0
MAX_SHOULDER = 0.75
MAX_GAP = 1.0
MAX_AIM_GAP = 1.1                          # a mira aprovada (`cover_aim_idle`) já tem 1,02 no quadril
MAX_FLOOR = 0.5
MAX_HAND_IN = 1.5                          # px da mão dentro da cabeça ou do tronco (raspa na quina do peito ao passar)
MAX_KNEE = rig.MAX_KNEE + 0.5              # graus que um joelho dobra
MAX_ELBOW_IN = 0.6                         # px que ele pode apontar para o meio do peito ou para cima
MAX_ELBOW = 115                            # graus que um cotovelo dobra
MAX_SLIP = 0.10
MAX_LEG_OFFSET = 3.0                       # px do topo da perna ao centro da base do tronco (no plano do chão)
MAX_STANCE = 6.0                           # px entre os pés numa pose parada
MAX_FOOT_SPEED = 3.0                       # px por tick que o pé de apoio pode andar numa transição
MAX_LAND_FOOT_SPEED = 4.5                  # o mesmo, nas chegadas
# A pose aprovada de deslize já afunda a sola no chão; a transição que parte dela herda isso.
SOURCE_SINKS = ("cover_trans_land_low_slide",)
MAX_IDLE_SLIP = 0.5                        # px que um pé plantado pode andar numa pose parada

PARTS = tuple(rig.PIVOT)
LEGS = ("right_leg", "left_leg")


def grid(low, high, step=1.0):
    count = max(1, round((high - low) / step))
    return [low + (high - low) * i / count for i in range(count + 1)]


POINTS = {part: [(x, y, z) for x in grid(lo[0], hi[0]) for y in grid(lo[1], hi[1]) for z in grid(lo[2], hi[2])]
          for part, (lo, hi) in rig.BOX.items()}
SOLE = [(x, -rig.LEG, z) for x in (-2, 2) for z in (-2, 2)]


class Pose:
    """As partes em um instante: matriz e pivô de cada uma, nos eixos do JSON."""

    def __init__(self, bones, time):
        self.time = time
        self.parts = {}
        self.bend = {}
        self.rotation = {}
        for part in PARTS:
            channels = bones.get(part, {})
            rotation = sample(channels.get("rotation"), time)
            position = sample(channels.get("position"), time)
            self.parts[part] = (rig.matrix(rotation), rig.add(rig.PIVOT[part], position))
            self.rotation[part] = rotation
            self.bend[part] = sample(channels.get("bend"), time)[0]

    def point(self, part, local):
        m, pivot = self.parts[part]
        return rig.add(pivot, rig.apply(m, self.jointed(part, local)))

    def jointed(self, part, local):
        """O ponto com o cotovelo ou o joelho dobrado (da junta para cima nada muda)."""
        return rig.limb(part, self.rotation[part], self.bend[part], local)

    def distance(self, point, part):
        """Distância de um ponto à caixa de uma parte (0 se estiver dentro)."""
        m, pivot = self.parts[part]
        d = rig.subtract(point, pivot)
        local = [sum(m[i][j] * d[i] for i in range(3)) for j in range(3)]  # a inversa de uma rotação é a transposta
        lo, hi = rig.BOX[part]
        return math.sqrt(sum(max(lo[k] - local[k], 0, local[k] - hi[k]) ** 2 for k in range(3)))

    def depth(self, point, part):
        """Quanto um ponto está dentro da caixa de uma parte (px; negativo ou 0 = fora)."""
        m, pivot = self.parts[part]
        d = rig.subtract(point, pivot)
        local = [sum(m[i][j] * d[i] for i in range(3)) for j in range(3)]
        lo, hi = rig.BOX[part]
        return min(min(local[k] - lo[k], hi[k] - local[k]) for k in range(3))

    def knee_backward(self, leg):
        """Quanto o joelho sai para trás da reta quadril-tornozelo (px): o de uma pessoa só vai para a frente."""
        hip, knee, ankle = (self.point(leg, (0, y, 0)) for y in (0, -rig.KNEE, -rig.ANKLE))
        line = rig.unit(rig.subtract(ankle, hip))
        off = rig.subtract(knee, hip)
        off = rig.subtract(off, rig.scale(line, rig.dot(off, line)))
        m, _ = self.parts["torso"]
        ahead = (-m[0][2], 0, -m[2][2])
        return -rig.dot(off, ahead)

    def elbow_inward(self, arm):
        """Quanto o cotovelo dobrado aponta para o meio do peito ou para cima, no espaço do tronco (px fora da reta
        ombro-mão): um braço humano dobra para fora, para trás ou para baixo."""
        centre = rig.arm_centre(arm)
        points = [self.point(arm, (centre, y, 0)) for y in (0, -rig.ELBOW, -rig.HAND)]
        m, _ = self.parts["torso"]
        root, elbow, hand = ([sum(m[i][j] * p[i] for i in range(3)) for j in range(3)] for p in points)
        line = rig.unit(rig.subtract(hand, root))
        off = rig.subtract(elbow, root)
        off = rig.subtract(off, rig.scale(line, rig.dot(off, line)))
        return max(-off[0] * centre, off[1])


def vector(value):
    return value["vector"] if isinstance(value, dict) else value


def sample(keys, time):
    if not keys:
        return (0, 0, 0)
    ordered = sorted((float(t), vector(v)) for t, v in keys.items())
    if time <= ordered[0][0]:
        return ordered[0][1]
    for (t0, a), (t1, b) in zip(ordered, ordered[1:]):
        if time <= t1:
            f = (time - t0) / (t1 - t0)
            return [p + (q - p) * f for p, q in zip(a, b)]
    return ordered[-1][1]


def placement(name):
    """(tipo, lado): como a pose é posta no mundo. Lado +1 = direita de quem está de costas para a parede."""
    side = -1 if name.endswith("_left") else 1
    if name.startswith(("cover_wall_idle_", "cover_wall_walk_", "cover_low_", "cover_draw_", "cover_trans_draw_", "cover_trans_undraw_")):
        return "perfil", side
    if name.startswith("cover_corner_"):
        return "quina", 1 if "_outleft" in name else -1  # de frente para a parede os lados trocam
    return None, 0


def to_wall_frame(v, angle):
    """(para longe da parede, ao longo dela para a direita de quem está de costas) com o corpo virado `angle` graus."""
    a = math.radians(angle)
    x, z = v[0], v[2]
    return x * math.sin(a) - z * math.cos(a), -x * math.cos(a) - z * math.sin(a)


def wall_depth(pose, kind, side, look):
    """(px dentro da parede, parte) do ponto mais fundo; negativo = folga."""
    worst = (-math.inf, "")
    for part in PARTS:
        if kind == "perfil":
            angle = side * BODY_ANGLE
        else:
            angle = 180 - side * look  # de frente para a parede; `look` positivo vira para o lado da saída
        # A cabeça não tem rotação na animação: gira sozinha para onde a trava (ou o olhar) manda.
        own = side * HEAD_ANGLE if part == "head" and kind == "perfil" else angle
        m, pivot = pose.parts[part]
        base = to_wall_frame(pivot, angle)
        for local in POINTS[part]:
            away, along = to_wall_frame(rig.apply(m, pose.jointed(part, local)), own)
            away, along = away + base[0], (along + base[1]) * side
            depth = -TO_WALL - away
            if kind == "quina":
                # Fora da quina não há parede: conta o menor caminho para sair dela.
                depth = min(depth, -PAST_CORNER - along, away + TO_WALL + WALL_THICKNESS)
            if depth > worst[0]:
                worst = (depth, part)
    return worst


def walk_velocity(name):
    """Deslocamento do jogador por tick, nos eixos do corpo (esquerda, trás), ou None se não se aplica."""
    if name.startswith(("cover_wall_walk_", "cover_low_walk_", "cover_draw_walk_")):
        side = -1 if name.endswith("_left") else 1
        off = math.radians((90 - BODY_ANGLE) * side)  # anda ao longo da parede, o corpo fica um pouco aberto
        return -WALK_SPEED * math.sin(off), -WALK_SPEED * math.cos(off)
    if name.startswith(("cover_dash", "cover_enter_slide", "cover_wall_strafe", "cover_trans_", "cover_enter_wall_")):
        return None
    speed = WALK_SPEED * (AIM_SPEED_SCALE if name.startswith("cover_aim_") else 1)
    base = name.removesuffix("_lh")
    if base.endswith("_walk"):
        return 0, -speed
    if base.endswith("_walk_back"):
        return 0, speed
    if "_strafe_" in base:
        return None  # nas diagonais aprovadas o passo é para o lado e para a frente; a direção exata varia no jogo
    return 0, 0


def slip(poses, velocity):
    """Quanto o pé de apoio escorrega: fração da velocidade do jogo (andando) ou px (parado)."""
    if velocity is None:
        return None
    feet = []
    for pose in poses:
        heights = {leg: min(pose.point(leg, s)[1] for s in SOLE) for leg in LEGS}
        feet.append((heights, {leg: pose.point(leg, (0, -rig.LEG, 0)) for leg in LEGS}))
    speed = math.hypot(*velocity)
    worst = 0.0
    if speed == 0:
        for leg in LEGS:
            xs = [f[1][leg] for f in feet]
            worst = max(worst, max(math.dist((p[0], p[2]), (xs[0][0], xs[0][2])) for p in xs))
        return worst
    # Cada apoio: o trecho contínuo em que o mesmo pé é o mais baixo.
    start = 0
    support = []
    for heights, _ in feet:
        low, other = sorted(LEGS, key=lambda leg: heights[leg])
        # Os dois pés no chão (o instante da troca): continua o apoio de antes, em vez de escolher um ao acaso.
        tie = heights[other] - heights[low] < 0.01
        support.append(support[-1] if tie and support else low)
    for i in range(1, len(feet) + 1):
        if i < len(feet) and support[i] == support[start]:
            continue
        ticks = (poses[i - 1].time - poses[start].time) / TICK
        if ticks >= 2:
            leg = support[start]
            a, b = feet[start][1][leg], feet[i - 1][1][leg]
            # O pé parado no chão anda para trás no corpo na velocidade do jogador.
            error = math.hypot((b[0] - a[0]) / ticks + velocity[0], (b[2] - a[2]) / ticks + velocity[1])
            worst = max(worst, error / speed)
        start = i
    return worst


def check(name, look):
    document = json.loads((DIR / f"{name}.json").read_text(encoding="utf-8"))
    animation = document["animations"][name]
    bones, length = animation["bones"], animation["animation_length"]
    times = {round(i * TICK / 2, 4) for i in range(int(length / TICK * 2) + 1)} | {length}
    for channels in bones.values():
        for keys in channels.values():
            times |= {float(t) for t in keys}
    poses = [Pose(bones, t) for t in sorted(times)]
    kind, side = placement(name)

    results = []  # (medida, valor, limite, reprovada, onde)

    def worst(label, limit, values):
        value, where = max(values, key=lambda v: v[0])
        results.append((label, value, limit, value > limit, where))

    if kind:
        worst("parede", MAX_IN_WALL if kind == "perfil" else MAX_IN_CORNER,
              [(depth, f"{part} em {p.time:g}s") for p in poses for depth, part in [wall_depth(p, kind, side, look)]])
    worst("ombro", MAX_SHOULDER, [
        (math.dist(p.point("torso", rig.subtract(rig.PIVOT[arm], rig.PIVOT["torso"])), p.parts[arm][1]),
         f"{arm} em {p.time:g}s") for p in poses for arm in ("right_arm", "left_arm")])
    if "_draw_" in name or "_undraw_" in name:
        # Mão e antebraço (a ponta do braço) não entram na cabeça nem no tronco, e o cotovelo só dobra para o lado certo.
        forearms = [(p, arm, [v for v in POINTS[arm] if v[1] <= -7]) for p in poses for arm in ("right_arm", "left_arm")]
        for label, body in (("mao na cabeca", "head"), ("mao no tronco", "torso")):
            worst(label, MAX_HAND_IN, [(max(p.depth(p.point(arm, v), body) for v in points), f"{arm} em {p.time:g}s")
                                       for p, arm, points in forearms])
        worst("cotovelo", MAX_ELBOW, [(-p.bend[arm], f"{arm} em {p.time:g}s") for p, arm, _ in forearms])
        worst("cotovelo p/ dentro", MAX_ELBOW_IN, [(p.elbow_inward(arm), f"{arm} em {p.time:g}s") for p, arm, _ in forearms])
        worst("cotovelo ao contrario", 0.01, [(p.bend[arm], f"{arm} em {p.time:g}s") for p, arm, _ in forearms])
    bent = [(p, leg) for p in poses for leg in LEGS]
    worst("joelho", MAX_KNEE, [(p.bend[leg], f"{leg} em {p.time:g}s") for p, leg in bent])
    worst("joelho ao contrario", 0.01, [(-p.bend[leg], f"{leg} em {p.time:g}s") for p, leg in bent])
    worst("joelho p/ tras", 0.01, [(p.knee_backward(leg), f"{leg} em {p.time:g}s") for p, leg in bent])
    worst("quadril", MAX_AIM_GAP if name.startswith("cover_trans_aim_") else MAX_GAP, [
        (min(p.distance(p.point(leg, v), "torso") for v in POINTS[leg] if v[1] >= -4), f"{leg} em {p.time:g}s")
        for p in poses for leg in LEGS])
    if kind == "quina":  # o passo do perfil é longo de propósito; na mira o corpo é uma coluna sobre os pés
        worst("perna fora", MAX_LEG_OFFSET, [
            (math.dist(p.point(leg, (0, 0, 0))[::2], p.point("torso", (0, -12, 0))[::2]), f"{leg} em {p.time:g}s")
            for p in poses for leg in LEGS])
        worst("pes abertos", MAX_STANCE, [
            (math.dist(p.point("left_leg", (0, -rig.LEG, 0))[::2], p.point("right_leg", (0, -rig.LEG, 0))[::2]),
             f"{p.time:g}s") for p in poses])
    worst("pescoco", MAX_GAP, [
        (min(p.distance(p.point("head", v), "torso") for v in POINTS["head"] if v[1] <= 2), f"{p.time:g}s")
        for p in poses])
    soles = [(p, leg, min(p.point(leg, s)[1] for s in SOLE)) for p in poses for leg in LEGS]
    worst("apoio no ar", MAX_FLOOR, [(min(h for q, _, h in soles if q is p), f"{p.time:g}s") for p in poses])
    if not name.startswith(SOURCE_SINKS):
        worst("pe no chao", MAX_FLOOR, [(-h, f"{leg} em {p.time:g}s") for p, leg, h in soles])
    if name.startswith("cover_trans_"):
        # O pé de apoio (o mais baixo) não pode correr pelo chão: mede o quanto ele anda entre amostras.
        speeds = []
        for before, after in zip(poses, poses[1:]):
            leg = min(LEGS, key=lambda l: before.point(l, (0, -rig.LEG, 0))[1])
            a, b = before.point(leg, (0, -rig.LEG, 0)), after.point(leg, (0, -rig.LEG, 0))
            speeds.append((math.dist((a[0], a[2]), (b[0], b[2])) / ((after.time - before.time) / TICK),
                           f"{leg} em {before.time:g}s"))
        # Na chegada o corpo ainda vem deslizando do deslize ou da corrida: o pé pode correr mais.
        worst("pe corre", MAX_LAND_FOOT_SPEED if "_land_" in name else MAX_FOOT_SPEED, speeds)
    slipped = slip(poses, walk_velocity(name))
    if slipped is not None:
        moving = any(walk_velocity(name))
        limit = MAX_SLIP if moving else MAX_IDLE_SLIP
        results.append(("patina" if moving else "pe anda", slipped, limit, slipped > limit, "fração" if moving else "px"))
    if animation.get("loop"):
        breaks = [(max(abs(a - b) for a, b in zip(ends[0], ends[1])), f"{part}.{channel}")
                  for part, channels in bones.items() for channel, keys in channels.items()
                  for ordered in [sorted(keys.items(), key=lambda kv: float(kv[0]))]
                  for ends in [(vector(ordered[0][1]), vector(ordered[-1][1]))]]
        worst("laco", 0.011, breaks)
    return results


def main():
    arguments = sys.argv[1:]
    look, detail, names = 0.0, False, []
    while arguments:
        argument = arguments.pop(0)
        if argument == "--olhar":
            look = float(arguments.pop(0))
        elif argument == "--detalhe":
            detail = True
        else:
            names.append(argument.removesuffix(".json"))
    if not names:
        names = sorted(p.stem for p in DIR.glob("cover_*.json"))
        if not names:
            sys.exit("nenhuma cover_wall_idle/walk_* ou cover_corner_* em " + str(DIR))
    failed = False
    for name in names:
        results = check(name, look)
        bad = any(r[3] for r in results)
        failed |= bad
        print(f"{'REPROVADA' if bad else 'ok':9} {name}")
        for label, value, limit, over, where in results:
            if over or detail:
                print(f"    {'X' if over else ' '} {label:12} {value:6.2f} (max {limit:g})  {where}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
