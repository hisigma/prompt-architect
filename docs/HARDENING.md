## Hardening

The public instance runs behind this. It keeps every program working â€” same routes, same
response codes â€” while removing the noise a scanner sees.

### Apache

Drop this as `/etc/apache2/conf-available/99-hardening.conf`, then
`a2enconf 99-hardening && apache2ctl configtest && systemctl reload apache2`.

```apache
ServerTokens Prod
ServerSignature Off
TraceEnable Off

<Directory /var/www/>
    Options -Indexes +FollowSymLinks
</Directory>

<IfModule mod_headers.c>
    Header always unset X-Powered-By
    Header always unset X-Runtime
    Header always set Strict-Transport-Security "max-age=15552000; includeSubDomains"
    Header always set X-Content-Type-Options "nosniff"
    Header always set X-Frame-Options "DENY"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"
    Header always set Cross-Origin-Opener-Policy "same-origin"
    Header always set Permissions-Policy "geolocation=(), microphone=(), camera=(), payment=(), usb=()"
    Header always set Content-Security-Policy "default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; script-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'"
</IfModule>

<LocationMatch "^/\.well-known/">
    Require all granted
</LocationMatch>

<FilesMatch "^\.">
    Require all denied
</FilesMatch>

<FilesMatch "\.(bak|old|orig|save|swp|swo|sql|log|env|dist|patch|rej)$">
    Require all denied
</FilesMatch>

<Location /server-status>
    Require ip 127.0.0.1 ::1
</Location>
```

Also set `expose_php = Off` in `/etc/php/*/apache2/php.ini`.

The CSP allows `fonts.googleapis.com` because the landing page loads a webfont; trim it if
yours does not. `'unsafe-inline'` is there because the terminal UI ships its CSS and JS
inline â€” the service has no build step on purpose.

### Firewall

Only open what the box actually serves. SSH first, or you lock yourself out.

```bash
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 25/tcp && ufw allow 143/tcp && ufw allow 465/tcp && ufw allow 587/tcp && ufw allow 993/tcp
ufw --force enable
```

Everything else stays on loopback: Ollama on `11434`, the API on `8000`, the mail sockets
that do not need exposure.

### fail2ban

```ini
# /etc/fail2ban/jail.local
[DEFAULT]
bantime  = 1h
findtime = 10m
maxretry = 5
backend  = systemd
ignoreip = 127.0.0.1/8 ::1

[sshd]
enabled  = true
port     = ssh
maxretry = 4
bantime  = 4h

[apache-auth]
enabled  = true
port     = http,https
maxretry = 8
bantime  = 1h
```

### What stays public

`/upgrader/` is intentionally open so the demo works. Its cost is bounded by
`UPGRADER_MAX_CONCURRENCY` and `UPGRADER_QUEUE_MAX`, and `UPGRADER_TOKEN` closes it if you
would rather require `X-PU-Token`.

### Verify after applying

```bash
curl -sI https://your-host/login | grep -iE 'server:|strict-transport|content-security'
curl -s -o /dev/null -w '%{http_code}\n' https://your-host/
curl -s -o /dev/null -w '%{http_code}\n' https://your-host/.git/config   # 403
curl -s -o /dev/null -w '%{http_code}\n' https://your-host/index.html.bak # 403
```

