#!/usr/bin/env bash
# Instala o RTK (github.com/rtk-ai/rtk, edicao oss, Apache-2.0) para o Claude Code gastar menos tokens com saida de comando.
# Rodar com o usuario que usa o Claude Code:  bash deploy/economia_tokens.sh
# Desfazer:  rtk init -g --uninstall && rm ~/.local/bin/rtk
set -euo pipefail
VERSAO=v1.4.0
case "$(uname -m)" in
  x86_64)        ALVO=x86_64-unknown-linux-musl;  SOMA=73a40ba6c7a1c4d2dc92f59976dfb043203e52d714d20efc906297a254a7a838 ;;
  aarch64|arm64) ALVO=aarch64-unknown-linux-musl; SOMA=0e36be83aaffe3e7d035547b5c7bd496c27c9b1d0956353ed47fcae39f9f3f08 ;;
  *) echo "Processador nao previsto: $(uname -m)"; exit 1 ;;
esac
[ "$(uname -s)" = Linux ] || { echo "Este script e para Linux. No Windows: deploy/windows/economia_tokens.ps1"; exit 1; }
TMP=$(mktemp -d)
curl -fsSL -o "$TMP/rtk.tar.gz" "https://github.com/rtk-ai/rtk/releases/download/$VERSAO/rtk-oss-$ALVO.tar.gz"
echo "$SOMA  $TMP/rtk.tar.gz" | sha256sum -c - || { echo "Arquivo diferente do esperado. Nada foi instalado."; exit 1; }
tar -xzf "$TMP/rtk.tar.gz" -C "$TMP"
install -Dm755 "$(find "$TMP" -type f -name rtk | head -1)" "$HOME/.local/bin/rtk"
export PATH="$HOME/.local/bin:$PATH"
grep -qs '.local/bin' "$HOME/.profile" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.profile"
rtk init -g --agent claude --auto-patch
rtk --version
echo "Pronto. Abra um terminal novo e reinicie o Claude Code. Para ver a economia: rtk gain"
