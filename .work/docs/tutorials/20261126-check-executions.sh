# just for security
# this is not an executable shell script
# this is a tutorial on checking results
exit 0

#1. Make sure the containers have the new key. Containers read .env.prd only when they're created, so recreate them:
cd /srv/system-news
dc() { docker compose --env-file .env.prd -f docker-compose.prd.yml "$@"; }
dc up -d --force-recreate api worker web
dc exec -T worker sh -c 'k="$AI_API_KEY"; echo "AI_ENABLED=$AI_ENABLED key=${k%"${k#????????}"}…${k#"${k%????}"}"'
Expect AI_ENABLED=false and the new key's first 8 and last 4 characters. It should match the key's name in the DeepSeek console.

#2. Start the network watch. It records every time this server looks up DeepSeek's address, from any container or process, and doesn't rely on the app:
nohup timeout 72h sh -c "tcpdump -n -l -tttt -i any 'port 53' 2>/dev/null | grep -i --line-buffered deepseek" > /root/deepseek-dns.log 2>&1 &
echo started at $(date -u +%FT%TZ)

#3. Check once or twice a day:
cd /srv/system-news; dc() { docker compose --env-file .env.prd -f docker-compose.prd.yml "$@"; }
wc -l /root/deepseek-dns.log; tail -5 /root/deepseek-dns.log                  # lookups of DeepSeek's address
dc logs --no-color --since 24h api worker 2>&1 | grep -c '"ai.call"'         # requests the app logged
dc exec -T postgres psql -U news -d news -c "select bucket, requests, tokens_prompt, cost_usd from ai_usage where bucket_kind='day' order by bucket desc limit 3;"
dc exec -T postgres psql -U news -d news -c "select max(started_at), count(*) from refresh_runs where started_at > now() - interval '24 hours';"
The last query confirms runs are still happening every 12 hours during the test.