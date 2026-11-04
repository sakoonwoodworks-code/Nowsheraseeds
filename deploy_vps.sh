#!/usr/bin/env bash
# ==============================================================================
# Automated 1-Click Deployment Script for Nowshera Seeds ERP
# Optimized for Hostinger VPS (Ubuntu 22.04 / 24.04 LTS / Debian)
# ==============================================================================
set -e

# Usage: bash deploy_vps.sh [optional_domain_or_ip]
DOMAIN_OR_IP="${1:-_}"
PROJECT_DIR="/var/www/nowsheraseed"
REPO_URL="https://github.com/Wajahat35/nowsheraseed.git"

echo "=================================================================="
echo "🌱 Starting Deployment for Nowshera Seeds ERP & Website"
echo "Target: $DOMAIN_OR_IP"
echo "=================================================================="

# 1. Update system & install dependencies
echo "==> [1/7] Installing required system packages..."
sudo apt update -y
sudo apt install -y python3 python3-pip python3-venv python3-dev \
    nginx git curl build-essential libpq-dev default-libmysqlclient-dev pkg-config

# 2. Setup project directory
echo "==> [2/7] Setting up project directory at $PROJECT_DIR..."
sudo mkdir -p $PROJECT_DIR
sudo chown -R $USER:$USER $PROJECT_DIR

if [ -d "$PROJECT_DIR/.git" ]; then
    echo "Updating existing repository..."
    cd $PROJECT_DIR
    git fetch origin
    git reset --hard origin/main
else
    echo "Cloning repository from GitHub..."
    git clone $REPO_URL $PROJECT_DIR
    cd $PROJECT_DIR
fi

# 3. Setup Python virtual environment
echo "==> [3/7] Setting up Python virtual environment & installing dependencies..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 4. Generate Production .env if not exists
echo "==> [4/7] Configuring environment variables..."
if [ ! -f ".env" ]; then
    RANDOM_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(50))")
    cat <<EOF > .env
DEBUG=False
SECRET_KEY=$RANDOM_KEY
ALLOWED_HOSTS=*,$DOMAIN_OR_IP
DJANGO_SETTINGS_MODULE=seed_erp.settings
EOF
    echo "Generated production .env file."
fi

# 5. Database migrations, data import & static collection
echo "==> [5/7] Running database migrations & collecting static files..."
python manage.py migrate --noinput
python manage.py setup_production
python manage.py collectstatic --noinput

# 6. Configure systemd service for Gunicorn
echo "==> [6/7] Creating systemd background service (nowsheraseed.service)..."
sudo cat <<EOF | sudo tee /etc/systemd/system/nowsheraseed.service > /dev/null
[Unit]
Description=Gunicorn daemon for Nowshera Seeds ERP
After=network.target

[Service]
User=$USER
Group=www-data
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=$PROJECT_DIR/.env
ExecStart=$PROJECT_DIR/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 --timeout 120 seed_erp.wsgi:application
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable nowsheraseed
sudo systemctl restart nowsheraseed

# 7. Configure Nginx Reverse Proxy
echo "==> [7/7] Configuring Nginx web server..."
SERVER_NAME_LINE="server_name $DOMAIN_OR_IP;"
if [ "$DOMAIN_OR_IP" = "_" ]; then
    SERVER_NAME_LINE="server_name _;"
fi

sudo cat <<EOF | sudo tee /etc/nginx/sites-available/nowsheraseed > /dev/null
server {
    listen 80;
    $SERVER_NAME_LINE

    client_max_body_size 50M;

    # Static assets
    location /static/ {
        alias $PROJECT_DIR/staticfiles/;
        expires 30d;
        add_header Cache-Control "public, no-transform";
    }

    # Uploaded media (logos, certificates, reports)
    location /media/ {
        alias $PROJECT_DIR/media/;
        expires 30d;
    }

    # Everything else forwarded to Django Gunicorn
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/nowsheraseed /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx

echo "=================================================================="
echo "🎉 SUCCESS: Nowshera Seeds ERP & Website is Live!"
echo "Public Website : http://$DOMAIN_OR_IP"
echo "ERP Staff Login: http://$DOMAIN_OR_IP/login/"
echo "Default Admin  : admin  |  Password: admin123"
echo "=================================================================="
