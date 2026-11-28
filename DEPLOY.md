# Canlıya alma (deploy)

Site: https://www.irtifa.tr

## Yapı

```
Cloudflare → Tunnel (cloudflared) → nginx:80 → web (gunicorn):8000 → PostgreSQL
```

- Sunucu dışarıya port açmaz; trafik yalnızca Cloudflare Tunnel ile gelir.
- HTTPS, HSTS ve "Always Use HTTPS" Cloudflare'de.
- `main`'e her merge'de GitHub Actions testleri çalıştırır ve imajı
  `ghcr.io/serkankurd/paragliding_portal:latest` olarak GHCR'a gönderir.
  Sunucuya otomatik dağıtım yoktur; aşağıdaki komutlar elle çalıştırılır.

Sunucu klasörü: `/mnt/docker/paraglidingportal/`

| Dosya | Kaynak |
|-------|--------|
| `docker-compose.yml` | repodaki `deploy/docker-compose.yml` |
| `nginx.conf` | repodaki `nginx/default.conf` |
| `.env` | yalnızca sunucuda (repoya girmez) |

`app-network` dış ağdır (`docker network create app-network`); veritabanı da bu ağdadır.

## .env

| Değişken | Açıklama |
|----------|----------|
| `SECRET_KEY` | Zorunlu; yoksa uygulama açılmaz. `openssl rand -base64 48` |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `irtifa.tr,www.irtifa.tr,localhost,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | `https://www.irtifa.tr,https://irtifa.tr` |
| `ADMIN_URL` | Tahmin edilemeyen admin yolu (`/admin/` 404 döner) |
| `TUNNEL_TOKEN` | Cloudflare Tunnel token'ı |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL bağlantısı |
| `CESIUM_ION_TOKEN` | 3D sayfa için (Cesium panelinde alan adıyla kısıtlı olmalı) |

İsteğe bağlı: `SECURE_HSTS_SECONDS` (HSTS Cloudflare'de olduğu için `0`),
`GUNICORN_WORKERS` (3), `GUNICORN_TIMEOUT` (60).

## Komutlar

Hepsi sunucuda, `/mnt/docker/paraglidingportal/` içinde çalıştırılır.

**Yeni imaj (her merge sonrası):**
```bash
docker compose pull web && docker compose up -d web
```

**`nginx/default.conf` değiştiyse:**
```bash
sudo curl -fsSL https://raw.githubusercontent.com/SerkanKurd/Paragliding_Portal/main/nginx/default.conf -o nginx.conf
docker exec ypportal-nginx nginx -t && docker exec ypportal-nginx nginx -s reload
```

**`deploy/docker-compose.yml` değiştiyse:**
```bash
sudo cp docker-compose.yml docker-compose.yml.bak
sudo curl -fsSL https://raw.githubusercontent.com/SerkanKurd/Paragliding_Portal/main/deploy/docker-compose.yml -o docker-compose.yml
docker compose config -q && docker compose up -d
```

**`.env` değiştiyse:** `restart` yetmez, container yeniden oluşturulmalı.
```bash
docker compose up -d --force-recreate web
```

**Loglar:**
```bash
docker logs --tail 50 ypportal-web
```

## Notlar

- Statik dosyalar her açılışta `collectstatic` ile `static_volume`'a yazılır.
  Volume yeniden oluşturulursa önce `web`, sonra `nginx` başlatılmalı
  (volume sahipliği ilk bağlayan container'dan gelir).
- `nginx` sürümü `deploy/docker-compose.yml`'deki imajdan okunur; CI `nginx -t`
  kontrolünü aynı sürümle yapar.
