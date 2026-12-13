# Automatyczna aktualizacja środowiska testowego

Push do `master` uruchamia [testy Django i budowę obrazu](../.github/workflows/test-deploy.yml). Co dwie minuty timer na Rocky Linux sprawdza wynik najnowszego uruchomienia. Jeśli workflow zakończył się sukcesem, serwer pobiera wskazany commit z publicznego repozytorium i buduje obraz oznaczony jego identyfikatorem. Następnie wykonuje migracje i sprawdza odpowiedź HTTP 200 na ekranie logowania.

## Uruchomienie na Rocky Linux

1. Sprawdź, czy serwer ma `python3`, `curl`, `tar` i Docker Compose oraz czy najnowsze uruchomienie workflow w GitHub Actions zakończyło się sukcesem. Serwer odczytuje wyniki publicznego repozytorium i pobiera archiwum kodu bez tokenu GitHub.
2. Prześlij `compose.yaml` i katalog `deploy/` na Rocky. Poniższe polecenia uruchom z przesłanego katalogu. Zmienna `existing` wskazuje dotychczasowe wdrożenie. Konfiguracja timera trafia do katalogu zapisywalnego przez administratora. Przy zmianie poświadczeń aplikacji zaktualizuj tam oba pliki środowiska.

   ```bash
   existing=/home/bartek/aplikacje/inspekcja-online-test
   target=/etc/inspekcja-online-test
   sudo install -d -m 0700 "$target"
   sudo install -m 0600 "$existing/.env.rocky" "$existing/.env.rocky-migrate" "$target/"
   sudo install -m 0644 compose.yaml "$target/compose.yaml"
   sudo install -m 0755 deploy/update_test.sh /usr/local/sbin/inspekcja-online-test-update
   sudo install -m 0644 deploy/inspekcja-online-test-update@.service deploy/inspekcja-online-test-update@.timer /etc/systemd/system/
   instance=$(systemd-escape --path "$target")
   sudo systemctl daemon-reload
   sudo systemctl start "inspekcja-online-test-update@$instance.service"
   sudo systemctl enable --now "inspekcja-online-test-update@$instance.timer"
   ```

3. Sprawdź wynik usługi i [ekran logowania przez HTTPS](https://insptst.cherrypro.pl/panel/). Weryfikuj działający obraz poleceniem `sudo docker compose --project-name inspekcja-online-test --project-directory /etc/inspekcja-online-test images web`.

   ```bash
   sudo systemctl list-timers 'inspekcja-online-test-update@*'
   sudo journalctl -u "inspekcja-online-test-update@$instance.service" -n 40 --no-pager
   ```

## Gdy aktualizacja się nie powiedzie

Błąd migracji zatrzymuje podmianę kontenera. Jeśli nowy kontener nie przejdzie sprawdzenia HTTP, skrypt przywraca poprzedni obraz z lokalnego tagu `inspekcja-online-test:rollback` i czeka na nowszy obraz. Migracje muszą pozostawać zgodne z poprzednią wersją aplikacji, ponieważ przywrócenie obrazu zachowuje aktualny schemat bazy. Przed zmianą schematu, która łamie tę zgodność, zatrzymaj timer i zaplanuj osobne wdrożenie oraz odtworzenie bazy w razie potrzeby.
