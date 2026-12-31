# Snow Leopard Widgets

Monorepo de widgets externos para a aba **Hoje** da Central de Notificações do **Snow Leopard Modernized** (`snowleopard-shell-widgets`).

## Pré-requisito

No repositório `projeto-interface`, instale a variante com suporte a widgets externos:

```bash
./install.sh --with-widgets
```

A variante padrão (Clean) não inclui o carregador de widgets.

## Instalação dos widgets

```bash
# Cria symlinks em ~/.config/snowleopard/widgets/ (padrão)
./install.sh

# Ou instala apenas um widget específico
./install.sh galaxy-buds

# Ou copia os arquivos em vez de criar symlinks
./install.sh --copy
```

## Widgets disponíveis

### `galaxy-buds`
Card para **Galaxy Buds 4** usando o CLI/IPC D-Bus nativo do `galaxybudsclient` (`galaxybudsclient-bin`):
- Exibe bateria **L / R / Estojo** (quando conectado; mantém o último valor válido do estojo quando a tampa fecha).
- Botões inline: **ANC**, **Ambiente** e **Off**.
- Clique no título do card abre a janela do **GalaxyBudsClient**.

Para inspecionar o JSON bruto retornado pelo seu fone conectado:

```bash
python3 galaxy-buds/buds-ctl.py raw
```

## Contrato do `manifest.json` (v2)

Cada subpasta com um `manifest.json` vira um **card próprio** na aba *Hoje*:

```json
{
  "name": "Nome do Card",
  "icon": "audio-headphones-symbolic",
  "description": "Texto inicial antes do primeiro status_cmd",
  "open_exec": "comando opcional ao clicar no título do card",
  "status_cmd": "comando opcional que imprime JSON de status",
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
  "active_actions": ["anc"]
}
```

Manifests antigos (v1) com apenas `name`, `description` e `exec` continuam compatíveis.
