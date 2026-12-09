# Fontes das referências de animação

Emotes de terceiros, **só para estudo**. Os JSONs desta pasta não são versionados (ver `.gitignore`)
e nunca entram no jar. Não copie keyframes deles para as animações do mod sem tratar a licença.

Origem: repositório [KosmX/emotes](https://github.com/KosmX/emotes), branch `dev`, pasta
`emotesAssets/src/main/resources/assets/emotecraft/emotes/`. Licença do repositório: **GPL-3.0**.
Autor indicado nos arquivos: KosmX. Baixados em 09/12/2026.

URL base: `https://raw.githubusercontent.com/KosmX/emotes/dev/emotesAssets/src/main/resources/assets/emotecraft/emotes/`

| Arquivo | URL | Licença | O que mostra (pelos valores das juntas) |
| :--- | :--- | :--- | :--- |
| `point.json` | URL base + `point.json` | GPL-3.0 | Braço direito estendido à frente e mantido: gesto de mira ou de apontar. |
| `here.json` | URL base + `here.json` | GPL-3.0 | Os dois braços erguidos balançando para os lados: chamar atenção. |
| `crying.json` | URL base + `crying.json` | GPL-3.0 | As duas mãos levadas ao rosto, com a cabeça baixa. |
| `waving.json` | URL base + `waving.json` | GPL-3.0 | Braço direito erguido para o lado, acenando, com o tronco levemente inclinado. |

## O que não foi encontrado

Nenhuma referência de agachar, andar furtivo, espiar ou correr com licença clara. Se você tiver
emotes próprios para essas poses, coloque-os nesta pasta e acrescente uma linha na tabela.

## Cuidados ao importar

- `point`, `here` e `crying` usam **radianos** (`"degrees": false`).
- Nenhum dos quatro declara `"version"`, então valem como versão 1: o leitor trata a parte `torso`
  como `body` (o jogador inteiro). O rig padrão não tem o grupo `body`.
