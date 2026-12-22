# Browmove

<img src="data/io.github.cebpereira.Browmove.svg" width="160" align="right" alt="Bro, um caranguejo-eremita cuja concha é uma janela de navegador">

[English](README.md)

Leva favoritos e histórico entre perfis de Vivaldi, Brave, Chrome e Chromium, em qualquer sentido. Você vê o que vai, escolhe item por item e pode desfazer depois. O Browmove também troca a foto dos perfis.

É um aplicativo nativo para Linux, feito com GTK 4 e libadwaita. Tudo acontece no seu computador: ele não usa a internet.

![Escolha do perfil de origem e do perfil de destino](docs/images/home.pt.png)

![Escolha do histórico que vai, site por site](docs/images/choose.pt.png)

## Instalar

| Distribuição | Como |
|---|---|
| Arch | Baixe o `.pkg.tar.zst` da [última versão](https://github.com/cebpereira/browmove/releases/latest) e rode `sudo pacman -U ./browmove-*.pkg.tar.zst` |
| Debian 13, Ubuntu 25.04 ou mais novo | Baixe o `.deb` da [última versão](https://github.com/cebpereira/browmove/releases/latest) e rode `sudo apt install ./browmove_*_all.deb` |
| Fedora 42 ou mais novo | Baixe o `.rpm` da [última versão](https://github.com/cebpereira/browmove/releases/latest) e rode `sudo dnf install ./browmove-*.noarch.rpm` |

Para atualizar, baixe e instale a versão nova do mesmo jeito. O Browmove ainda não está no AUR, que no momento não aceita contas novas.

O Browmove precisa da libadwaita 1.7 ou mais nova, então não roda no Ubuntu 24.04. Para instalar pelo código-fonte, veja [CONTRIBUTING.pt.md](CONTRIBUTING.pt.md).

## O que é levado

| Dado | Vai? |
|---|---|
| Favoritos e pastas | Sim |
| Histórico, com a data de cada visita | Sim. Brave, Chrome e Chromium apagam sozinhos as visitas com mais de 90 dias |
| Senhas | Não. O Browmove mostra como exportar e importar pelo arquivo CSV dos próprios navegadores |
| Cookies, abas abertas, extensões, configurações, notas e workspaces | Não |

Levar o mesmo perfil outra vez não duplica itens.

## Seus dados

- **A origem é só lida.** Ela pode ficar aberta durante a mudança.
- **O destino é copiado antes de cada alteração.** O navegador precisa estar fechado e já ter sido aberto pelo menos uma vez.
- **Para desfazer**, abra **Menu → Backups** e clique em **Restaurar**. O que entrou no perfil depois do backup sai dele, mas fica guardado em um novo backup.
- **Formato desconhecido é recusado.** Se uma atualização do navegador mudar os arquivos, o Browmove não altera nada e avisa.
- Os backups ficam em `~/.local/share/browmove/backups` e nunca são apagados sozinhos. Eles guardam seus favoritos e seu histórico, então apague os que não precisar mais.

O Browmove grava nos arquivos internos dos navegadores e não tem vínculo com nenhum deles. Para dados que você não pode perder, mantenha também o seu próprio backup.

## Fotos de perfil

Na aba **Fotos de perfil**, use letras com uma cor ou uma imagem. O navegador precisa estar fechado.

- **Vivaldi:** usa a opção de imagem própria do navegador.
- **Brave, Chrome e Chromium:** usam o campo interno da foto da conta Google, que uma atualização pode mudar. Perfis com conta Google conectada ficam de fora.

## Idioma

O Browmove segue o idioma do sistema: português ou inglês. Para escolher: `LANGUAGE=pt_BR browmove`.

## Quem é o caranguejo?

É o Bro. Caranguejos-eremitas trocam de concha quando crescem e seguem a vida. O Bro faz isso com navegadores.

## Como colaborar

Relatos de problemas, traduções e código são bem-vindos, em português ou em inglês. Comece por [CONTRIBUTING.pt.md](CONTRIBUTING.pt.md).

## Licença

GPL-3.0-or-later. Veja [LICENSE](LICENSE).
