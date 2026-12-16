#!/usr/bin/env bash
set -euo pipefail

BOOTSTRAP="localhost:9092"
TOPICS="events.user:6 events.dlq:1"

for t in $TOPICS; do
  name="${t%%:*}"
  partitions="${t##*:}"
  echo "Creating $name ($partitions partitions)"
  docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
    --create --if-not-exists \
    --topic "$name" \
    --partitions "$partitions" \
    --replication-factor 1 \
    --bootstrap-server "$BOOTSTRAP"
done

docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
  --describe --bootstrap-server "$BOOTSTRAP"