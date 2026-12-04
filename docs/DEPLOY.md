# Deployment

Two supported shapes: a Windows desktop box for personal use, and a Linux VPS serving the
shared web instance. Nothing here contains credentials — fill the placeholders yourself.

## Windows desktop

1. Install Python 3.11+ and Ollama for Windows.
2. `pip install -r requirements.txt`
3. `ollama pull llama3.2:3b`
4. `run.bat` starts the terminal client against the public instance.
   For a local server: `python -m uvicorn main:app --host 127.0.0.1 --port 8000`
   and set `PU_URL=http://127.0.0.1:8000/`.

## Linux VPS

### Packages

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip curl
curl -fsSL https://ollama.com/install.sh | sh
```

Ollama runs as a systemd service on `127.0.0.1:11434`. Two tunables matter:

```bash
sudo systemctl edit ollama
# [Service]
# Environment=OLLAMA_KEEP_ALIVE=-1
# Environment=OLLAMA_MAX_LOADED_MODELS=1
# Environment=OLLAMA_NUM_THREADS=<number of vCPUs>
sudo systemctl restart ollama
```

`KEEP_ALIVE=-1` keeps the model resident, which removes a 30–90s reload between requests.
It costs RAM (about 2.6 GB for a 3B model) and buys the whole latency budget.

A swap file is worth adding on a 8 GB box:

```bash
sudo fallocate -l 8G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### Application

```bash
sudo useradd -r -m -d /opt/prompt-architect -s /usr/sbin/nologin architect
sudo -u architect git clone https://github.com/hisigma/prompt-architect.git /opt/prompt-architect
cd /opt/prompt-architect
sudo -u architect python3 -m venv venv
sudo -u architect ./venv/bin/pip install -r requirements.txt
```

`/etc/systemd/system/prompt-architect.service`:

```ini
[Unit]
Description=prompt-architect API
After=network-online.target ollama.service
Wants=network-online.target

[Service]
Type=exec
User=architect
Group=architect
WorkingDirectory=/opt/prompt-architect
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=OLLAMA_URL=http://127.0.0.1:11434
Environment=OLLAMA_KEEP_ALIVE=-1
Environment=UPGRADER_MODEL=llama3.2:3b
Environment=UPGRADER_MAX_TOKENS=700
Environment=UPGRADER_MAX_CONCURRENCY=1
Environment=UPGRADER_QUEUE_MAX=6
ExecStart=/opt/prompt-architect/venv/bin/gunicorn main:app \
  -k uvicorn.workers.UvicornWorker -w 1 -b 127.0.0.1:8000 \
  --timeout 900 --graceful-timeout 30 --keep-alive 75 \
  --error-logfile - --access-logfile /dev/null
Restart=always
RestartSec=3

NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/prompt-architect
ProtectKernelTunables=true
ProtectKernelModules=true
RestrictSUIDSGID=true
LockPersonality=true
MemoryMax=1G

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now prompt-architect
```

### Reverse proxy (Apache)

The streaming endpoint must not be buffered. `flushpackets=on` is the whole trick.

```apache
ProxyTimeout 1800
ProxyPass        /upgrader/ http://127.0.0.1:8000/ flushpackets=on retry=1 timeout=1800
ProxyPassReverse /upgrader/ http://127.0.0.1:8000/

<Location /upgrader/>
    Require all granted
    ProxyAddHeaders On
    Header always set X-Content-Type-Options "nosniff"
    Header always set Cache-Control "no-store"
</Location>
```

```bash
sudo a2enmod proxy proxy_http headers
sudo a2enconf prompt-architect
sudo apache2ctl configtest && sudo systemctl reload apache2
```

nginx equivalent is in `nginx.conf` — the important line is `proxy_buffering off` on the
SSE route.

### Access control

Set `UPGRADER_TOKEN` to require `X-PU-Token` on generation routes; `/api/health` stays open
so monitoring keeps working. Without it, anyone who finds the URL can spend your CPU.

```bash
systemctl edit prompt-architect
# [Service]
# Environment=UPGRADER_TOKEN=change-me
```

## Docker

```bash
cp .env.example .env      # set UPGRADER_MODEL
docker compose up -d --build
docker compose logs -f pull
```

The `pull` service downloads the model once and exits. The API binds to `127.0.0.1:8000`
only; put the reverse proxy in front.

## Rollback

```bash
sudo systemctl disable --now prompt-architect
sudo rm -f /etc/systemd/system/prompt-architect.service
sudo a2disconf prompt-architect
sudo a2dismod proxy proxy_http headers   # only if nothing else uses them
sudo systemctl daemon-reload && sudo systemctl reload apache2
sudo rm -rf /opt/prompt-architect
```

## Sizing

| Users | vCPU | RAM | Reality |
|---|---|---|---|
| 1 | 2 | 4 GB | works, ~4 min per prompt |
| 3–5 | 4 | 8 GB | queue of a few minutes, comfortable |
| 10+ | GPU | 16 GB | 3090/4090 range: ~10s per prompt |

CPU inference is memory-bandwidth bound. A 3B model at Q4 fits in ~2.6 GB and generates
around 4 tok/s per vCPU-class core; an 8B model is roughly 2.5× slower and needs ~5 GB.
