# Snow Leopard Widgets

Monorepo de widgets externos para a aba **Hoje** da Central de Notificações do **Snow Leopard Modernized** (`snowleopard-shell-widgets`).

## Pré-requisito

No repositório `projeto-interface`, instale a variante com suporte a widgets externos:

```bash
./install.sh --with-widgets
```

A variante padrão (Clean) não inclui o carregador de widgets.

## Instalação dos widgets

### Em uma linha (`curl | bash`)

Instalar todos os widgets (clona em `~/.local/share/snowleopard-widgets` e cria symlinks):

```bash
curl -fsSL https://raw.githubusercontent.com/ericksantos2/snowleopard-widgets/main/install.sh | bash
```

Instalar apenas um widget específico:

```bash
curl -fsSL https://raw.githubusercontent.com/ericksantos2/snowleopard-widgets/main/install.sh | bash -s -- media
```

Copiar os arquivos (sem manter o clone em `~/.local/share/snowleopard-widgets`):

```bash
curl -fsSL https://raw.githubusercontent.com/ericksantos2/snowleopard-widgets/main/install.sh | bash -s -- --copy
```

*(Requer `curl` e `git`. Também aceita `--clone-dir DIR`, `--repo URL` e `--ref BRANCH/TAG`.)*

### A partir de um clone local

Criar symlinks em `~/.config/snowleopard/widgets/` (padrão):

```bash
./install.sh
```

Instalar apenas um widget específico:

```bash
./install.sh galaxy-buds
```

Copiar os arquivos em vez de criar symlinks:

```bash
./install.sh --copy
```

## Widgets disponíveis

### `galaxy-buds`
Card para **Galaxy Buds 4** usando D-Bus direto (`busctl`) do `galaxybudsclient`:
- Exibe bateria **L / R / Estojo** (mostra `desconectado` em vez de `0%` quando um lado sai do ouvido/estojo).
- Botões inline: **ANC**, **Ambiente** e **Off** (bloqueados no Off quando apenas um lado está conectado).
- `hide_when_disconnected: true` (fica oculto quando nenhum Galaxy Buds está conectado).
- Clique no título do card abre a janela do **GalaxyBudsClient**.

### `weather`
Card de **Clima** usando a API gratuita **Open-Meteo** (sem chave de API, cache de 15 min):
- Detecta a cidade automaticamente via `ipwho.is`.
- Para fixar sua cidade, crie `~/.config/snowleopard/widgets/weather/config.json`:
  ```json
  { "city": "São Paulo" }
  ```
- Botão **Atualizar** para forçar consulta imediata.

### `media`
Card de **Controle de Mídia** via `playerctl` (MPRIS — Spotify, YouTube, VLC, etc.):
- Mostra música/artista atual e botões `⏮`, `⏯`, `⏭`.
- Oculta automaticamente quando nenhum player está aberto (`hide_when_disconnected: true`).

### `spotify-playlists`
Seletor de **Playlists do Spotify** (sem login, sem OAuth, sem precisar de API):
- Copia `playlists.example.json` para `~/.config/snowleopard/widgets/spotify-playlists/playlists.json` e cole seus links (`https://open.spotify.com/playlist/...`) ou URIs (`spotify:playlist:...`).
- Abre a playlist direto no app desktop do Spotify e já inicia a reprodução via MPRIS.

## Contrato do `manifest.json` (v2)

Cada subpasta com um `manifest.json` vira um **card próprio** na aba *Hoje*:

```json
{
  "name": "Nome do Card",
  "icon": "audio-headphones-symbolic",
  "description": "Texto inicial antes do primeiro status_cmd",
  "open_exec": "comando opcional ao clicar no título do card",
  "hide_when_disconnected": false,
  "status_cmd": "comando opcional que imprime JSON de status",
  "select_label": "Tocar",
  "select_exec": "comando opcional com __VALUE__ para o item escolhido no dropdown",
  "actions": [
    {
      "id": "anc",
      "label": "ANC",
      "exec": "comando executado ao clicar"
    }
  ]
}
```

Saída JSON esperada de `status_cmd`:

```json
{
  "connected": true,
  "subtitle": "L 85% • R 90% • Estojo 100%",
  "active_actions": ["anc"],
  "disabled_actions": [],
  "select_items": [
    { "id": "spotify:playlist:...", "label": "Minha Playlist" }
  ]
}
```

Manifests antigos (v1) com apenas `name`, `description` e `exec` continuam compatíveis.
