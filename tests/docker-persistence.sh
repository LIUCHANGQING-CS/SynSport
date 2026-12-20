#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scratch="$(mktemp -d)"
run_id="synsport-persistence-$(basename "$scratch" | tr '[:upper:]_.' '[:lower:]--')"
export SYNSPORT_DATA_VOLUME="$run_id"
export SYNSPORT_APP_ORIGIN=https://persistence.example.test
export SYNSPORT_TURNSTILE_HOSTNAME=persistence.example.test
export SYNSPORT_TURNSTILE_SITE_KEY=fixture-site
export SYNSPORT_TURNSTILE_SECRET_KEY=fixture-secret
export SYNSPORT_SESSION_SECRET="$(openssl rand -hex 32)"
export SYNSPORT_SMTP_HOST=smtp.example.test
export SYNSPORT_SMTP_FROM=synsport@example.test
export SYNSPORT_SMTP_USERNAME=fixture
export SYNSPORT_SMTP_PASSWORD=fixture
printf 'services:\n  synsport:\n    image: %s\n' "$run_id" > "$scratch/image.yaml"

compose() {
    local project="$1"
    shift
    docker compose --env-file /dev/null --project-name "$project" \
        -f compose.coolify.yaml -f "$scratch/image.yaml" "$@"
}

cleanup() {
    if [ "$test_volume_created" = 1 ]; then
        compose "$run_id-a" down || true
        compose "$run_id-b" down || true
        docker volume rm "$run_id" || true
        docker image rm "$run_id" || true
    fi
    rm -f "$scratch/image.yaml" "$scratch/before.sql" "$scratch/after.sql"
    rmdir "$scratch"
}
test_volume_created=0
trap cleanup EXIT
if docker volume inspect "$run_id" >/dev/null 2>&1; then
    echo "Unexpected existing test volume; refusing to use it." >&2
    exit 1
fi

compose "$run_id-a" build
if docker run --rm --entrypoint python "$run_id" -c 'from backend.app import initialize_database; initialize_database()'; then
    echo "Startup unexpectedly accepted an unmounted database directory." >&2
    exit 1
fi
docker volume create --label synsport.persistence-test=true "$run_id" >/dev/null
test_volume_created=1
compose "$run_id-a" run --rm --no-deps --user 0:0 synsport \
    install -d -m 0700 -o 10001 -g 10001 /app/data
if compose "$run_id-a" run --rm --no-deps synsport python -c 'from backend.app import initialize_database; initialize_database()'; then
    echo "Startup unexpectedly accepted an empty volume." >&2
    exit 1
fi
compose "$run_id-a" run --rm --no-deps synsport python -m backend.storage initialize
compose "$run_id-a" up -d --wait --wait-timeout 120
old_container="$(compose "$run_id-a" ps -q synsport)"
session="$(compose "$run_id-a" exec -T synsport python - seed < tests/persistence_fixture.py)"
compose "$run_id-a" exec -T synsport python - "$session" < tests/persistence_fixture.py > "$scratch/before.sql"

compose "$run_id-a" down
compose "$run_id-b" build --no-cache
compose "$run_id-b" up -d --force-recreate --wait --wait-timeout 120
new_container="$(compose "$run_id-b" ps -q synsport)"
test -n "$new_container"
test "$old_container" != "$new_container"
test "$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/app/data"}}{{.Name}}{{end}}{{end}}' "$new_container")" = "$SYNSPORT_DATA_VOLUME"
compose "$run_id-b" exec -T synsport python - "$session" < tests/persistence_fixture.py > "$scratch/after.sql"
cmp "$scratch/before.sql" "$scratch/after.sql"
echo "External volume preserved all rows and the existing session after rebuild and container replacement."
