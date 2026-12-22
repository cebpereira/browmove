# Branches e releases

`issue → branch → PR → develop → PR de release → main`

| Branch | Sai de | Volta para |
|---|---|---|
| `feature/<issue>-<slug>`, `fix/<issue>-<slug>`, `chore/<issue>-<slug>` | `develop` | `develop` |
| `hotfix/<issue>-<slug>` | `main` | `main` e depois `develop` |

Commits e títulos de PR seguem Conventional Commits, em inglês: `type(scope): subject`. Rode `make hooks` uma vez para conferir isso a cada commit.

## Lançar uma versão

1. Abra um PR de `develop` para `main` com o título `release: vX.Y.Z`. O check **Release preview** mostra a versão e as notas. No corpo, repita `Closes #N` de cada issue incluída.
2. Faça o merge com **Create a merge commit**.
3. O workflow **Release** testa, monta os pacotes, instala cada um no Debian, no Fedora e no Arch, cria a tag, publica a release com os três pacotes e, se estiver ligado, atualiza o AUR. Se algo falhar antes da publicação, nada sai.

A versão vem dos commits desde a última tag:

| A release contém | Sobe | Exemplo |
|---|---|---|
| `type!:` ou `BREAKING CHANGE:` | major (minor enquanto for `0.x`) | v1.4.2 → v2.0.0 |
| algum `feat` | minor | v1.4.2 → v1.5.0 |
| só outros tipos | patch | v1.4.2 → v1.4.3 |

Um rodapé `Release-As: 1.0.0` em um commit define a versão. A primeira é a v0.1.0. Mudanças só em arquivos `.md` não geram versão.

## Ligar o AUR

Só funciona com o repositório público, porque o pacote baixa o código do GitHub.

Em dezembro de 2026, o AUR estava com o cadastro de contas novas fechado. Até reabrir, quem usa Arch instala o `.pkg.tar.zst` da release. Avisos: lista aur-general e notícias do Arch. Depois de ligar, troque a instrução do Arch no README, nos dois idiomas.

1. Crie a conta em https://aur.archlinux.org e uma chave só para isso: `ssh-keygen -t ed25519 -f aur -N ''`.
2. Cole `aur.pub` no perfil do AUR.
3. Guarde a chave privada e ligue a publicação:

       gh secret set AUR_SSH_KEY < aur
       gh variable set AUR_ENABLED --body true

4. Apague os dois arquivos da chave.
