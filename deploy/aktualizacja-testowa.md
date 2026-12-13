# Automatyczna aktualizacja środowiska testowego

Push do `master` uruchamia [testy i publikację obrazu](../.github/workflows/test-deploy.yml). Obraz w GHCR ma tag commita oraz `test`. Timer na Rocky Linux sprawdza tag `test` co dwie minuty i porównuje identyfikator obrazu z obrazem działającego kontenera. Gdy wersja się zmieni, uruchamia migracje kontenerem z tej samej wersji i sprawdza odpowiedź HTTP 200 na ekranie logowania.

## Uruchomienie na Rocky Linux

1. Poczekaj na udaną publikację obrazu w GitHub Actions. Dla prywatnego pakietu zaloguj konto administracyjne Dockera na serwerze do `ghcr.io` przy użyciu tokenu GitHub z `read:packages` i dostępem do pakietu. Wprowadź token w interaktywnym `sudo docker login ghcr.io -u LOGIN_GITHUB`.
2. Skopiuj `compose.yaml` i wymienione niżej pliki z `deploy/` do istniejącego katalogu wdrożenia. Zachowaj istniejące pliki konfiguracji środowiska. Z katalogu wdrożenia zainstaluj usługę i timer.

   ```bash
   sudo install -m 0755 deploy/update_test.sh /usr/local/sbin/inspekcja-online-test-update
   sudo install -m 0644 deploy/inspekcja-online-test-update@.service deploy/inspekcja-online-test-update@.timer /etc/systemd/system/
   instance=$(systemd-escape --path "$(pwd -P)")
   sudo systemctl daemon-reload
   sudo systemctl start "inspekcja-online-test-update@$instance.service"
   sudo systemctl enable --now "inspekcja-online-test-update@$instance.timer"
   ```

3. Sprawdź wynik usługi i [ekran logowania przez HTTPS](https://insptst.cherrypro.pl/panel/). Weryfikuj działający obraz poleceniem `sudo docker compose --project-name inspekcja-online-test images web`.

   ```bash
   sudo systemctl list-timers 'inspekcja-online-test-update@*'
   sudo journalctl -u "inspekcja-online-test-update@$instance.service" -n 40 --no-pager
   ```

## Gdy aktualizacja się nie powiedzie

Błąd migracji zatrzymuje podmianę kontenera. Jeśli nowy kontener nie przejdzie sprawdzenia HTTP, skrypt przywraca poprzedni obraz z lokalnego tagu `inspekcja-online-test:rollback` i czeka na nowszy obraz. Migracje muszą pozostawać zgodne z poprzednią wersją aplikacji, ponieważ przywrócenie obrazu zachowuje aktualny schemat bazy. Przed zmianą schematu, która łamie tę zgodność, zatrzymaj timer i zaplanuj osobne wdrożenie oraz odtworzenie bazy w razie potrzeby.
