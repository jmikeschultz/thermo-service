#!/usr/bin/env bash
set -euo pipefail

iptables -t nat -A PREROUTING -p tcp --dport 80 -j REDIRECT --to-port 8080
iptables -t nat -A OUTPUT     -p tcp --dport 80 -j REDIRECT --to-port 8080
