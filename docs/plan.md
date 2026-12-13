# Plan techniczny MVP — Inspekcja online

Plan z 22 listopada 2026, środowisko zaktualizowane 1 grudnia 2026. Zakres i kryteria odbioru określa [specyfikacja MVP](specyfikacja.md).

## Harmonogram

| Tydzień | Czas | Zadania | Wynik |
| --- | --- | --- | --- |
| 1 | 8–9 h | F00 (4 h), F01 (4 h), do 1 h rezerwy | Próba aparatu przez HTTPS na iPhonie i Samsungu, działający link do fikcyjnej sprawy i zapis akceptacji. |
| 2 | 8–9 h | F02 (3 h), F03 (5–6 h) | Zdjęcia z aparatu bez galerii, potwierdzony zapis, wznowienie od 3/8 i podmiana jednego ujęcia. |
| 3 | 8–9 h | F04 (3 h), odbiór i poprawki (5–6 h) | Zakończenie sprawy, potwierdzenie, weryfikacja granic dostępu i pełny odbiór na obu telefonach. |

Szacunek 24–27 godzin zakłada pięć godzinnych wieczorów i 3–4 godziny łącznie w każdy weekend. Jeśli próba aparatu nie przejdzie, najpierw ustal przyczynę na konkretnym urządzeniu. Nie zastępuj aparatu wyborem pliku. W razie opóźnienia ogranicz dopracowywanie wyglądu, zachowując instrukcje, dostępność przycisku i obowiązkowe kryteria.

## Aplikacja i środowisko

- Uruchomić Django jako osobną usługę Docker Compose ze standardowym Pythonem na istniejącym serwerze Rocky Linux. Udostępnić interfejs i API przez Cloudflare Tunnel pod adresem HTTPS `insptst.cherrypro.pl`. Interfejs korzysta z szablonów Django, CSS i JavaScriptu do obsługi aparatu według [prototypu](../index.html) i [DESIGN.md](../DESIGN.md).
- Utworzyć osobną bazę testową w PostgreSQL działającym na tym samym serwerze. Django łączy się bezpośrednio przez prywatną sieć serwera. Użyć roli aplikacyjnej z uprawnieniami do operacji MVP i osobnej roli do migracji. Dostęp do bazy ograniczyć do serwera.
- Zapisywać JPEG jako dane binarne w bazie testowej. Django sprawdza uprawnienia przy odczycie oraz zwraca obrazy i dane sprawy z `Cache-Control: no-store`. Przy limicie 4 MiB na ujęcie komplet zawiera do 32 MiB danych JPEG. Przed odbiorem sprawdzić miejsce na dysku, objęcie bazy kopiami zapasowymi i przesłanie największego dozwolonego zdjęcia przez HTTPS.

## F00 — fundament i szybka próba aparatu

1. Wystawić przez HTTPS sam ekran próby na odrębnym testowym Workerze. Pobrać obraz z tylnej kamery przez `getUserMedia`, bez mikrofonu. Wykonać klatkę z obrazu wideo i pokazać ją jako podgląd. Zwolnić strumień po wyjściu z kroku lub schowaniu strony. [Specyfikacja Media Capture and Streams](https://www.w3.org/TR/mediacapture-streams/)
2. Na fizycznych telefonach zanotować model, wersję systemu i przeglądarki. Sprawdzić start z przycisku, negację i ponowienie zgody, orientację zdjęcia, ponowne otwarcie aparatu po powrocie oraz czytelność zbliżeń VIN-u i testowego dokumentu. Przy niepowodzeniu ustalić, czy problem dotyczy uprawnień, konkretnej przeglądarki czy rozdzielczości.
3. Utworzyć schemat PostgreSQL za pomocą migracji Django. Zacząć od dwóch fikcyjnych spraw i opcji przygotowania wygasłego terminu. Przygotować instrukcję lokalnego uruchomienia, wzór konfiguracji bez wartości sekretów i jedno polecenie do testów. Próbę aparatu można wykonać przed konfiguracją bazy.
4. Przygotować w Rocky Linux usługę Django z serwerem WSGI, obsługą plików statycznych i ustawieniami HTTPS. Sprawdzić stan tunelu i dodać trasę do usługi testowej. Po wdrożeniu zweryfikować logowanie pracownika, transakcje, zapis i odczyt fikcyjnej sprawy i zdjęcia w PostgreSQL oraz odmowę odczytu zdjęcia bez właściwych uprawnień.

Ekran logowania pracownika ma białą kartę formularza po lewej i ilustrację zdalnej inspekcji po prawej. Na telefonie układ pokazuje kartę logowania, z pomocą pod formularzem i oznaczeniem środowiska testowego w stopce.

Wspólny arkusz stylów stosuje lawendowo-różowy gradient z logowania na podstronach panelu pracownika i ścieżki klienta.

## F01 — link, termin i regulamin

Użyć losowego tokenu linku wygenerowanego kryptograficznie. Token umieścić we fragmencie adresu po znaku `#`, a jego skrót zapisać przy sprawie. Kod aplikacji przesyła token w nagłówku autoryzacji do własnego API, nie w ścieżce ani parametrach żądania. Link pozostaje użyteczny po ponownym otwarciu. Nie logować nagłówków żądania, treści zdjęć, pełnych linków ani sekretów. Dla stron inspekcji ustawić `Referrer-Policy: no-referrer`.

Django sprawdza token przy każdej operacji. Terminy zapisać w UTC, a wyświetlać w polskiej strefie czasowej. Odczyt i zapis są odrzucane, kiedy czas na serwerze osiągnie termin. Regulamin testowy ma stałą wersję. Zapisać chwilę akceptacji i wersję tekstu, ponowienie zachowuje wynik pierwszego zapisu. Przy błędzie aplikacja pozwala ponowić próbę.

Lokalny panel wydaje link po utworzeniu sprawy. Zalogowany pracownik może skopiować i otworzyć ten sam ważny link w szczegółach sprawy. Ponowienie tego samego formularza zwraca tę samą sprawę i link. Baza przechowuje skrót tokenu, losowe dane do odtworzenia tokenu przy użyciu `DJANGO_SECRET_KEY` oraz datę i wersję akceptacji regulaminu. Migracja zachowuje działanie wcześniej wydanych linków. Jeśli starszy rekord zawiera tylko skrót tokenu, podgląd pokazuje komunikat o niedostępności linku. Odczyt i zapis przez API wymagają ważnego tokenu przypisanego do tej sprawy. W lokalnym panelu dostępne są terminy 5, 7 i 14 dni. [Specyfikacja MVP](specyfikacja.md#6-model-danych) wymaga pięciu dni w scenariuszu odbioru.

## F02 — zdjęcie i podgląd

Przenieść sprawdzony mechanizm aparatu do E2. Pokazać instrukcję, przykład kadru i przycisk widoczny bez przewijania. Przyjąć JPEG do 4 MiB i początkowo do 2048 pikseli na dłuższym boku. Zweryfikować ostrość licznika, VIN-u i dokumentu na próbie z obu telefonów. Gdy zapis nie powiedzie się, pozostawić podgląd gotowy do ponowienia. Gdy użytkownik zamknie stronę przed zatwierdzeniem, będzie mógł wykonać ujęcie ponownie.

Obsłużyć odmowę uprawnienia, brak kamery, anulowanie powtórzenia i powrót do kroku. Interfejs ma wyłącznie podgląd obrazu z aparatu i wykonanie zdjęcia. Kryterium dotyczy normalnego korzystania z aplikacji w testowanej przeglądarce.

## F03 — zapis, odczyt, powrót i podmiana

- Baza trzyma rekord sprawy i jedno aktywne zdjęcie na parę sprawa–ujęcie. Ograniczenie unikalności egzekwuje tę regułę. Każda próba zapisu ma własny identyfikator operacji, którego przeglądarka używa ponownie, gdy odpowiedź zaginie. Django przyjmuje zdjęcia pojedynczo i sprawdza format JPEG oraz limit 4 MiB.
- W transakcji PostgreSQL zablokować rekord sprawy, ponownie sprawdzić termin, akceptację i stan, zapisać nowe zdjęcie oraz wynik operacji. Przy niejasnym wyniku zapisu najpierw odczytać stan operacji. Ponowienie zakończonej operacji oddaje jej wynik bez ponownej zmiany zdjęcia. Operacje podmiany tego samego ujęcia rozstrzyga kolejność skutecznych zapisów w bazie.
- Licznik i ekran wznowienia wynikają z zapisanych ujęć. Wygasły link blokuje kolejne odczyty nawet w otwartej karcie. Po odmowie wyczyścić ekran sprawy i zwolnić lokalne podglądy. Ujęcia pobrane wcześniej mogły już zostać zobaczone.
- Nieudana podmiana zachowuje poprzednie zdjęcie dzięki transakcji. Po zakończeniu testów opiekun usuwa fikcyjne sprawy wraz ze zdjęciami i rejestrem operacji przez panel. Po błędzie sprawdza stan sprawy przed ponowieniem usunięcia. Kopie bazy podlegają retencji kopii zapasowych.

## F04 — zakończenie i odbiór

Zakończenie wykonać w transakcji wykorzystującej tę samą blokadę sprawy co zapisy zdjęć. Sprawdzić ważność, akceptację i komplet ośmiu różnych typów ujęć. Potwierdzone zakończenie jest powtarzalne dla ważnego linku. Po zakończeniu aplikacja udostępnia potwierdzenie, a zapis zdjęć i ich odczyt przez interfejs klienta są wyłączone.

Testy automatyczne mają objąć dwie niezależne sprawy, upływ terminu przy otwartej sesji, odrzucenie zapisu bez akceptacji, przerwany zapis, ponowienie po utracie odpowiedzi, nieudaną podmianę oraz wyścig zapisu z zakończeniem. Użyć kontrolowanego zegara, żeby sprawdzić ostatnią chwilę ważności i sam moment wygaśnięcia bez czekania pięciu dni. Przy wdrożonej próbie sprawdzić ograniczenie dostępu do bazy, odmowę odczytu zdjęć bez uprawnień, brak cache dla danych spraw i zawartość logów.

Na każdym telefonie przejść F04-KA4 od przygotowanego linku do potwierdzenia po ponownym otwarciu. Wynik zapisać z datą oraz wersjami urządzeń i przeglądarek. Powtórzyć obserwacje dotyczące VIN-u i przycisku według [notatek z testów](wnioski-z-testow.md). Odbiór wymaga przejścia obu ścieżek i potwierdzenia niezmienników N1–N5.

## Stan i następny krok

### Porządki w repozytorium — 5 grudnia 2026

Przeniesiono brief i specyfikację demonstracji do [docs/prototyp](prototyp/). Dokumentacja wskazuje jeden prototyp w [index.html](../index.html). Po zmianach przeszło 12 lokalnych testów Django. F00 nadal czeka na odbiór środowiska testowego, F01–F04 na odbiór ścieżki klienta zgodnie z kartami.

### Sprawdzenie układu prototypu — 19 listopada 2026

Plik prototypu przemianowano na `index.html` i zaktualizowano odwołania w dokumentacji. Serwer statyczny może udostępniać go jako stronę główną.

Gotowe w `index.html`: układ mobilny i tabletowy do 720 px szerokości, bez bocznej kolumny; tekst podstawowy 16 px; dolny pasek akcji zdjęcia z uwzględnieniem bezpiecznego obszaru ekranu i zapasem przewijania zależnym od wysokości paska. Większy ekran zachowuje układ tabletowy. Wytyczne zaktualizowano w [DESIGN.md](../DESIGN.md).

Sprawdzono w Chromium przez agent-browser rozmiary 320×568, 390×844, 600×960, 768×1024, 1024×768, 844×390 i 1440×900. Na każdym rozmiarze przeszła ścieżka: akceptacja regulaminu, osiem ujęć demonstracyjnych z podglądem i zatwierdzeniem, galeria, powrót do poprawy VIN-u, zakończenie i dialog pomocy. Brak poziomego przepełnienia; wszystkie akcje zdjęcia mieszczą się w ekranie i mają co najmniej 44 px wysokości. Sprawdzono wizualnie ekran zdjęcia i galerię. To weryfikacja układu w emulowanych rozmiarach, bez testu aparatu i fizycznych urządzeń. F02-KA1–KA4 nadal wymagają odbioru na wskazanych telefonach; zmiana prototypu nie kończy implementacji F02.

### Historia prób z Python Workers i Supabase — 22 listopada do 1 grudnia 2026

Pierwotna decyzja zakładała Django na Cloudflare Python Workers, Hyperdrive z wyłączonym cache zapytań oraz Supabase do bazy i magazynu zdjęć.

29 listopada 2026. Potwierdzono w Supabase, że magazyn testowy `inspection-photos` jest prywatny, przyjmuje `image/jpeg` i ma limit 4 MiB na plik.

Django obsługuje konfigurację PostgreSQL przez zmienne środowiskowe i zapis nowych zdjęć przez API prywatnego magazynu. Migracja dodaje odwołanie do obiektu i zachowuje zdjęcia zapisane wcześniej w SQLite. Testy automatyczne używają atrapy magazynu.

29 listopada 2026. W testowym PostgreSQL zastosowano przez Supabase SQL wygenerowany podczas migracji Django na PostgreSQL 17. Potwierdzono 12 tabel, 20 wpisów w historii migracji oraz brak dostępu do tabel dla ról Data API.

W Supabase utworzono rolę `inspection_app` z ograniczonymi uprawnieniami i pięcioma politykami RLS. Sprawdzono uprawnienia w katalogu PostgreSQL i ponowne przygotowanie trzech fikcyjnych spraw, w tym jednej po terminie.

30 listopada 2026. Dodano interaktywny skrypt ustawiania hasła roli i sprawdzania połączenia. Potwierdzono dostęp do konta Cloudflare.

1 grudnia 2026. Potwierdzono konfigurację Hyperdrive `inspekcja-test` dla roli `inspection_app` z wyłączonym cache. [Ekran próby aparatu](https://inspekcja-proba-aparatu.cherry-project-si.workers.dev/) wdrożono na osobnym Workerze i potwierdzono odpowiedź HTTPS. Test z symulowanym aparatem objął zdjęcie, zwolnienie strumienia i odmowę zgody.

Użytkownik potwierdził działanie próby aparatu. Modele telefonów oraz wersje systemów i przeglądarek pozostają do zapisania.

Odtworzenie wywołania kursora Django w pętli asynchronicznej WSGI Workera zakończyło się `SynchronousOnlyOperation`. Cloudflare zaleca standardowe środowisko Pythona dla Django ORM z PostgreSQL. [Dokumentacja Django na Workers](https://developers.cloudflare.com/workers/languages/python/packages/django/#choose-a-database-setup)

### Wdrożenie testowe na Rocky Linux — 1 grudnia 2026

Właściciel zatwierdził uruchomienie Django i testowego PostgreSQL na istniejącym serwerze Rocky Linux. F00 pozostaje w trakcie. Najpierw przygotować konfigurację usługi Django w repozytorium i sprawdzić dostępność PostgreSQL oraz tunelu na serwerze. Następnie utworzyć wydzieloną bazę, uruchomić usługę i sprawdzić ją lokalnie przed dodaniem trasy HTTPS. F01–F04 działają lokalnie na fikcyjnych sprawach. Odbiór zapisu i odczytu w PostgreSQL oraz pełnej ścieżki na fizycznym iPhonie i Samsungu jest przed nami. [Decyzja MVP](specyfikacja.md#11-decyzje-i-założenia)

Zdalny odczyt potwierdził aktywne usługi Docker i `cloudflared`, port PostgreSQL na `127.0.0.1:5432` oraz aktywny timer kopii PostgreSQL. Port originu `127.0.0.1:8090` był wolny. Pakiet wdrożeniowy skopiowano na serwer i sprawdzono jego konfigurację Compose. Lokalnie przeszło 11 testów aplikacji oraz sprawdzenie przekierowania HTTPS, plików statycznych i nagłówka Host w ustawieniach wdrożeniowych. Budowa obrazu, migracje i uruchomienie usługi wymagają wykonania skryptu z `sudo`. Cloudflare zgłosił działający tunel i wolną nazwę `insptst.cherrypro.pl`. [Instrukcja uruchomienia](../README.md#uruchomienie-django-na-rocky-linux)

Pierwsze uruchomienie utworzyło bazę i role. Kontener migracyjny zatrzymał się na odczycie `manage.py`, ponieważ pliki źródłowe skopiowano do obrazu z prawami `0600`. Po poprawce Dockerfile migracje i utworzenie fikcyjnych danych zakończyły się powodzeniem. Django odpowiada na lokalnym porcie.

Dodano trasę `insptst.cherrypro.pl` i rekord DNS w Cloudflare. Sprawdzono przekierowanie HTTP do HTTPS, ekran logowania, ekran klienta i arkusz stylów. API odrzuca odczyt sprawy i zdjęcia bez ważnego linku, a te odpowiedzi mają nagłówek `Cache-Control: no-store`. Do odbioru pozostają logowanie kontem testowym, zapis i odczyt zdjęcia w PostgreSQL, próba dostępu do zdjęcia innej sprawy, kontrola logów po tych operacjach oraz próby na iPhonie i Samsungu.

### Automatyczne wdrażanie środowiska testowego

Na GitHubie skonfigurowano testy i budowę obrazu po `push` do `master`. Timer Rocky Linux sprawdza wynik workflow, buduje obraz z commita sprawdzonego przez CI, wykonuje migracje i sprawdza ekran logowania po podmianie kontenera. GHCR odrzucił publikację obrazu, więc obraz wdrożeniowy powstaje na Rocky. 13 grudnia 2026 r. włączono timer i potwierdzono wdrożenie `7f132da` oraz odpowiedź HTTP 200 przez HTTPS. [Instrukcja uruchomienia](../deploy/aktualizacja-testowa.md)

### Lokalna ścieżka klienta

Po wejściu z ważnego linku klient akceptuje regulamin, robi osiem ujęć, może wrócić do przerwanej sprawy i zastąpić wybrane zdjęcie. Po zakończeniu widzi potwierdzenie. Lokalne pliki JPEG są zapisane jako prywatne dane SQLite i dostępne przez API po sprawdzeniu linku oraz stanu sprawy. Opcja transakcji `IMMEDIATE` w SQLite i blokada rekordu na bazach obsługujących `SELECT FOR UPDATE` serializują zapis ujęcia i zakończenie. Tę ścieżkę należy odebrać przez HTTPS z PostgreSQL na Rocky Linux.

W Chromium przy 390 × 844 px symulowany aparat pozwolił przejść całą ścieżkę. Sprawdzono przycisk widoczny bez przewijania, anulowanie powtórki, zwolnienie strumienia, wznowienie od 3/8, osiem miniatur, podmianę ujęcia i potwierdzenie po ponownym otwarciu. Próba na fizycznym iPhonie i Samsungu pozostaje do wykonania.

### Demonstracja panelu pracownika

Lista inspekcji w wąskim widoku pokazuje obie daty obok siebie pod danymi sprawy. Poziomy układ kolumn jest dostępny, gdy karta listy ma wystarczająco dużo miejsca.

5 grudnia 2026 r. poprawiono walidację numeru polisy i rejestracji po zamianie na wielkie litery. Lokalna próba w Edge na SQLite potwierdziła odrzucenie 40 znaków `ß` w numerze polisy i możliwość zapisania sprawy po poprawieniu pola. Test Django obejmuje oba pola i zapis na granicy limitu.

Polecenie `seed_panel` przygotowuje ważny link uczestnika dla nierozpoczętej sprawy DEMO-01, również jeśli sprawa była już w bazie bez tokenu. Panel pokazuje adres pod terminem ważności. Ponowienie polecenia zachowuje wydany link i termin.

Szczegóły sprawy pokazują zdjęcia klienta w kolejności ujęć. Obrazy są odczytywane z prywatnej bazy przez panel po uwierzytelnieniu pracownika, również po zakończeniu inspekcji.

Pracownik może trwale usunąć sprawę po osobnym potwierdzeniu. Lokalna transakcja usuwa rekord, zdjęcia i rejestr zapisów. Każda kolejna próba dostępu przez link klienta zostaje odrzucona.

Nad listą inspekcji wyszukiwarka jest pierwszym elementem, a licznik wyników znajduje się w wierszu filtrów statusu.

Przełącznik rodzaju daty przesuwa podświetlenie do wybranej opcji i respektuje preferencję ograniczenia ruchu.

W nagłówku pokazano etykietę „Zalogowany:” z loginem. Administrator zarządza kontami przez odnośnik „Użytkownicy” do panelu administracyjnego Django. Formularz dodawania ma domyślnie zaznaczony dostęp do panelu pracownika.

Nagłówek panelu korzysta z tej samej białej karty z obrysem i zaokrąglonymi narożnikami co lista inspekcji. W nagłówku znajduje się zatwierdzone logo „Auto w kadrze” z nazwą „Inspekcja online”. Rozmiar znaku i nazwy dopasowano do szerokości ekranu. Ikona karty przeglądarki pokazuje znak na białym tle.

Zmniejszono wysokość karty „Inspekcje w liczbach” przez skrócenie wykresu słupkowego i odstępów między grupami danych.

Panel używa jednego statusu „Wykonana” dla zakończonych inspekcji. Migracja obejmuje istniejące sprawy, a filtr i statystyki korzystają ze wspólnego statusu.

Lista inspekcji i szczegóły sprawy pokazują jasnozieloną etykietę „Wykonana” i jasnoczerwoną etykietę „Link wygasł”. W lokalnym podglądzie sprawdzono pobranie aktualnego arkusza stylów i kolory etykiet na liście.

Lokalna aplikacja Django pokazuje logowanie i panel spraw na fikcyjnych danych w SQLite. Panel wydaje link do ekranu klienta po utworzeniu sprawy. Instrukcja uruchomienia jest w [README](../README.md#lokalna-demonstracja-panelu-pracownika). Dalsza integracja panelu ze ścieżką klienta jest zaplanowana po MVP.
