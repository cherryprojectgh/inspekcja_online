# Inspekcja online

Aplikacja ma prowadzić osobę wykonującą oględziny ubezpieczeniowe przez osiem zdjęć pojazdu w przeglądarce telefonu. Pierwsza działająca wersja ma obsługiwać przygotowane fikcyjne sprawy i pozwolić wznowić przerwane oględziny.

Klikalny [prototyp](index.html) pokazuje ścieżkę klienta. Otwórz plik w przeglądarce, by przejść demonstrację. Działające MVP można uruchomić [lokalnie](#lokalna-demonstracja-panelu-pracownika).

Prototyp jest dostosowany do telefonów i tabletów: jedna kolumna do 720 px, sterowanie dotykowe i stale dostępne akcje zdjęcia przy dolnej krawędzi. Na większym ekranie zachowuje układ tabletowy. Weryfikację układu opisano w [planie](docs/plan.md#sprawdzenie-układu-prototypu--19-listopada-2026).

Zakres ustalono w [specyfikacji MVP](docs/specyfikacja.md). Uwagi uczestników i plan ponownego testu są we [wnioskach z testów](docs/wnioski-z-testow.md).

Brief i specyfikacja demonstracji są w [docs/prototyp](docs/prototyp/). Kod Django jest w `panel/`, pliki pomocnicze wdrożenia w `deploy/`, a źródło samodzielnej próby aparatu w `workers/`. Katalog `staticfiles/` tworzy polecenie `python manage.py collectstatic` z zasobów Django.

Środowisko testowe działa na Rocky Linux. Django łączy się bezpośrednio z wydzieloną bazą PostgreSQL na tym samym serwerze, która przechowuje fikcyjne sprawy i zdjęcia. Aplikacja jest dostępna przez Cloudflare Tunnel. Użycie rzeczywistych spraw wymaga osobnej decyzji właściciela. [Panel testowy](https://insptst.cherrypro.pl/panel/)

## Stan funkcji

| Funkcja | Stan |
| --- | --- |
| [F00 · Fundament i środowisko testowe](docs/funkcje/F00-fundament.md) | Wdrożono Django i PostgreSQL na Rocky Linux oraz HTTPS przez Cloudflare Tunnel. Do odbioru pozostają konto testowe, zapis i odczyt zdjęcia oraz próby na telefonach. |
| [F01 · Link i regulamin](docs/funkcje/F01-link-i-regulamin.md) | Działa lokalnie. Ważny link daje dostęp do przypisanej sprawy z zapisem akceptacji regulaminu. Panel pokazuje ważny link w szczegółach nowych spraw oraz w przygotowanej sprawie DEMO-01. |
| [F02 · Aparat i podgląd ujęcia](docs/funkcje/F02-aparat-i-podglad.md) | Działa lokalnie. Oczekuje na odbiór aparatu na iPhonie i Samsungu. |
| [F03 · Zapis, wznowienie i poprawa zdjęć](docs/funkcje/F03-zapis-i-wznowienie.md) | Działa lokalnie w SQLite. Środowisko PostgreSQL jest dostępne przez HTTPS i oczekuje na próbę zapisu, wznowienia oraz odczytu zdjęć w dwóch sprawach. |
| [F04 · Zakończenie i odbiór ścieżki](docs/funkcje/F04-zakonczenie.md) | Zakończenie działa lokalnie. Oczekuje na odbiór całej ścieżki na obu telefonach. |

Kolejność budowy i harmonogram opisuje [plan techniczny](docs/plan.md). Odbiór aparatu i całej ścieżki wymaga próby przez HTTPS na iPhonie z Safari oraz Samsungu z Chrome.

## Lokalna demonstracja panelu pracownika

Ekran logowania pracownika łączy białą kartę formularza z ilustracją pojazdu, telefonu i dokumentu na lawendowo-różowym tle. Na telefonie widoczne są logo, formularz, pomoc w razie problemów z dostępem i oznaczenie środowiska testowego.

Lawendowo-różowy gradient z logowania jest wspólnym tłem panelu pracownika i ścieżki inspekcji klienta.

Szczegóły inspekcji pokazują zapisane zdjęcia klienta w kolejności ujęć. Kliknięcie zdjęcia otwiera je w pełnym rozmiarze. Odczyt galerii wymaga zalogowanego konta pracownika.

Przycisk „Usuń inspekcję” w szczegółach sprawy prowadzi do osobnego ekranu potwierdzenia. Potwierdzenie trwale usuwa sprawę, jej zdjęcia i rejestr zapisów. Link klienta wygasa w chwili usunięcia sprawy.

Lista inspekcji zaczyna się od wyszukiwarki. Licznik wyświetlanych spraw jest po prawej stronie filtrów statusu.

Na telefonie każdy wpis pokazuje datę utworzenia oraz termin ważności lub datę wykonania obok siebie, pod danymi sprawy, bez przewijania w bok.

W filtrze rodzaju daty białe pole przesuwa się między „Utworzenie” i „Zamknięcie”. Przy systemowej preferencji ograniczenia ruchu wybór zmienia się bez przesuwania.

Biała karta nagłówka panelu pokazuje logo „Inspekcja online” ze znakiem w polu 48 px na szerokim ekranie i 40 px na wąskim. Ikona karty przeglądarki pokazuje ten sam znak na białym tle.

Nagłówek pokazuje login po etykiecie „Zalogowany:”. Administrator widzi obok przycisku „Wyloguj się” odnośnik „Użytkownicy” do panelu administracyjnego Django.

W sekcji „Użytkownicy” wybierz „Dodaj użytkownika”, wpisz login i hasło, zostaw zaznaczoną opcję „Dostęp do panelu pracownika” i zapisz konto. Dostęp do zarządzania kontami mają aktywni administratorzy Django.

Panel pokazuje cztery statusy: „Nowa”, „W trakcie”, „Link wygasł” i „Wykonana”. Migracja Django przypisuje status „Wykonana” także wcześniej zakończonym inspekcjom.

Na liście inspekcji i w szczegółach sprawy etykieta „Wykonana” ma jasnozielone tło, a „Link wygasł” ma jasnoczerwone tło. Przykładowe sprawy wygasają zgodnie z zapisanym terminem. Polecenie `seed_panel` dodaje brakujące sprawy demonstracyjne i uzupełnia link w ważnej, nierozpoczętej sprawie DEMO-01 bez wydanego adresu. Ponowne uruchomienie zachowuje wydany link i termin ważności.

Panel ma logowanie Django, listę fikcyjnych inspekcji, szczegóły sprawy, wyszukiwarkę, filtry, statystyki i formularz dodawania rekordów do lokalnej bazy SQLite. Ekran potwierdzenia udostępnia przycisk „Kopiuj link”. Po ponownym wejściu w szczegóły nowo utworzonej sprawy możesz skopiować lub otworzyć ten sam ważny link. Wcześniejsze sprawy zachowują wydane linki, a w podglądzie tych spraw link jest niedostępny, jeśli baza ma tylko skrót. W lokalnym panelu domyślny termin to pięć dni, a operator może wybrać siedem lub czternaście dni.

Przy tworzeniu inspekcji panel sprawdza limity numeru polisy (40 znaków) i rejestracji (20 znaków) po zamianie na wielkie litery. Jeśli wartość przekracza limit, panel pokazuje błąd przy polu i pozwala poprawić formularz przed utworzeniem sprawy.

Karta „Inspekcje w liczbach” mieści liczniki i oba wykresy w krótszym układzie nad formularzem na szerokim ekranie.

Uruchom w PowerShellu w katalogu projektu:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py seed_panel
.\.venv\Scripts\python manage.py createsuperuser
.\.venv\Scripts\python manage.py runserver
```

Otwórz [panel pracownika](http://127.0.0.1:8000/panel/) i zaloguj się utworzonym kontem. Lokalna baza i hasło konta pozostają na komputerze. Przed tworzeniem spraw ustaw stały `DJANGO_SECRET_KEY` w zmiennej środowiskowej, aby zachować sesję i móc wyświetlać wydane linki w szczegółach po restarcie serwera.

### Lokalna ścieżka klienta

Otwórz skopiowany link w przeglądarce na komputerze z uruchomionym Django. Po akceptacji regulaminu zrób i zatwierdź osiem ujęć. Możesz otworzyć link ponownie w trakcie pracy i wrócić do pierwszego brakującego ujęcia. Z podsumowania wybierz zdjęcie do poprawy albo zakończ inspekcję. Używaj fikcyjnych spraw i rekwizytów. Do próby na telefonie potrzebne jest dostępne środowisko HTTPS.

Lokalne zdjęcia są częścią prywatnej bazy `panel-demo.sqlite3`. Traktuj jej kopie jak dane inspekcji i trzymaj je poza repozytorium. Sprawę testową możesz posprzątać przez ekran usunięcia w panelu. W razie błędu operacja jest wycofywana i można ją ponowić.

Testy panelu i ścieżki klienta uruchom poleceniem `python manage.py test panel` w aktywnym środowisku projektu.

## Uruchomienie Django na Rocky Linux

Skopiuj pliki wdrożeniowe do osobnego katalogu na Rocky Linux i uruchom poniższe polecenia z tego katalogu. Skrypt wymaga administratora Dockera oraz istniejącego projektu PostgreSQL w `/opt/postgresql-platform` z siecią `project-databases`.

```bash
sudo python3 deploy/bootstrap.py
sudo docker compose --project-name inspekcja-online-test exec web python manage.py createsuperuser
curl --fail -H 'Host: insptst.cherrypro.pl' -H 'X-Forwarded-Proto: https' http://127.0.0.1:8090/panel/logowanie/ -o /dev/null
```

Skrypt buduje obraz, zakłada bazę `inspekcja_online_test` i osobne role do migracji i pracy aplikacji, wykonuje migracje, dodaje fikcyjne dane i uruchamia Django na `127.0.0.1:8090`. Zapisuje poświadczenia w plikach `.env.rocky` i `.env.rocky-migrate` z uprawnieniami `0600`. W razie przerwania użyj tego samego katalogu do ponowienia.

Po sprawdzeniu usługi lokalnej dodaj do istniejącego tunelu trasę z `insptst.cherrypro.pl` na `http://127.0.0.1:8090`. Łącze z Cloudflare do aplikacji kończy się na lokalnym porcie HTTP. Aplikacja używa otrzymanego od Cloudflare `X-Forwarded-Proto` do obsługi przekierowań i adresów HTTPS. Sprawdź logowanie, dostęp do stylów, zapis zdjęcia, odmowę odczytu zdjęcia innej sprawy i brak cache dla danych spraw. [Karta F00](docs/funkcje/F00-fundament.md) · [Plan wdrożenia](docs/plan.md#wdrożenie-testowe-na-rocky-linux--1-grudnia-2026)

Na Rocky Linux działa [automatyczne wdrażanie](deploy/aktualizacja-testowa.md). Timer co dwie minuty sprawdza wynik GitHub Actions i wdraża commit z `master`, który przeszedł testy Django oraz budowę obrazu. Wynik pierwszego wdrożenia opisuje [plan](docs/plan.md#automatyczne-wdrażanie-środowiska-testowego).

Linki do prób klienta utwórz w panelu. Po testach usuń fikcyjne sprawy przez panel. Usunięcie obejmuje zdjęcia i rejestr zapisów. Jeśli pojawi się błąd, sprawdź stan sprawy przed ponowieniem. Kopie bazy podlegają retencji kopii zapasowych.

### Próba aparatu przez HTTPS

Otwórz [ekran próby](https://inspekcja-proba-aparatu.cherry-project-si.workers.dev/) na iPhonie w Safari i na Samsungu w Chrome. Użyj rekwizytu. Sprawdź odmowę i ponowienie zgody, podgląd, ostrość i orientację zdjęcia, wyłączenie aparatu po przełączeniu karty oraz ponowne otwarcie. Zanotuj model telefonu oraz wersje systemu i przeglądarki. Ekran wyświetla zdjęcie w pamięci karty przeglądarki.

Użytkownik potwierdził działanie ekranu próby. Do zapisania pozostały modele telefonów i wersje systemów oraz przeglądarek. Pełną aplikację odbierzemy na obu telefonach pod adresem środowiska na Rocky Linux.
