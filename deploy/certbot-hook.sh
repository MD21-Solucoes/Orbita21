#!/bin/sh
set -eu
case " ${RENEWED_DOMAINS:-} " in
  *" app.orbita21.com.br "*)
    nginx -t
    systemctl reload nginx
    ;;
esac
