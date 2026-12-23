#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Good batch -> events.user
curl -i --fail-with-body -X POST "http://127.0.0.1:8001/events" \
    -H "Content-Type: application/json" \
    -d @"${PWD}/tests/fixtures/good_events_trial.json" 

# Bad batch -> events.dlq
curl -i --fail-with-body -X POST "http://127.0.0.1:8001/events" \
    -H "Content-Type: application/json" \
    -d @"${PWD}/tests/fixtures/bad_events_trial.json" 


# Read from events.user
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server localhost:9092 \
    --topic events.user \
    --from-beginning \
    --formatter-property print.key=true \
    --formatter-property print.partition=true \
    --formatter-property print.headers=true \
    --formatter-property key.separator=" | " \
    --timeout-ms 15000

# Read from events.dlq
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server localhost:9092 \
    --topic events.dlq \
    --from-beginning \
    --formatter-property print.key=true \
    --formatter-property print.partition=true \
    --formatter-property print.headers=true \
    --formatter-property key.separator=" | " \
    --timeout-ms 15000