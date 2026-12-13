#!/usr/bin/env bash
set -euo pipefail

repository=ghcr.io/cherryprojectgh/inspekcja-online-test
channel="$repository:test"
rollback_image=inspekcja-online-test:rollback
rejected_file="${STATE_DIRECTORY:?Uruchom aktualizację przez usługę systemd}/rejected-image"
compose=(docker compose --project-name inspekcja-online-test)

wait_for_login() {
    local status
    for attempt in {1..15}; do
        if status=$(curl --silent --max-time 2 --output /dev/null --write-out '%{http_code}' \
            --header 'Host: insptst.cherrypro.pl' --header 'X-Forwarded-Proto: https' \
            http://127.0.0.1:8090/panel/logowanie/) && [[ "$status" == 200 ]]; then
            return 0
        fi
        sleep 2
    done
    return 1
}

docker pull --quiet "$channel"
candidate=$(docker image inspect --format '{{.Id}}' "$channel")
if [[ -f "$rejected_file" && $(< "$rejected_file") == "$candidate" ]]; then
    echo "Obraz $candidate został odrzucony. Oczekuję na nową wersję." >&2
    exit 1
fi
container=$("${compose[@]}" ps --all --quiet web)
if [[ -z "$container" ]]; then
    echo 'Brak dotychczasowego kontenera testowego. Uruchom najpierw istniejące wdrożenie.' >&2
    exit 1
fi
previous=$(docker container inspect --format '{{.Image}}' "$container")
if [[ "$candidate" == "$previous" ]]; then
    exit 0
fi

docker image tag "$previous" "$rollback_image"
export INSPECTION_IMAGE="$channel"
if ! "${compose[@]}" run --rm --no-deps --pull never migrate; then
    echo 'Migracja nie powiodła się. Kontener web nie został podmieniony.' >&2
    exit 1
fi

if "${compose[@]}" up --detach --no-build --pull never web && wait_for_login; then
    echo "Zaktualizowano środowisko testowe do obrazu $candidate."
    exit 0
fi

echo 'Nowa wersja nie przeszła sprawdzenia. Przywracam poprzedni obraz.' >&2
export INSPECTION_IMAGE="$rollback_image"
if ! "${compose[@]}" up --detach --no-build --pull never web || ! wait_for_login; then
    echo 'Poprzedni obraz również nie przeszedł sprawdzenia.' >&2
fi
printf '%s\n' "$candidate" > "$rejected_file"
exit 1
