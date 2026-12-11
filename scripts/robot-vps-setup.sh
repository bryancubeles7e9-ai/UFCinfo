#!/usr/bin/env bash
# Instala el robot de resultados de CageInfo en un servidor Ubuntu/Debian como servicio que arranca solo.
#
# Uso, como root, con el archivo del robot ya copiado al servidor:
#   sudo bash robot-vps-setup.sh ~/ufcinfo_robot.py
#
# Usa el MISMO archivo que tu PC (copiarlo no anula nada); descargar uno nuevo en «Tu cuenta»
# dejaría sin clave a los robots que ya tienes. Se puede volver a ejecutar para actualizar la instalación.
set -euo pipefail

ROBOT="${1:-/root/ufcinfo_robot.py}"
HOME_DIR=/opt/ufcinfo-robot
USER_NAME=ufcrobot
SERVICE=ufcinfo-robot

[ "$(id -u)" -eq 0 ] || { echo "Ejecútalo como root (o con sudo)."; exit 1; }
[ -f "$ROBOT" ] || { echo "No encuentro el robot en $ROBOT. Cópialo antes con: scp ufcinfo_robot.py ubuntu@IP:~/"; exit 1; }
python3 -m py_compile "$ROBOT" || { echo "Ese archivo no es un robot válido."; exit 1; }

echo "1/5 Paquetes del sistema…"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3-venv libatomic1 ufw unattended-upgrades >/dev/null

echo "2/5 Usuario sin privilegios para el robot…"
id "$USER_NAME" >/dev/null 2>&1 || useradd --system --create-home --home-dir "$HOME_DIR" --shell /usr/sbin/nologin "$USER_NAME"
install -o "$USER_NAME" -g "$USER_NAME" -m 600 "$ROBOT" "$HOME_DIR/ufcinfo_robot.py"

echo "3/5 Python, Playwright y Chromium (tarda unos minutos)…"
sudo -u "$USER_NAME" python3 -m venv "$HOME_DIR/venv"
sudo -u "$USER_NAME" "$HOME_DIR/venv/bin/pip" install --quiet --upgrade pip playwright
"$HOME_DIR/venv/bin/playwright" install-deps chromium >/dev/null
sudo -u "$USER_NAME" "$HOME_DIR/venv/bin/playwright" install chromium >/dev/null

echo "4/5 Servicio que arranca con el servidor y se reinicia si falla…"
cat > "/etc/systemd/system/$SERVICE.service" <<EOF
[Unit]
Description=CageInfo · robot de resultados en directo
Wants=network-online.target
After=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$HOME_DIR
ExecStart=$HOME_DIR/venv/bin/python $HOME_DIR/ufcinfo_robot.py
Restart=always
RestartSec=30
Environment=PYTHONUNBUFFERED=1
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$HOME_DIR
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable "$SERVICE" >/dev/null 2>&1
systemctl restart "$SERVICE"

echo "5/5 Cortafuegos (solo SSH de entrada) y actualizaciones de seguridad automáticas…"
ufw allow OpenSSH >/dev/null
ufw --force enable >/dev/null
dpkg-reconfigure -f noninteractive unattended-upgrades >/dev/null 2>&1 || true

sleep 5
if systemctl is-active --quiet "$SERVICE"; then
  echo "Listo: el robot está en marcha. En unos minutos saldrá en «Tus robots» de CageInfo con el nombre de este servidor."
else
  echo "El robot no ha arrancado. Mira el motivo con: journalctl -u $SERVICE -n 50"; exit 1
fi
cat <<EOF

Comandos útiles:
  systemctl status $SERVICE                 ¿está en marcha?
  systemctl restart $SERVICE                reiniciarlo
  journalctl -u $SERVICE -f                 ver lo que hace en directo (Ctrl+C para salir)
  sudo -u $USER_NAME $HOME_DIR/venv/bin/python $HOME_DIR/ufcinfo_robot.py --prueba URL   probar una página de UFC.com sin enviar
EOF
