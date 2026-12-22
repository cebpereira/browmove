# Browmove

Leva favoritos e histórico entre perfis de Vivaldi, Brave, Chrome e Chromium, em qualquer sentido, e troca a foto dos perfis. Aplicativo nativo em GTK 4 e libadwaita.

## Instalar

Precisa de Python 3, PyGObject, pycairo, GTK 4 e libadwaita 1.7 ou mais nova. No Arch:

    sudo pacman -S --needed python-gobject python-cairo gtk4 libadwaita
    make install      # em ~/.local; "make uninstall" remove
    make run          # roda sem instalar

## Como funciona

- A origem é só leitura e pode ficar aberta. O navegador de destino precisa estar fechado e já ter sido aberto uma vez.
- Se o navegador usar um formato que o Browmove ainda não conhece, a migração é recusada e nada é alterado.
- Antes de gravar, o destino é copiado para `~/.local/share/browmove/backups`. Para desfazer, feche o navegador e copie `Bookmarks` e `History` do backup de volta para a pasta do perfil.
- Repetir a migração não duplica itens.
- Brave, Chrome e Chromium apagam visitas com mais de 90 dias.
- As senhas vão pelo CSV dos próprios navegadores. Cookies, extensões, notas e workspaces não são migrados.

Testes: `make test`

## Foto de perfil

Na aba "Fotos de perfil": letras com uma cor ou uma imagem, com prévia. O navegador do perfil precisa estar fechado. Também funciona pelo terminal (com ImageMagick):

    python3 -m browmove.avatar                                  # lista os perfis
    python3 -m browmove.avatar "brave:Profile 1" ~/foto.png
    python3 -m browmove.avatar "brave:Profile 1" --remover

- Vivaldi: usa a opção de imagem própria dele, em `vivaldi.profile_image_path` no `Local State`.
- Brave, Chrome e Chromium: usam o campo interno da foto de conta Google, que uma atualização pode mudar. Perfis com conta Google conectada ficam de fora.

## Licença

GPL-3.0-or-later. Veja [LICENSE](LICENSE).
