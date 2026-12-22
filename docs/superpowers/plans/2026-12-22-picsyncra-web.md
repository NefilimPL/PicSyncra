# PicSyncra WEB — plan wdrożenia usprawnień

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Cel** — poprawić wygodę pracy ze zdjęciami i umożliwić odzyskanie pracy bez wydłużania zwykłego zapisu.

**Architektura** — rozszerzamy istniejący panel, kolejkę FastAPI i magazyn SQLite. Preferencje właściciela oddzielamy od reguł administratora. Dane o szkicach, błędach i kopiach muszą przetrwać restart serwera.

**Technologie** — Python, FastAPI, SQLite, Pillow, JavaScript, CSS Grid, pytest.

**Zakres** — [ustalenia i wyłączenia](../specs/2026-12-22-picsyncra-web.md). Stan początkowy — 0 z 20 zadań odebranych.

## Kolejność wydań

| Etap | Wynik do pokazania użytkownikowi | Zależności |
|---|---|---|
| 1A–1C | Pełna szerokość, osobiste ustawienia i tła | 1A można wydać samodzielnie. 1C wymaga 1B |
| 2A–2C | Cofanie, schowek i lupa | 2B po 2A, 2C po 1B |
| 3A–3D | Ostrzeżenia przy zdjęciu, zgodność i warianty | 3B po 3A |
| 4A–4C | Obecność, wyniki po zalogowaniu i ponawianie | 4C po 4B |
| 5A–5C | Szkice i kosz administratora | 5A po 2A, 5C po 5B |
| 6A–6C | Katalog z uprawnieniami i operacjami masowymi | 6A → 6B → 6C. Zmiany masowe po 4C i 5C |
| 7A | Pomoc zgodna z wdrożonym widokiem | Po ustabilizowaniu ekranów |

## Global Constraints — zasady wdrożenia

- Pierwsze wydanie obejmuje tylko 1A. Zmierz układ na rzeczywistym stanowisku z pięcioma kolumnami. Zachowaj zrzuty bez danych firmowych. Przy regresji wycofaj zmianę CSS niezależnie od innych funkcji.
- Kluczem zapisanego wpisu jest `product_id`. Nowy formularz otrzymuje `draft_id`. Wartość `BRAK-EAN` nie identyfikuje produktu.
- Nowe funkcje opcjonalne wdrażaj z możliwością wyłączenia. Nie zmieniaj domyślnych uprawnień istniejących ekranów. Ustawienia wspólne zapisuj dotychczasowym mechanizmem administratora.
- Testuj w tymczasowym katalogu i bazie, z atrapami FTP, SQL oraz Pimcore. Przed zmianami schematu przetestuj migrację kopii starej bazy i odtworzenie kopii. Wyłączenie funkcji nie usuwa zgromadzonych szkiców ani archiwów.
- Ścieżki kodu poniżej są względem `picsyncra/web/`, znak `+` oznacza nowy moduł. Testy względem katalogu repozytorium. Nowy plik testowy utwórz, gdy jeszcze nie istnieje. Moduły JS podłącz w `static/index.html`. Zmiany schematu prowadź w `picsyncra/sqlite_store.py`.
- Dla każdego zadania najpierw dodaj wskazany test i uruchom polecenie z jego sekcji. Potwierdź oczekiwaną porażkę. Po zmianie powtórz test i próbę użytkową. Testy źródła HTML/CSS nie zastępują próby w przeglądarce.
- Po odbiorze uzupełnij `docs/web-panel.md`, odhacz kroki i zapisz wynik w tabeli na końcu. Każde zadanie przygotuj jako osobną zmianę do przeglądu.

## Review Focus — szczególne ryzyka

1. Skalowanie ekranu i długie nazwy nie mogą przesuwać kontrolek poza ekran (1A).
2. Zmiana konta na wspólnym komputerze nie może ujawniać tła, szkiców i błędów poprzednika (1B, 5A, 4B).
3. Spóźniona odpowiedź serwera nie może odwrócić cofnięcia (2A).
4. Brak odpowiedzi z FTP nie oznacza pewnego niepowodzenia wysyłki (4C).
5. Zmiana wersji lub uprawnień podczas wykonywania partii musi być respektowana (5C, 6C).

## Zadania

### 1A. Szerokość panelu

**Pliki** — `static/app.css`.

- [x] Dodaj przypadek testowy w `tests/test_web_ui_integrity.py`. Przy 1920 px obszaru CSS panel przekracza 1540 px, a przy 1366 px i powiększeniu 125% strona nie przewija się w poziomie.
- [x] Uruchom `python -m pytest -q tests/test_web_ui_integrity.py --tb=short` przed zmianą.
- [x] Usuń limit 1540 px z `.workspace`, zachowaj kolumnę 280–360 px i automatyczną siatkę `.slot-grid` z minimum 190 px. Zachowaj mobilny układ jednokolumnowy.
- [x] Powtórz testy. Porównaj zrzuty przed i po dla 1366, 1920, 2560 i 3440 px oraz skalowania 100%, 125%, 150%. Zmierz marginesy, liczbę kolumn i widoczność przycisków przy długiej nazwie. Nie wymuszaj liczby kolumn.
- [x] Zapisz wynik odbioru 1A i przygotuj osobną zmianę.

### 1B. Moje ustawienia

**Pliki** — `app.py`, `+preferences.py`, `static/index.html`, `static/app.js`, `+static/preferences.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_preferences.py`. Dwa konta w jednej przeglądarce mają różne motywy. Drugie urządzenie odczytuje wybór pierwszego konta. Próba zmiany cudzych preferencji kończy się odmową.
- [x] Uruchom `python -m pytest -q tests/test_web_preferences.py --tb=short` przed zmianą.
- [x] Dodaj `GET/PUT /api/me/preferences` dla zalogowanego konta, z listą dozwolonych pól i walidacją. Przechowuj je w SQLite osobno od konfiguracji systemowej. Stary motyw lokalny proponuj tylko przy pierwszym wyborze.
- [x] Powtórz testy. Udostępnij panel zwykłemu użytkownikowi. Sprawdź reset, wylogowanie i brak dostępu do ustawień administratora. Przy wyłączonym logowaniu stosuj preferencje lokalne.
- [x] Zapisz wynik odbioru 1B i przygotuj osobną zmianę.

### 1C. Tła i czytelność

**Pliki** — `static/preferences.js`, `static/app.css`, `+static/backgrounds.js`, `preferences.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_backgrounds.py`. Zmiana tła nie zmienia koloru powierzchni pod zdjęciem. Przy wyłączonych animacjach i w ukrytej karcie nie działa pętla animacji.
- [x] Uruchom `python -m pytest -q tests/test_web_backgrounds.py --tb=short` przed zmianą.
- [x] Rozszerz preferencje o jasny i ciemny motyw, kolory, gradient, trzy efekty (zorza, fale, cząsteczki) i własny JPG/PNG/WEBP. Sprawdź format, wymiary i rozmiar po stronie serwera. Ogranicz odczyt pliku do właściciela.
- [ ] Powtórz testy. Dodaj podgląd, reset, intensywność i ograniczenie ruchu. Sprawdź kontrast, płynność przeciągania i brak zasłaniania kontrolek. Zostaw obecny wygląd jako domyślny.
- [x] Zapisz wynik odbioru 1C i przygotuj osobną zmianę.

### 2A. Cofanie w slocie

**Pliki** — `static/app.js`, `static/slot-ui.js`, `+static/slot-undo.js`, `static/settings-ui.js`, `../config.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_slot_undo.py`. Po zamianie A↔B jedno cofnięcie przywraca oba zdjęcia. Późniejsze zakończenie wysyłki nie nadpisuje przywróconego stanu.
- [x] Uruchom `python -m pytest -q tests/test_web_slot_undo.py --tb=short` przed zmianą.
- [x] Rejestruj stan zmienianych slotów razem przed dodaniem, usunięciem, zastąpieniem, przeniesieniem i przyjęciem propozycji. Zachowaj referencje do plików. Przy zależnych operacjach pozwól cofnąć najpierw nowszą.
- [x] Powtórz testy. Dodaj konfigurowalną ikonę ↶ także w pustym slocie po usunięciu. Sprawdź limit historii, sprzątanie po udanym zapisie i zmianie produktu oraz zachowanie po błędzie zapisu.
- [x] Zapisz wynik odbioru 2A i przygotuj osobną zmianę.

### 2B. Wklejanie obrazu

**Pliki** — `static/app.js`, `static/slot-ui.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_slot_paste.py`. Wklejony tekst trafia do pola nazwy. Obraz bez wskazanego slotu niczego nie zmienia. Zastąpienie można cofnąć.
- [x] Uruchom `python -m pytest -q tests/test_web_slot_paste.py --tb=short` przed zmianą.
- [x] Obsłuż zdarzenie `paste` dla jednego obrazu w aktywnym slocie przez ten sam mechanizm co upuszczenie pliku. Przy wielu obrazach poproś o wybór jednego. Nie przechwytuj klawiszy globalnie.
- [x] Powtórz testy. Sprawdź zrzut ekranu, PNG z przezroczystością i panel LAN przez HTTP. Zachowaj dotychczasowe przeciąganie jako rozwiązanie przy braku danych schowka.
- [x] Zapisz wynik odbioru 2B i przygotuj osobną zmianę.

### 2C. Lupa

**Pliki** — `static/slot-ui.js`, `static/preferences.js`, `static/app.css`, `preferences.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_slot_zoom.py`. Po szybkim przejściu między slotami spóźniona odpowiedź dla A nie pokazuje się nad B.
- [x] Uruchom `python -m pytest -q tests/test_web_slot_zoom.py --tb=short` przed zmianą.
- [x] Pobieraj większy podgląd dopiero po zatrzymaniu kursora. Dodaj ustawienia włączenia, opóźnienia i powiększenia. Anuluj podgląd przy przeciąganiu i zmianie źródła.
- [x] Powtórz testy. Sprawdź cztery krawędzie ekranu, źródło FTP, brak pliku i całkowite wyłączenie pobierania przy wyłączonej lupie.
- [x] Zapisz wynik odbioru 2C i przygotuj osobną zmianę.

### 3A. Ocena jakości

**Pliki** — `+photo_checks.py`, `upload_staging.py`, `static/slot-ui.js`, `static/settings-ui.js`, `../config.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_photo_quality.py`. Mały obraz wywołuje uwagę tylko dla slotu z ustawionym minimum. Akceptacja nie przechodzi na nowy plik.
- [x] Uruchom `python -m pytest -q tests/test_web_photo_quality.py --tb=short` przed zmianą.
- [x] Sprawdź wymiary, proporcje, format i rozmiar. Oddziel błędy odczytu od ostrzeżeń. Dodaj reguły per slot i komunikat jak przy PODOBNE z akceptacją. Opcjonalne rozmycie, marginesy, jasność i tło licz na miniaturze poza ścieżką zapisu.
- [x] Powtórz testy. Porównaj czas zapisu przy wyłączonej i opóźnionej analizie. Wynik przyjmuj tylko dla aktualnego pliku i slotu. Nie czekaj na OCR.
- [x] Zapisz wynik odbioru 3A i przygotuj osobną zmianę.

### 3B. Duplikaty zdjęć

**Pliki** — `photo_checks.py`, `static/slot-ui.js`, `static/settings-ui.js`, `../config.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_photo_duplicates.py`. Identyczny obraz po zmianie nazwy jest wykrywany. Różne kolory tego samego modelu nie mogą być automatycznie odrzucane.
- [x] Uruchom `python -m pytest -q tests/test_web_photo_duplicates.py --tb=short` przed zmianą.
- [x] Najpierw porównuj identyczne pliki i znormalizowane piksele w obrębie produktu. Dodaj osobny przełącznik podobieństwa po kompresji i próg. Wskaż drugi slot, pozwól zostawić oba zdjęcia.
- [x] Powtórz testy. Sprawdź wyłączenie obliczeń. Na oznaczonym zestawie par policz fałszywe alarmy i przeoczenia. Zostaw podobieństwo wyłączone do oceny wyników.
- [x] Zapisz wynik odbioru 3B i przygotuj osobną zmianę.

### 3C. Zgodność danych

**Pliki** — `../web_workflow.py`, `app.py`, `static/settings-ui.js`, `../config.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_workflow.py`. Pusty EAN pozwala na lokalny zapis przy opcjonalnym polu, a wysyłka do PIM wymaga EAN. Wyłączenie dodatkowych ostrzeżeń nie wyłącza walidacji integracji.
- [x] Uruchom `python -m pytest -q tests/test_web_workflow.py --tb=short` przed zmianą.
- [x] Zestaw istniejące reguły formularza, Pimcore i SQL. Uzupełnij brakujące ostrzeżenia o konflikcie EAN z innym wpisem, zmianie modelu lub koloru bez zmiany zdjęć i usunięciu ostatniego zdjęcia.
- [x] Powtórz testy. Dodaj administratorowi wyłączniki poszczególnych reguł. Sprawdź brak podwójnych komunikatów i brak zgadywania EAN z losowych nazw plików.
- [x] Zapisz wynik odbioru 3C i przygotuj osobną zmianę.

### 3D. Warianty produktu

**Pliki** — `../web_data.py`, `app.py`, `static/app.js`, `+static/variants.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_variants.py`. Dwa warianty bez EAN zachowują osobne wiersze. Zmiana produktu z niezapisanymi danymi uruchamia istniejącą ochronę.
- [x] Uruchom `python -m pytest -q tests/test_web_variants.py --tb=short` przed zmianą.
- [x] Rozszerz dopasowanie powiązanych wpisów o widok wszystkich wariantów po `product_id`, z kolorem, EAN, miniaturą, liczbą zdjęć i znanymi stanami LOCAL/FTP/SQL.
- [x] Powtórz testy. Sprawdź otwarcie wariantu i brak masowych zapytań FTP przy otwarciu listy. Nieznany stan oznacz osobno od braku zdjęcia.
- [x] Zapisz wynik odbioru 3D i przygotuj osobną zmianę.

### 4A. Równoczesna edycja

**Pliki** — `active_clients.py`, `app.py`, `process_api.py`, `static/app.js`, `static/settings-ui.js`.

- [x] Dodaj przypadek testowy w `tests/test_active_clients_registry.py`. Dwie sesje tego samego produktu widzą ostrzeżenie. Dwa nowe formularze bez EAN nie powodują konfliktu.
- [x] Uruchom `python -m pytest -q tests/test_active_clients_registry.py --tb=short` przed zmianą.
- [x] Powiąż obecność z `product_id` i kartą. Odświeżaj aktywność, zwalniaj po zmianie produktu i przekroczeniu czasu. Dodaj administratorowi tryb wyłączony, informację i ostrzeżenie.
- [x] Powtórz testy. Sprawdź zamknięcie karty, utratę sieci i nowszą wersję wpisu przed zapisem. Nie wprowadzaj automatycznej blokady.
- [x] Zapisz wynik odbioru 4A i przygotuj osobną zmianę.

### 4B. Trwałe powiadomienia

**Pliki** — `process_queue.py`, `process_api.py`, `+user_notifications.py`, `app.py`, `static/app.js`, `static/index.html`.

- [x] Dodaj przypadek testowy w `tests/test_web_user_notifications.py`. Błąd po zamknięciu karty jest widoczny po restarcie i logowaniu tylko dla właściciela zadania. Ponowne odebranie wyniku nie powiela wpisu.
- [x] Uruchom `python -m pytest -q tests/test_web_user_notifications.py --tb=short` przed zmianą.
- [x] Zapisuj wynik po stronie serwera w SQLite według konta, zadania i etapu. Dodaj `GET /api/me/notifications` i oznaczenie odczytu. Wyświetl krótki komunikat, dzwonek i odnośnik do produktu.
- [x] Powtórz testy. Sprawdź grupowanie awarii, zachowanie po odczycie i brak technicznych szczegółów w treści użytkownika. Pozostaw e-maile i logi administratora.
- [x] Zapisz wynik odbioru 4B i przygotuj osobną zmianę.

### 4C. Ponawianie błędnych etapów

**Pliki** — `process_api.py`, `process_queue.py`, `process_progress.py`, `static/process-jobs.js`, `user_notifications.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_process_api.py`. Po błędzie jednego pliku ponowienie nie wysyła ponownie udanych plików. Podwójne kliknięcie tworzy jedno zadanie.
- [x] Uruchom `python -m pytest -q tests/test_web_process_api.py --tb=short` przed zmianą.
- [x] Zapisuj wynik etapów i wersję wejścia. Dodaj akcję Ponów tylko przy potwierdzonym niepowodzeniu i niezmienionym źródle. Sprawdź właściciela i aktualne uprawnienia.
- [x] Powtórz testy. Zasymuluj zerwanie połączenia po wysłaniu, zmianę produktu i wygasły plik. Przy nieznanym skutku sprawdź stan docelowy przed ponowieniem. Pokaż wynik w powiadomieniach.
- [x] Zapisz wynik odbioru 4C i przygotuj osobną zmianę.

### 5A. Wersje robocze

**Pliki** — `+drafts.py`, `upload_staging.py`, `app.py`, `static/app.js`, `static/settings-ui.js`, `../config.py`.

- [x] Dodaj przypadek testowy w `tests/test_web_drafts.py`. Dwa szkice bez EAN po restarcie odtwarzają właściwe pliki, pola, puste sloty i kolejność. Inny użytkownik nie ma dostępu.
- [x] Uruchom `python -m pytest -q tests/test_web_drafts.py --tb=short` przed zmianą.
- [x] Nadaj `draft_id` niezależny od EAN. Utrwalaj zmiany właściciela po edycji, zachowując pliki poza tymczasowym buforem. Podepnij włączenie, opóźnienie, czas przechowania i limit miejsca.
- [x] Powtórz testy. Sprawdź Przywróć, Później i Odrzuć, konflikt nowszej wersji, brak miejsca i sprzątanie dopiero po potwierdzonym zapisie. Szkic nie uruchamia publikacji.
- [x] Zapisz wynik odbioru 5A i przygotuj osobną zmianę.

### 5B. Kosz i odtwarzanie pojedyncze

**Pliki** — `+recovery.py`, `../history_changes.py`, `process_queue.py`, `app.py`, `static/settings-ui.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_recovery.py`. Po nadpisaniu zdjęcia administrator odzyskuje poprzednią zawartość. Bez uprawnień odczyt i odtworzenie przez API zwracają 403.
- [x] Uruchom `python -m pytest -q tests/test_web_recovery.py --tb=short` przed zmianą.
- [x] Przed usunięciem lub nadpisaniem zachowaj oryginał, identyfikator operacji, produkt, slot i wersję. Sprawdź kopię przed zmianą. Dodaj limity, retencję oraz widok Kosz w historii.
- [x] Powtórz testy. Przetestuj pełny dysk i brak kopii. Przy włączonej ochronie zatrzymaj ryzykowną operację. Oddziel przywrócenie lokalne od ponownej synchronizacji FTP, SQL i PIM. Nie obiecuj odzyskania plików sprzed aktywacji.
- [x] Zapisz wynik odbioru 5B i przygotuj osobną zmianę.

### 5C. Masowe odzyskiwanie

**Pliki** — `recovery.py`, `process_api.py`, `static/app.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_recovery_batch.py`. Przy odtwarzaniu dwóch produktów nowsza zmiana jednego powoduje konflikt tylko dla niego. Drugi wraca do wybranej wersji.
- [x] Uruchom `python -m pytest -q tests/test_web_recovery_batch.py --tb=short` przed zmianą.
- [x] Pozwól administratorowi wybrać operacje, produkty albo zakres dat i użytkownika. Przygotuj podgląd konfliktów. Archiwizuj bieżący stan przed przywróceniem.
- [x] Powtórz testy. Zasymuluj przerwanie partii, wznowienie bez powtórzeń, raport per plik i osobny stan każdej integracji. Sprawdź odmowę dla zwykłego użytkownika.
- [x] Zapisz wynik odbioru 5C i przygotuj osobną zmianę.

### 6A. Uprawnienia katalogu

**Pliki** — `../web_data.py`, `app.py`, `static/settings-ui.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_data_users.py`. Zwykłe konto bez nadania nie może uruchomić operacji bezpośrednio przez API. Zmiana uprawnień działa bez ponownego logowania.
- [x] Uruchom `python -m pytest -q tests/test_web_data_users.py --tb=short` przed zmianą.
- [x] Dodaj osobne uprawnienia odczytu, eksportu, pobierania, kontroli, synchronizacji, edycji i usuwania. Egzekwuj je na serwerze. Zachowaj istniejące uprawnienia poza katalogiem.
- [x] Powtórz testy. Sprawdź stare konta, wyłączenie modułu i brak możliwości nadania dostępu do kosza osobie bez roli administratora.
- [x] Zapisz wynik odbioru 6A i przygotuj osobną zmianę.

### 6B. Katalog produktów

**Pliki** — `../web_data.py`, `app.py`, `+static/catalog.js`, `static/index.html`.

- [x] Dodaj przypadek testowy w `tests/test_web_catalog.py`. Filtr bez EAN zwraca osobne wpisy. Zmiana strony zachowuje filtry i stabilną kolejność.
- [x] Uruchom `python -m pytest -q tests/test_web_catalog.py --tb=short` przed zmianą.
- [x] Udostępnij stronicowane `GET /api/products` z wyszukiwaniem po polach produktu, dacie, autorze, brakach w slotach i znanych błędach integracji. Wykorzystaj istniejący indeks plików.
- [x] Powtórz testy. Sprawdź pustą bazę, duży zestaw testowy i brak połączenia FTP. Ładuj miniatury dla widocznych wierszy. Sprawdź uprawnienia z 6A.
- [x] Zapisz wynik odbioru 6B i przygotuj osobną zmianę.

### 6C. Operacje masowe

**Pliki** — `+bulk.py`, `process_api.py`, `process_queue.py`, `static/catalog.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_bulk.py`. Po zatwierdzeniu zakresu nowy pasujący wpis nie trafia do partii. Cofnięcie uprawnień zatrzymuje dalsze zmiany.
- [x] Uruchom `python -m pytest -q tests/test_web_bulk.py --tb=short` przed zmianą.
- [x] Utrwal listę `product_id` i wersji. Najpierw udostępnij kontrolę, ZIP i Excel.
- [ ] Następnie osobno włącz synchronizację, optymalizację, edycję i usuwanie z ochroną kosza. Przed zmianami pokaż zakres i konflikty.
- [x] Powtórz testy. Sprawdź limity, ponowienie tylko błędów, zmianę wersji, anulowanie reszty i raport. Każdy rodzaj operacji uruchamiaj niezależnie.
- [ ] Po wdrożeniu 4C i 5C sprawdź odzyskanie partii w koszu.
- [x] Zapisz wynik częściowego odbioru 6C i przygotuj osobną zmianę.

### 7A. Pomoc w panelu

**Pliki** — `static/index.html`, `+static/help.js`, `static/slot-ui.js`, `static/settings-ui.js`.

- [x] Dodaj przypadek testowy w `tests/test_web_help.py`. Zwykły użytkownik znajduje instrukcję zapisu bez EAN. Pominięcie samouczka nie zmienia formularza ani slotów.
- [x] Uruchom `python -m pytest -q tests/test_web_help.py --tb=short` przed zmianą.
- [x] Dodaj pomoc po polsku, ukraińsku i angielsku, wyszukiwanie, dobrowolny samouczek oraz konfigurowalne przykłady i wskazówki dla slotów.
- [x] Powtórz testy. Przejdź instrukcje na koncie zwykłym i administratora z wyłączonymi modułami. Pomiń niedostępne elementy i sprawdź, że prezentacja nie zapisuje danych.
- [x] Zapisz wynik odbioru 7A i przygotuj osobną zmianę.

## Próby etapu 4

- [x] Migracja i odtworzenie testowej kopii SQLite z 3dbcbef. Zestaw odbiorowy oraz testy rejestru, wyników, ponawiania, kolejki, FTP, konfiguracji i SQLite.
- [x] Chrome z atrapami API. Enter w nazwie i kolorze, przeciąganie między slotami, PODOBNE, zgłoszenie formularza bez EAN i nieaktywna edycja PIM bez EAN.
- [x] Zmiana konta, odczyt, restart magazynu, wyłączanie funkcji i odmowa ponowienia po zmianie uprawnień.
- [ ] Próba stanowiskowa z operatorem i administratorem przed udostępnieniem zespołowi.

## Odbiór każdego wydania

- [ ] Uruchom `python -m pytest -q tests/test_web_ui_integrity.py tests/test_web_app_files.py tests/test_web_smoke_ci.py tests/test_web_workflow.py tests/test_web_draft_validation.py --tb=short` oraz testy zadań wydania.
- [ ] Sprawdź ręcznie Enter w nazwie i kolorze, zapis lokalny bez EAN, odmowę wysyłki bez EAN do PIM, przeciąganie zdjęć i propozycję PODOBNE.
- [ ] Sprawdź konto operatora i administratora, włączoną i wyłączoną funkcję oraz zachowanie po restarcie.
- [ ] Przeprowadź próbę na jednym stanowisku przed udostępnieniem zespołowi. W razie regresji wyłącz nową funkcję lub wróć do poprzedniego wydania zgodnego ze schematem.

| Zadanie | Data i wersja | Wyniki testów i próby | Decyzja |
|---|---|---|---|
| 1A | 22.12.2026 · deeaf57 | 123 testy UI. Edge, skalowanie symulowane szerokością CSS. Przy 100% dla 1366, 1920, 2560 i 3440 px kolejno 4, 7, 10 i 14 kolumn. Przy 125% odpowiednio 3, 5, 7 i 11, przy 150% 4, 4, 6 i 9. Margines zewnętrzny 0 px. Brak przewijania w poziomie i przycisków poza ekranem. | Osobna zmiana do pilotażu na stanowisku z pięcioma kolumnami |
| 1B | 22.12.2026 · 4dd3c21 | Dwa konta, drugi klient, odrzucenie obcych pól, reset, uprawnienia, tryb lokalny i odtworzenie kopii testowej SQLite 17. | Do pilotażu ze schematem 18 |
| 1C | 22.12.2026 · dev-etap1 | Łącznie 416 testów zaliczonych, 1 pominięty. Edge z atrapami API. Sprawdzono tryby tła, kolor pod zdjęciem, wyłączenie ruchu, wylogowanie w drugiej karcie i przeciągnięcie zdjęcia między slotami przy animowanych falach. | Do oceny płynności na stanowisku |
| 2A | 22.12.2026 dev-etap2 | Chrome, 5 testów. Zamiana, opóźniona wysyłka i doładowanie, limit, zmiana produktu, PODOBNE, reset i błąd zgłoszenia | Do pilotażu |
| 2B | 22.12.2026 dev-etap2 | Chrome, 3 testy. Enter w nazwie i kolorze, przeciąganie, HTTP bez bezpiecznego kontekstu. Syntetyczny schowek, przezroczysty PNG, wiele obrazów, cofanie. Fizyczny schowek LAN do próby | Do pilotażu |
| 2C | 22.12.2026 dev-etap2 | Chrome, 2 testy. Oddzielne konta po przeładowaniu, 4 krawędzie, spóźniona atrapa FTP, brak obrazu i wyłączenie. Integracja z 1B pozostaje otwarta | Do pilotażu |
| 3A | 22.12.2026 · dev-etap3 | Edge, podmiana pliku, spóźniony wynik, wygasły token, ustawienia po odczycie. Wysłanie do atrapy kolejki 1,9 ms bez analizy i 0,7 ms z opóźnieniem 1500 ms w pojedynczej próbie. | Do pilotażu |
| 3B | 22.12.2026 · dev-etap3 | 10 syntetycznych par, 6 trafień, 4 prawidłowe rozróżnienia, 0 fałszywych alarmów i 0 przeoczeń przy 98%. Akceptacja obu slotów w Edge. | Podobieństwo wyłączone do oceny zdjęć firmowych |
| 3C | 22.12.2026 · dev-etap3 | Sprawdzono opcjonalny EAN lokalny, walidator PIM, przełączniki i pojedynczy komunikat po zmianie modelu i koloru. | Do pilotażu |
| 3D | 22.12.2026 · dev-etap3 | 35 osobnych ID bez EAN, bez odpytywania FTP i SQL, odróżnienie braku od nieznanego stanu, anulowanie i otwarcie wariantu. | Do pilotażu |
| 4A | 2026-12-22 dev-etap4 | 12 testów rejestru, 17 regresji, Chrome z atrapą API | Do próby stanowiskowej |
| 4B | 2026-12-22 dev-etap4 | 2 testy SQLite i Chrome z atrapą API, odczyt i zmiana konta | Do próby stanowiskowej |
| 4C | 2026-12-22 dev-etap4 | Łącznie 478 testów i 46 podtestów, 1 pominięty (symlink Windows). Chrome z atrapami API | Do próby stanowiskowej |
| 5A | 2026-12-22 dev-etap5 | Dwa szkice bez EAN, restart, konflikt, sesja, limit i zapis w kolejce. Chrome — Enter, przeciąganie, Przywróć, Później i Odrzuć | Do próby z 2A |
| 5B | 2026-12-22 dev-etap5 | Nadpisanie, usunięcie, brak miejsca, uszkodzona kopia, retencja, uprawnienia i katalog połączony | Do pilotażu |
| 5C | 2026-12-22 dev-etap5 | Konflikt jednego z dwóch produktów, wznowienie i zmiana roli. Chrome — odtworzenie dwóch plików | Do pilotażu |
| 6A | 22.12.2026 · 079a5f5 | Konto operatora, administrator, odmowa API, zmiana praw bez logowania, wyłączenie modułu | Gotowe do próby stanowiskowej |
| 6B | 22.12.2026 · 5f3003d | Pusta baza, 3000 produktów bez EAN, lokalny indeks i miniatura SQLite, filtry i stronicowanie w Edge | Gotowe do próby stanowiskowej |
| 6C | 22.12.2026 · dev-etap6 | Kontrola, ZIP, XLSX, wersje, blokada konta, anulowanie, restart i raport. Edge z lokalnym API i danymi testowymi, eksport 25 wpisów. Zestaw etapu z testami integralności źródeł — 425 zaliczonych, 1 pominięty z powodu braku uprawnień do dowiązań | Częściowy odbiór. Zmiany masowe czekają na 4C i 5C. Pozostaje ręczna regresja stanowiskowa |
| 7A | 22.12.2026 · dev-etap7 | 5 testów pomocy. Zestaw WEB 306 zaliczonych, 46 podtestów, 1 pominięty (uprawnienia do dowiązań). Edge z atrapą API, operator i administrator, moduły włączone i wyłączone, odczyt ustawień z SQLite. | Do próby na stanowisku po połączeniu zmian ekranów |

Zrzuty z próby 1A na fikcyjnych danych pozostają lokalnie w `pytest-temp/stage1/`. Test przeglądarkowy w `tests/test_web_backgrounds.py` wymaga Playwright i zmiennej `PICSYNCRA_TEST_BROWSER` ustawionej na `msedge` lub `chrome`. Przed wydaniem pozostają próby ręczne z listy odbioru i pilotaż. Etap 1 nie został opublikowany.
Próba 3A–3D w Edge z atrapami objęła również Enter w nazwie i kolorze, upuszczenie pliku i PODOBNE. Pilotaż na rzeczywistym stanowisku z kontami administratora i operatora oraz restartem serwera pozostaje do wykonania przed udostępnieniem zespołowi.
Weryfikacja etapu 3 objęła 379 zaliczonych testów i 1 pominięty z powodu uprawnień do dowiązań w Windows. Pełny przebieg repozytorium dał 2282 zaliczone, 3 pominięte i 4 błędy. Po potwierdzeniu, że zmieniły się wyłącznie trzy trasy etapu 3, zaktualizowano wzorzec API i powtórzono testy granic modułów (4 zaliczone). Oba testy pakowania chardet przeszły osobno. Test wyniku procesu OCR nadal nie otrzymał zdarzenia w limicie czasu.
Etap 5 — zestaw odbiorowy wraz z testami konfiguracji i etapu 5 dał 328 zaliczonych testów i 46 podtestów. Windows pominął test linku symbolicznego z powodu braku uprawnień. Próba w Chrome na danych testowych z atrapami integracji. Zapis lokalny bez EAN i odmowa PIM sprawdzone osobno. Obie funkcje domyślnie wyłączone. Przed udostępnieniem zespołowi pozostają próba po połączeniu z etapem 2A i pilotaż na stanowisku operatora.
