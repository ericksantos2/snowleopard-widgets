#!/usr/bin/env bash
set -euo pipefail

DEFAULT_REPO_URL="https://github.com/ericksantos2/snowleopard-widgets.git"
REPO_URL="${SNOWLEOPARD_WIDGETS_REPO:-$DEFAULT_REPO_URL}"
REPO_REF="${SNOWLEOPARD_WIDGETS_REF:-main}"
CLONE_DIR="${SNOWLEOPARD_WIDGETS_DIR:-${HOME}/.local/share/snowleopard-widgets}"
DEST_DIR="${HOME}/.config/snowleopard/widgets"
MODE="link"
TARGETS=()
TMP_CLONE=""

cleanup() {
    if [[ -n "$TMP_CLONE" && -d "$TMP_CLONE" ]]; then
        rm -rf "$TMP_CLONE"
    fi
}
trap cleanup EXIT

usage() {
    cat <<EOF
Uso:
  Local: ./install.sh [opções] [widget...]
  Curl:  curl -fsSL https://raw.githubusercontent.com/ericksantos2/snowleopard-widgets/main/install.sh | bash -s -- [opções] [widget...]

Opções:
  --link            Cria symlink em ~/.config/snowleopard/widgets/ (padrão)
  --copy            Copia os arquivos para ~/.config/snowleopard/widgets/
  --clone-dir DIR   Diretório do clone quando executado via curl (padrão: ~/.local/share/snowleopard-widgets)
  --repo URL        URL do repositório Git (útil para forks)
  --ref BRANCH/TAG  Branch ou tag para clonar via curl (padrão: main)
  -h, --help        Mostra esta ajuda

Se nenhum widget for informado, instala todos os widgets do repositório.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --copy) MODE="copy"; shift ;;
        --link) MODE="link"; shift ;;
        --clone-dir) CLONE_DIR="$2"; shift 2 ;;
        --repo) REPO_URL="$2"; shift 2 ;;
        --ref) REPO_REF="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) TARGETS+=("$1"); shift ;;
    esac
done

has_widgets_dir() {
    local dir="$1"
    [[ -d "$dir" ]] || return 1
    for d in "$dir"/*/; do
        [[ -f "${d}manifest.json" ]] && return 0
    done
    return 1
}

# Detecta execução local vs. via pipe (curl | bash)
SCRIPT_PATH="${BASH_SOURCE[0]:-}"
REPO_DIR=""
if [[ -n "$SCRIPT_PATH" && -f "$SCRIPT_PATH" ]]; then
    CANDIDATE_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
    if has_widgets_dir "$CANDIDATE_DIR"; then
        REPO_DIR="$CANDIDATE_DIR"
    fi
fi

if [[ -z "$REPO_DIR" ]]; then
    if ! command -v git >/dev/null 2>&1; then
        echo "ERRO: 'git' não encontrado. Instale com: sudo pacman -S git" >&2
        exit 1
    fi

    if [[ "$MODE" == "copy" ]]; then
        TMP_CLONE="$(mktemp -d "${TMPDIR:-/tmp}/snowleopard-widgets.XXXXXX")"
        REPO_DIR="$TMP_CLONE"
        echo "Baixando widgets de ${REPO_URL} (${REPO_REF})..."
        git clone --depth 1 --branch "$REPO_REF" "$REPO_URL" "$REPO_DIR"
    else
        if [[ -d "${CLONE_DIR}/.git" ]]; then
            echo "Atualizando repositório em ${CLONE_DIR}..."
            git -C "$CLONE_DIR" pull --ff-only
        else
            if [[ -e "$CLONE_DIR" ]]; then
                echo "ERRO: ${CLONE_DIR} já existe e não é um repositório Git. Use --clone-dir ou --copy." >&2
                exit 1
            fi
            mkdir -p "$(dirname "$CLONE_DIR")"
            echo "Clonando ${REPO_URL} (${REPO_REF}) em ${CLONE_DIR}..."
            git clone --depth 1 --branch "$REPO_REF" "$REPO_URL" "$CLONE_DIR"
        fi
        REPO_DIR="$CLONE_DIR"
    fi
fi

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
