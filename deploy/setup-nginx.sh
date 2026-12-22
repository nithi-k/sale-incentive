#!/bin/bash
# https://incentive.chaiyaboon.com → แอปที่ 127.0.0.1:18501 (ลิงก์เก่า :8501 เด้งมาที่นี่)
# รันบน 192.168.10.216 หลังมี cert แล้ว: sudo bash deploy/setup-nginx.sh
set -e
D=incentive.chaiyaboon.com
F=/etc/nginx/sites-available/incentive
L=/etc/nginx/sites-enabled/incentive
[ -f /etc/letsencrypt/live/$D/fullchain.pem ] || { echo "ยังไม่มี cert ของ $D"; exit 1; }
OLD=""; [ -f $F ] && { OLD=$(mktemp); cp $F $OLD; }
cat > $F <<CONF
server {
    listen 80;
    server_name $D;
    return 301 https://$D\$request_uri;
}
server {
    listen 8501 ssl;
    server_name $D;
    ssl_certificate     /etc/letsencrypt/live/$D/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$D/privkey.pem;
    error_page 497 =301 https://$D\$request_uri;
    return 301 https://$D\$request_uri;
}
server {
    listen 443 ssl;
    server_name $D;
    ssl_certificate     /etc/letsencrypt/live/$D/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$D/privkey.pem;
    client_max_body_size 200m;
    location / {
        proxy_pass http://127.0.0.1:18501;
        proxy_http_version 1.1;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 1h;
        proxy_buffer_size 32k; proxy_buffers 8 32k; proxy_busy_buffers_size 64k;
    }
}
CONF
ln -sf $F $L
if nginx -t; then systemctl reload nginx; echo "DONE https://$D"
else
  if [ -n "$OLD" ]; then cp $OLD $F; else rm -f $L; fi
  echo "config ผิด คืนค่าเดิมแล้ว ระบบอื่นไม่กระทบ"; exit 1
fi
