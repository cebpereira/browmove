# Como colaborar

[English](CONTRIBUTING.md)

Issues e pull requests são bem-vindos em português ou em inglês.

## Relatar um problema

Abra uma [issue](https://github.com/cebpereira/browmove/issues/new/choose) com as versões do Browmove (`browmove --version`) e dos navegadores, o que você fez e o que aconteceu. **Não cole seu histórico, seus favoritos nem senhas**, e esconda dados pessoais nas capturas de tela.

## Preparar o ambiente

1. Instale as dependências:

   | Distribuição | Comando |
   |---|---|
   | Arch | `sudo pacman -S --needed make gettext python-gobject python-cairo gtk4 libadwaita` |
   | Debian, Ubuntu | `sudo apt install make gettext python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1` |
   | Fedora | `sudo dnf install make gettext python3-gobject python3-cairo gtk4 libadwaita gobject-introspection` |

2. Clone o repositório e ligue a conferência dos commits:

       git clone https://github.com/cebpereira/browmove.git
       cd browmove
       make hooks

| Comando | O que faz |
|---|---|
| `make run` | Roda pelo código-fonte |
| `make test` | Roda os testes. Os de interface precisam de uma sessão gráfica e são pulados sem ela |
| `make install` | Instala só para você, em `~/.local`. `make uninstall` remove |
| `make po` | Leva os textos novos do código para os arquivos de tradução |

### Não teste nos seus próprios perfis

Crie perfis descartáveis em outra pasta e aponte o Browmove para ela:

    mkdir -p ~/browmove-lab
    chromium --user-data-dir="$HOME/browmove-lab/chromium"
    vivaldi --user-data-dir="$HOME/browmove-lab/vivaldi"
    BROWMOVE_CONFIG_HOME=~/browmove-lab BROWMOVE_BACKUP_HOME=~/browmove-lab/backups make run

Os nomes das pastas precisam ser `vivaldi`, `chromium`, `google-chrome` ou `BraveSoftware/Brave-Browser`.

## Onde fica cada coisa

| Caminho | O que tem |
|---|---|
| `browmove/browsers.py` | Encontra navegadores e perfis, e diz se estão abertos |
| `browmove/chromium.py` | Lê e grava favoritos e histórico |
| `browmove/session.py` | Uma mudança entre dois perfis, sem interface |
| `browmove/backups.py`, `browmove/restore.py` | Os backups e a restauração |
| `browmove/avatar.py` | Fotos de perfil |
| `browmove/ui/` | As telas |
| `po/` | Traduções |
| `packaging/`, `scripts/`, `.github/workflows/` | Pacotes e releases |

## Regras que protegem os dados das pessoas

- A origem nunca é gravada.
- O destino é copiado antes de qualquer alteração, e os arquivos só são trocados quando tudo está pronto.
- Nada é gravado com o navegador aberto.
- Formato que não testamos é recusado, sem adivinhação.
- Mudança no que é gravado precisa de teste.

## Enviar uma mudança

1. Comece por uma issue. Se for mais que uma correção pequena, combine por lá primeiro.
2. Crie a branch a partir da `develop`: `feature/<issue>-<slug>`, `fix/<issue>-<slug>` ou `chore/<issue>-<slug>`, com o slug em inglês, como `fix/12-empty-folder-names`.
3. Faça os commits em inglês, no formato [Conventional Commits](https://www.conventionalcommits.org/pt-br/): `type(scope): subject`, em minúsculas, com até 80 caracteres depois do tipo e sem ponto final. Por exemplo: `fix(chromium): keep empty folder names`.
   - Tipos: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`.
   - O tipo define a próxima versão, então use `feat` e `fix` com cuidado.
4. Rode `make test`.
5. Abra o pull request **para a `develop`**, com o título no mesmo formato e `Closes #<issue>` na primeira linha.

As versões são publicadas automaticamente a partir da `main`. Os detalhes estão em [docs/releases.md](docs/releases.md).

## Traduzir

Os textos no código são em inglês, dentro de `tr()` ou `ntr()`. Um teste falha se algum texto ficar fora das traduções.

Para incluir um idioma, como o espanhol:

1. Copie `po/pt.po` para `po/es.po`, ajuste `Language` e `Plural-Forms` no começo e traduza cada `msgstr`.
2. Inclua `Comment[es]` e `Keywords[es]` em `data/io.github.cebpereira.Browmove.desktop.in`.
3. Rode `make test` e veja as telas com `LANGUAGE=es make run`.

## Licença

Ao colaborar, você concorda que sua contribuição fica sob a GPL-3.0-or-later, como o resto do projeto.
