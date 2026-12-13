#!/usr/bin/env bash
set -euo pipefail

repository=cherryprojectgh/inspekcja_online
workflow_api="https://api.github.com/repos/$repository/actions/workflows/test-deploy.yml/runs?branch=master&event=push&per_page=1"
rollback_image=inspekcja-online-test:rollback
rejected_file="${STATE_DIRECTORY:?Uruchom aktualizację przez usługę systemd}/rejected-revision"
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

revision=$(curl --fail --silent --show-error --max-time 20 \
    --header 'Accept: application/vnd.github+json' "$workflow_api" | python3 -c '
import json
import sys

runs = json.load(sys.stdin)["workflow_runs"]
if runs and runs[0]["conclusion"] == "success":
    print(runs[0]["head_sha"])
')
if [[ -z "$revision" ]]; then
    exit 0
fi
if [[ ! "$revision" =~ ^[0-9a-f]{40}$ ]]; then
    echo 'GitHub zwrócił nieprawidłowy identyfikator commita.' >&2
    exit 1
fi
if [[ -f "$rejected_file" && $(< "$rejected_file") == "$revision" ]]; then
    echo "Wdrożenie $revision zostało odrzucone. Oczekuję na nową wersję." >&2
    exit 1
fi

container=$("${compose[@]}" ps --all --quiet web)
if [[ -z "$container" ]]; then
    echo 'Brak dotychczasowego kontenera testowego. Uruchom najpierw istniejące wdrożenie.' >&2
    exit 1
fi
previous=$(docker container inspect --format '{{.Image}}' "$container")
current_revision=$(docker container inspect \
    --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$container")
if [[ "$current_revision" == "$revision" ]]; then
    exit 0
fi

candidate_image="inspekcja-online-test:$revision"
if ! docker image inspect "$candidate_image" >/dev/null 2>&1; then
    source=$(mktemp -d "$STATE_DIRECTORY/source.XXXXXXXX")
    trap 'rm -rf -- "$source"' EXIT
    curl --fail --silent --show-error --max-time 120 \
        "https://codeload.github.com/$repository/tar.gz/$revision" | \
        tar --extract --gzip --directory "$source" --strip-components=1 --no-same-owner --no-same-permissions
    docker build --label "org.opencontainers.image.revision=$revision" --tag "$candidate_image" "$source"
fi

docker image tag "$previous" "$rollback_image"
export INSPECTION_IMAGE="$candidate_image"
if ! "${compose[@]}" run --rm --no-deps --pull never migrate; then
    echo 'Migracja nie powiodła się. Kontener web nie został podmieniony.' >&2
    exit 1
fi

if "${compose[@]}" up --detach --no-build --pull never web && wait_for_login; then
    echo "Zaktualizowano środowisko testowe do commita $revision."
    exit 0
fi

echo 'Nowa wersja nie przeszła sprawdzenia. Przywracam poprzedni obraz.' >&2
export INSPECTION_IMAGE="$rollback_image"
if ! "${compose[@]}" up --detach --no-build --pull never web || ! wait_for_login; then
    echo 'Poprzedni obraz również nie przeszedł sprawdzenia.' >&2
fi
printf '%s\n' "$revision" > "$rejected_file"
exit 1
