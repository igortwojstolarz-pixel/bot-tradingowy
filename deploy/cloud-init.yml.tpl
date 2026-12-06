#cloud-config
# Szablon dla serwera Hetzner. Wypełnia go scripts/przygotuj_serwer.py w workflow „serwer”.
# Serwer nie ma otwartych portów (zapora Hetzner bez reguł przychodzących) ani dostępu SSH.
# Kod pobiera sam z gałęzi main co 5 minut, więc wdrożenie = scalenie PR.
package_update: true
packages:
  - git
  - ca-certificates
  - curl

write_files:
  - path: /root/config.private.json.b64
    permissions: "0600"
    content: __CONFIG_B64__

  - path: /usr/local/bin/igorstraders-aktualizuj
    permissions: "0755"
    content: |
      #!/bin/bash
      # Pobiera main; gdy jest nowy kod (albo --wymus), restartuje bota.
      set -euo pipefail
      cd /opt/igorstraders
      git fetch -q origin main
      if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ] || [ "${1:-}" = "--wymus" ]; then
        git reset -q --hard origin/main
        chown -R 1000:1000 /opt/igorstraders/user_data
        docker compose -f deploy/docker-compose.live.yml pull -q
        docker compose -f deploy/docker-compose.live.yml up -d --remove-orphans
        echo "$(date -u +%FT%TZ) wdrozono $(git rev-parse --short HEAD)" >> /opt/dane/logs/wdrozenia.log
      fi

  - path: /etc/systemd/system/igorstraders-aktualizuj.service
    content: |
      [Unit]
      Description=igorstraders: pobierz nowy kod z main
      After=docker.service network-online.target
      [Service]
      Type=oneshot
      ExecStart=/usr/local/bin/igorstraders-aktualizuj

  - path: /etc/systemd/system/igorstraders-aktualizuj.timer
    content: |
      [Unit]
      Description=igorstraders: sprawdzaj main co 5 minut
      [Timer]
      OnBootSec=2min
      OnUnitActiveSec=5min
      [Install]
      WantedBy=timers.target

runcmd:
  # dysk z danymi (baza transakcji, logi, config z sekretami) przetrwa odtworzenie serwera
  - mkdir -p /opt/dane
  - DEV=$(ls /dev/disk/by-id/scsi-0HC_Volume_* | head -n 1); echo "$DEV /opt/dane ext4 discard,nofail,defaults 0 0" >> /etc/fstab
  - mount -a
  - mkdir -p /opt/dane/logs
  - base64 -d /root/config.private.json.b64 > /opt/dane/config.private.json
  - rm -f /root/config.private.json.b64
  - chmod 600 /opt/dane/config.private.json
  - chown -R 1000:1000 /opt/dane
  - curl -fsSL https://get.docker.com | sh
  - git clone -q __REPO_URL__ /opt/igorstraders
  - systemctl daemon-reload
  - systemctl enable --now igorstraders-aktualizuj.timer
  - /usr/local/bin/igorstraders-aktualizuj --wymus
