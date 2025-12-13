#!/usr/bin/env bash
set -euo pipefail

add_redirect_rule() {
  local chain="$1"

  # Avoid duplicate rules on restart
  if ! iptables -t nat -C "$chain" -p tcp --dport 80 -j REDIRECT --to-port 8080 2>/dev/null; then
    iptables -t nat -A "$chain" -p tcp --dport 80 -j REDIRECT --to-port 8080
  fi
}

add_redirect_rule "PREROUTING"
add_redirect_rule "OUTPUT"
