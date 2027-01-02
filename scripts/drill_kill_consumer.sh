#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose stop simulator consumer

docker compose exec -T postgres psql \
    -U user \
    -d streaming \
    -c "TRUNCATE TABLE raw.user_events, raw.user_duplicates;"
echo "Emptied raw.user_events and raw.user_duplicates"

rm -f "logs/sent_events.csv"
echo "Deleted logs"

docker compose exec -T kafka /opt/kafka/bin/kafka-consumer-groups.sh \
    --bootstrap-server localhost:9092 --group user-events-loader \
    --topic events.user --reset-offsets --to-latest --execute
echo "Moved offset to latest"

docker compose up -d consumer
docker compose run -T --rm simulator -m mixed -d 0.05 < /dev/null > logs/drill_simulator.log 2>&1 &
SIM_PID=$!
echo "Docker Compose Simulator PID: $SIM_PID"

echo "Sleeping for 60 seconds"
sleep 60
echo "Done sleeping"

docker compose kill consumer
echo "Killed consumer"

echo "Sleeping for 30 seconds"
sleep 30
echo "Done sleeping"

docker compose up -d consumer

echo "Re-started comsumer, waiting on simulator"
EXIT_CODE=0
wait "$SIM_PID" || EXIT_CODE=$?
echo "Simulator done with exit code: $EXIT_CODE"

while true; do
    TOTAL_LAG=$(docker compose exec -T kafka /opt/kafka/bin/kafka-consumer-groups.sh \
        --bootstrap-server localhost:9092 \
        --group user-events-loader --describe 2>/dev/null | awk 'NR>1 && $6 ~ /^[0-9]+$/ { sum += $6 } END { print sum+0 }')
    
    if [ "$TOTAL_LAG" -eq 0 ]; then
        echo "All offsets are 0. Done!"
        break
    fi

    sleep 10

done

echo "Checking difference in event_ids in logs vs raw.user_events"
docker compose exec -T postgres psql -U user -d streaming -At \
    -c "SELECT event_id FROM raw.user_events" | sort > /tmp/db_ids.txt
grep -v ',malformed,' logs/sent_events.csv | tail -n +2 | cut -d, -f1 | sort -u > /tmp/log_ids.txt
comm -3 /tmp/db_ids.txt /tmp/log_ids.txt > /tmp/lost_ids.txt

LINE_COUNT=$(wc -l < /tmp/lost_ids.txt | tr -d ' ')

DUPLICATES_COUNT=$(docker compose exec -T postgres psql -U user -d streaming -At \
    -c "SELECT COUNT(*) FROM raw.user_duplicates")

total=$(grep -v ',malformed,' logs/sent_events.csv | tail -n +2 | wc -l)
unique=$(grep -v ',malformed,' logs/sent_events.csv | tail -n +2 | cut -d, -f1 | sort -u | wc -l)
LOG_DUPLICATES_COUNT=$((total - unique))

if [[ "$LINE_COUNT" -eq 0 && "$DUPLICATES_COUNT" -eq "$LOG_DUPLICATES_COUNT" ]]; then
    echo "PASS"
    exit 0
else
    echo "FAIL"
    echo "$LINE_COUNT lines difference"
    echo "Unique event_ids in raw.user_events: $(wc -l < /tmp/db_ids.txt | tr -d ' ')"
    echo "Unique non-malformed event_ids in logs: $(wc -l < /tmp/log_ids.txt | tr -d ' ')"
    echo "Postgres duplicates count: $DUPLICATES_COUNT"
    echo "Logs duplicate count: $LOG_DUPLICATES_COUNT"
    exit 1
fi

