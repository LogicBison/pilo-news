# just for security
# this is not an executable shell script
# this is a tutorial on checking results
exit 0

cd /srv/system-news

dc() { docker compose --env-file .env.prd -f docker-compose.prd.yml "$@"; }

dc exec -T worker python -c "
import asyncio
from datetime import timedelta, timezone
from news_api.articles.application import queue as q
from news_api.platform import overrides
from news_api.platform.settings import get_settings
CST = timezone(timedelta(hours=-6))
async def main():
    s = get_settings(); now = q.utcnow()
    per_tick = await overrides.effective_int('ai_desks_per_tick', int(s.ai_desks_per_tick))
    window = await overrides.effective_int('ai_rotation_minutes', int(s.ai_rotation_minutes))
    print(f'now {now:%Y-%m-%d %H:%M} UTC | {per_tick} desks may start per {window} min when several are due')
    rows = []
    for c in await q.list_channels(enabled_only=True):
        iv = c.effective_fetch_interval(s.refresh_interval_minutes)
        prev = await q.last_run(c.id, trigger='schedule')
        if not c.auto_fetch_enabled:
            rows.append((now, c.slug, 'auto-fetch OFF', '')); continue
        if not prev:
            rows.append((now, c.slug, 'never run', 'due now')); continue
        due = prev['started_at'] + timedelta(minutes=iv, seconds=q._stagger(c.slug))
        state = 'DUE (waiting for rotation)' if due <= now else f'in {int((due-now).total_seconds()//60)} min'
        rows.append((due, c.slug, f\"last {prev['started_at']:%m-%d %H:%M} UTC ({prev['status']})\", state))
    for due, slug, last, state in sorted(rows):
        print(f'{slug:28} next {due:%m-%d %H:%M} UTC / {due.astimezone(CST):%H:%M} CST  {state:28} {last}')
asyncio.run(main())
"

# -------------------------------

: <<'EOF'
retail                       next 11-26 10:26 UTC / 04:26 CST  in 45 min                    last 11-25 22:16 UTC (ok)
health-medicine              next 11-26 13:01 UTC / 07:01 CST  in 200 min                   last 11-26 00:54 UTC (ok)
stem-cell                    next 11-26 16:48 UTC / 10:48 CST  in 427 min                   last 11-26 04:48 UTC (ok)
behavioral-health            next 11-26 16:58 UTC / 10:58 CST  in 436 min                   last 11-26 04:57 UTC (ok)
energy                       next 11-26 17:18 UTC / 11:18 CST  in 457 min                   last 11-26 05:17 UTC (ok)
logistics                    next 11-26 17:58 UTC / 11:58 CST  in 497 min                   last 11-26 05:56 UTC (ok)
manufacturing                next 11-26 18:16 UTC / 12:16 CST  in 514 min                   last 11-26 06:13 UTC (ok)
cybersecurity                next 11-26 19:10 UTC / 13:10 CST  in 569 min                   last 11-26 07:06 UTC (ok)
financial                    next 11-26 19:15 UTC / 13:15 CST  in 574 min                   last 11-26 07:11 UTC (ok)
education                    next 11-26 19:47 UTC / 13:47 CST  in 605 min                   last 11-26 07:42 UTC (ok)
legal                        next 11-26 20:44 UTC / 14:44 CST  in 663 min                   last 11-26 08:37 UTC (ok)
digital-technology           next 11-26 21:38 UTC / 15:38 CST  in 717 min                   last 11-26 09:30 UTC (ok)
EOF

echo "ignore this line"