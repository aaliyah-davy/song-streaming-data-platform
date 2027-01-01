#!/usr/bin/env bash

set -e

cd "$(dirname "${BASH_SOURCE[0]}")/.."

for file in sql/silver/*.sql; do
    [ -e $file ] || continue
    echo "Running $file"
    docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U user -d streaming < $file
done

for file in sql/gold/*.sql; do
    [ -e $file ] || continue
    echo "Running $file"
    docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U user -d streaming < $file
done
