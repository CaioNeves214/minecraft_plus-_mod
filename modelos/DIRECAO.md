# Direção de arte

**Normativa.** Quem produz textura ou modelo (pessoa ou agente) segue estas regras. O usuário aprova este arquivo
(`arte.py aprovar direcao`); mudou uma letra, a aprovação cai e o `verificar` bloqueia (C03).

Cada regra cita os IDs que a verificam. "Só prancha" = nenhum script mede; confira na prancha (`arte.py prancha`).

1. **16 px por bloco; 1 texel = 1 pixel de modelo; nunca misturar densidades.** Verifica: P01, M05.
2. **Cor só das rampas da família.** Faltou cor: **pare e proponha a rampa ao usuário**; não invente. Verifica: P02, R01, R02.
3. **Item e GUI: luz do canto superior esquerdo. Entidade: topo e frente mais claros; sombra suave** (o jogo já escurece as faces). Verifica: P09 (só avisa; no vanilla a luz varia muito).
4. **Comece pela silhueta, depois tom médio, uma sombra, uma luz.** Legível em 16×16 sobre fundo claro e escuro. Verifica: P08, P12; legibilidade, só prancha.
5. **Sem suavização, desfoque, gradiente, ruído aleatório, sombreamento em travesseiro ou banding.** Dithering só em textura de material. Verifica: P03, P07, P10.
6. **Contorno: tom escuro da própria rampa, não preto puro, exceto em GUI.** Só prancha.
7. **Bioma novo muda as rampas, não a técnica; reaproveite a grade por `[[variante]]`.** Verifica: R03, P12, P13.
8. **Modelo: plano com transparência antes de muitos cubos; rotação só com motivo.** Verifica: M01, M02, M06, M07.
9. **Âncoras vanilla são referência de técnica. Copiar a textura vanilla é proibido.** Só prancha (a ficha lista as âncoras).
10. **Pedido ambíguo ou fora destas regras: pergunte, não improvise.** Só prancha.

## Fluxo

ficha → `compilar` → corrigir bloqueios → `prancha` → inspeção → aprovação do usuário → `promover`.
O usuário aprova: paletas, a primeira peça de cada família e qualquer mudança nesta direção.
