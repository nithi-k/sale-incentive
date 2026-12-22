#!/bin/bash
# https://incentive.chaiyaboon.com:8501 → แอปที่ 127.0.0.1:18501 (ภายในเท่านั้น: ห้าม forward port 8501 ที่ router)
# รันบน 192.168.10.216 หลังมี cert แล้ว: sudo bash deploy/setup-nginx.sh
set -e
D=incentive.chaiyaboon.com
F=/etc/nginx/sites-available/incentive
[ -f /etc/letsencrypt/live/$D/fullchain.pem ] || { echo "ยังไม่มี cert ของ $D"; exit 1; }
cat > $F <<CONF
server {
    listen 8501 ssl;
    server_name $D;
    ssl_certificate     /etc/letsencrypt/live/$D/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$D/privkey.pem;
    error_page 497 =301 https://$D:8501\$request_uri;   # เปิดด้วย http → https
    client_max_body_size 200m;
    if (\$host != $D) { return 301 https://$D:8501\$request_uri; }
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
ln -sf $F /etc/nginx/sites-enabled/incentive
if nginx -t; then systemctl reload nginx; echo "DONE https://$D:8501"
else rm -f /etc/nginx/sites-enabled/incentive; echo "config ผิด ถอดออกแล้ว ระบบอื่นไม่กระทบ"; exit 1; fi
