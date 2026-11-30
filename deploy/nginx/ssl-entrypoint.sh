#!/bin/sh
set -e
if [ -z "${DOMAIN}" ]; then
  echo "DOMAIN is required for TLS nginx config" >&2
  exit 1
fi
if [ -z "${ADMIN_URL}" ]; then
  echo "ADMIN_URL is required for TLS nginx config" >&2
  exit 1
fi
if [ ! -f /nginx-ssl.template ]; then
  echo "/nginx-ssl.template is missing" >&2
  exit 1
fi
ADMIN_URL=$(printf '%s' "$ADMIN_URL" | sed 's#^/*##; s#/*$##')/
export ADMIN_URL
envsubst '${DOMAIN} ${ADMIN_URL}' < /nginx-ssl.template > /etc/nginx/conf.d/default.conf
exec nginx -g "daemon off;"
