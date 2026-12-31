#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST_DIR="${HOME}/.config/snowleopard/widgets"
MODE="link"
TARGETS=()

usage() {
    cat <<EOF
Uso: ./install.sh [--copy|--link] [widget...]

Opções:
  --link    Cria symlink em ~/.config/snowleopard/widgets/ (padrão)
  --copy    Copia os arquivos para ~/.config/snowleopard/widgets/
  -h,--help Mostra esta ajuda

Se nenhum widget for informado, instala todos os widgets do repositório.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --copy) MODE="copy"; shift ;;
        --link) MODE="link"; shift ;;
        -h|--help) usage; exit 0 ;;
        *) TARGETS+=("$1"); shift ;;
    esac
done

mkdir -p "$DEST_DIR"

if [[ ${#TARGETS[@]} -eq 0 ]]; then
    for d in "$REPO_DIR"/*/; do
        [[ -f "${d}manifest.json" ]] || continue
        TARGETS+=("$(basename "$d")")
    done
fi

if [[ ${#TARGETS[@]} -eq 0 ]]; then
    echo "Nenhum widget encontrado." >&2
    exit 1
fi

for name in "${TARGETS[@]}"; do
    src="${REPO_DIR}/${name}"
    dst="${DEST_DIR}/${name}"
    if [[ ! -f "${src}/manifest.json" ]]; then
        echo "Widget inválido (sem manifest.json): ${name}" >&2
        exit 1
    fi
    rm -rf "$dst"
    if [[ "$MODE" == "link" ]]; then
        ln -s "$src" "$dst"
        echo "Linkado: ${dst} -> ${src}"
    else
        cp -a "$src" "$dst"
        echo "Copiado: ${dst}"
    fi
done

echo "Concluído! Ative a variante com widgets no projeto-interface com: ./install.sh --with-widgets"
