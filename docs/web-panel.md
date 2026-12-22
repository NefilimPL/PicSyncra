# Panel webowy w LAN

Repozytorium zawiera lokalny panel webowy dla użytkowników w tej samej sieci LAN. Panel nie zastępuje aplikacji desktopowej; zapisuje pliki do tej samej struktury `_ZDJECIA PRZEROBIONE_` i korzysta z tych samych ustawień roboczych.

## Szerokość panelu i wygląd

Panel wykorzystuje szerokość okna. Liczba kolumn zdjęć zależy od miejsca po odjęciu formularza i odstępów. Powiększenie strony może zmniejszyć liczbę kolumn. Przy szerokości do 920 pikseli CSS formularz i zdjęcia układają się jeden pod drugim.

W górnym pasku wybierz **Moje ustawienia**. Zmiany widać od razu. **Anuluj** lub Esc przywraca zapisany wygląd. Żeby wrócić na stałe do jasnego motywu bez własnego tła, wybierz **Przywróć domyślne**, a potem **Zapisz**. Przycisk **Jasny** lub **Ciemny** od razu zapisuje zmianę motywu.

Każdy operator może ustawić kolor, gradient, zorzę, fale, cząsteczki albo własny nieruchomy obraz JPG, PNG lub WEBP do 1,5 MiB, 4096 pikseli na bok i 10 megapikseli. Zapisanie innego rodzaju tła usuwa poprzedni obraz z preferencji. Intensywność dotyczy tła panelu. Powierzchnia pod zdjęciem zależy tylko od motywu. Animacje można wyłączyć. Zatrzymują się też w ukrytej karcie i przy systemowym ograniczeniu ruchu.

Po zalogowaniu ustawienia zapisują się w SQLite na koncie operatora i wczytują na innych urządzeniach po otwarciu panelu. Przy pierwszym wyborze można użyć starszego motywu przeglądarki. Gdy serwer działa bez logowania, ustawienia są wspólne dla osób korzystających z tego samego profilu przeglądarki. W tym trybie serwer sprawdza przesłany obraz, a przeglądarka przechowuje go lokalnie.

## Katalog produktów

Administrator włącza **Katalog produktów** w ustawieniach aplikacji, w grupie **Indeks lokalny**. Domyślnie katalog jest wyłączony. W ustawieniach użytkowników rozwiń sekcję katalogu przy koncie, zaznacz **Odczyt** oraz wybrane operacje i zapisz konto. Administrator ma wszystkie dostępne operacje. Zmiany działają bez ponownego logowania. Po zmianie dostępu wróć do karty panelu i otwórz katalog ponownie.

Wpisz fragment nazwy, typu, modelu, koloru, EAN lub identyfikatora i wybierz **Szukaj**. Autor, data i błędy integracji dotyczą ostatniego zdarzenia produktu w dostępnej historii. Brak zgłoszonego błędu nie potwierdza stanu usługi. Katalog nie łączy się z FTP. Miniatury i braki dotyczą indeksu lokalnego. Jeśli jest nieaktualny, odśwież go w ustawieniach. Każdy produkt bez EAN ma własny identyfikator.

Zaznacz produkty na jednej lub kilku stronach, maksymalnie 100 w partii. Ponowne wyszukanie czyści wybór. Przycisk operacji uruchamia zadanie dla zaznaczonych wpisów.

- **Kontrola** wyświetla brakujące sloty w raporcie.
- **ZIP** pakuje lokalne pliki z indeksu do ponumerowanych folderów w kolejności wyboru. Limit wynosi 64 MiB. Produkty bez plików lub przekraczające dostępny limit trafiają do raportu błędów.
- **Excel** eksportuje pola produktu do XLSX. EAN pozostaje tekstem.

W razie konfliktu wersji odśwież wyniki i sprawdź wpis przed ponownym wyborem. **Ponów błędy** pomija konflikty. **Anuluj resztę** przerywa partię po bieżącej pozycji. Anulowana partia nie udostępnia pliku. Po zamknięciu i ponownym otwarciu katalogu w tej samej karcie można sprawdzić ostatni raport. Po restarcie serwera przerwane zadania nie startują samoczynnie. Serwer usuwa raporty i pliki wynikowe starsze niż dobę przy rozpoczęciu kolejnej partii. Są przechowywane w folderze `web_catalog_batches` w katalogu bazowym.

Uprawnienia synchronizacji, edycji i usuwania są zarezerwowane dla kolejnego wydania. Masowe zmiany, w tym optymalizacja, wymagają wdrożenia 4C i 5C. Uprawnienia katalogu nie przyznają dostępu do kosza.


## Zakres

Panel pozwala użytkownikom w przeglądarce:

- logować się i wgrywać zdjęcia do skonfigurowanych slotów,
- wyszukiwać i wczytywać wpisy po EAN,
- dopasowywać produkt po nazwie, typie i modelu,
- oglądać miniatury slotów i podglądy lokalne albo cache'owane FTP,
- przeciągać pliki między slotami,
- czyścić pojedyncze sloty,
- widzieć status LOCAL/FTP/SQL,
- wysyłać zdjęcia na FTP po przetworzeniu,
- zapisywać nowe i istniejące wpisy Excel,
- korzystać z historii webowej grupowanej po EAN,
- edytować listy, ustawienia, sloty i mapowanie SQL,
- wykonywać testy folderów lokalnych, FTP i SQL,
- zarządzać użytkownikami oraz hasłami.

Logowanie jest domyślnie włączone. Pierwsze konto to `admin` / `admin`. Hasło należy zmienić w **Ustawienia -> Użytkownicy** przed używaniem panelu poza zaufanym testem.

## Pomoc i samouczek

Na górnym pasku wybierz **Pomoc**. Możesz przełączyć język na polski, ukraiński lub angielski. Wpisz np. `bez EAN`, aby znaleźć instrukcję zapisu lokalnego. Treść uwzględnia ustawienia pola EAN, dostępność Pimcore i PODOBNE oraz rolę użytkownika.

**Rozpocznij samouczek** otwiera instrukcję krok po kroku. Możesz ją zakończyć przyciskiem **Pomiń** w dowolnym momencie. Samouczek nie zmienia formularza, nie przypisuje zdjęć i nie uruchamia zapisu.

Administrator w **Ustawienia → Sloty** może wyłączyć **Pomoc i samouczek** dla całego panelu. W sekcji **Wskazówka i przykład** przy danym slocie może też dodać dwa teksty po maksymalnie 240 znaków. Są widoczne dla wszystkich użytkowników w oryginalnym języku. Kliknij wskazówkę na karcie slotu, aby otworzyć pełną treść. Po zapisaniu ustawień pozostali użytkownicy zobaczą zmiany po odświeżeniu panelu. Wyłączenie pomocy zachowuje wpisane teksty.

## Instalacja zależności

```powershell
python -m pip install -r requirements-web.txt
```

## Uruchomienie

Na Windows można użyć skryptów:

- `START_WEB.bat` - uruchamia panel, doinstalowuje brakujące zależności webowe, otwiera przeglądarkę i pokazuje adres LAN.
- `STOP_WEB.bat` - zatrzymuje panel uruchomiony na skonfigurowanym porcie.

Po potwierdzeniu zamknięcia w lokalnym menedżerze program kończy serwer panelu oraz kontrolowane procesy launchera. Jeżeli Windows nie zwolni portu, menedżer pozostaje otwarty i pokazuje błąd, aby można było ponowić zatrzymanie.

Ręczne uruchomienie backendu:

```powershell
python -m uvicorn picsyncra.web.app:app --host 0.0.0.0 --port 8000
```

Z innego komputera w tej samej sieci otwórz:

```text
http://IP_SERWERA:8000
```

Ustawienia są widoczne tylko dla użytkowników webowych z rolą `admin`.

## Kontrola zdjęć i warianty w WEB

Administrator włącza wybrane funkcje w **Ustawienia → Sloty**. Domyślnie wszystkie nowe reguły i widok wariantów są wyłączone. Wyczyszczenie pola lub wpisanie zera wyłącza dany limit. Po zmianie wspólnych ustawień odśwież panel na pozostałych stanowiskach.

- W **Kontroli jakości** danego slotu ustaw minimalną szerokość i wysokość w pikselach, zakres stosunku szerokości do wysokości, maksymalny rozmiar w KB i dopuszczalne formaty, np. `JPEG, PNG`. Opcjonalne kontrole rozmycia, jasności, marginesów i białego tła szacują jakość na miniaturze. Kontrola dotyczy wersji pliku dostępnej w slocie po ewentualnym przetworzeniu przy przesyłaniu. **Akceptuję** ukrywa uwagę do zmiany zdjęcia. Komunikat o błędzie odczytu oznacza, że ocena się nie udała.
- **Duplikaty zdjęć** porównują pliki i piksele w obrębie formularza. **Zostaw oba** ukrywa uwagę dla wskazanej pary. Dodatkowe podobieństwo po kompresji wymaga włączonego porównywania i ma domyślny próg 98%. Wyższy próg ogranicza liczbę propozycji. Przed włączeniem sprawdź różne kolory na własnych zdjęciach.
- **Ostrzeżenia produktu** obejmują EAN innego wpisu, zmianę modelu lub koloru bez zmiany zdjęć oraz usunięcie ostatniego zdjęcia. Każde można włączyć osobno. Panel korzysta z EAN formularza. Zapis lokalny dopuszcza pusty opcjonalny EAN, a Pimcore wymaga 13 cyfr. Reguły integracji i walidacja przesyłanych plików działają niezależnie od ostrzeżeń.
- Po wpisaniu nazwy i modelu wybierz **Warianty**. Wypełniony typ zawęża wyniki. Każdy zapisany produkt ma własny wiersz według `product_id`, również bez EAN. Miniatura i licznik obejmują lokalne zdjęcia. **FTP** i **SQL** pokazują ostatnie znane wyniki z bieżącej sesji panelu. Znak **?** oznacza brak informacji, a **brak** oznacza brak zdjęć w sprawdzonym źródle. Lista nie odpytuje integracji. **Wczytaj** otwiera wybrany wpis i pobiera jego dane. Jeśli masz niezapisane zmiany, panel zapyta przed ich zastąpieniem.

Analiza zdjęć działa w tle bez oczekiwania na OCR. Uwagi nie blokują zapisu ani nie dodają potwierdzenia. Można je zobaczyć tylko przed opuszczeniem formularza.

## Pliki z podobnych produktów

Panel sprawdza EAN z nazwy pliku i porównuje jego folder z folderem wynikającym z zapisanego wpisu. Pomija pliki bieżącego produktu, pliki bez odpowiadającego im wpisu i pliki z niewłaściwego folderu.

Administrator włącza wykrywanie w **Ustawienia -> Podobne produkty** i wybiera sloty, dla których panel ma proponować pliki. Wyszukiwanie obejmuje wyłącznie lokalne warianty koloru tego samego produktu. Plik jest proponowany tylko w slocie o tym samym numerze co w wariancie źródłowym. Jeśli slot jest zajęty lub ma już propozycję, kolejny plik jest pomijany. Propozycje nie są zapisywane ani wysyłane automatycznie.

Przy slocie znalezisko jest dostępne pod oznaczeniem **PODOBNE**, które przełącza podgląd na proponowany plik. Przycisk **Otwórz** otwiera aktualnie wybrane źródło podglądu. Dopiero **Wczytaj z podobnego** świadomie przyjmuje jeden plik do slotu; dopiero wtedy zostanie uwzględniony przy zwykłym zapisie lub przetwarzaniu produktu.

## Historia i obserwowalność administratora

Widok **Historia** pokazuje przebieg operacji produktu. Przycisk **Zmiany** otwiera bezpieczny podgląd wartości przed i po operacji, zmian plików, czasu wykonania oraz identyfikatora powiązanego zadania.

Administrator ma także widok **Logi** z kartami **Na żywo**, **Krytyczne**, **Błędy**, **Ostrzeżenia** i **Zadania**. Strumień na żywo obejmuje zdarzenia z ostatnich 24 godzin. Powiązane zdarzenia są grupowane w incydenty i zadania, a nieprzeczytane wpisy są sygnalizowane według najwyższego priorytetu: krytyczne, błędy, a następnie ostrzeżenia.

Karta incydentu pokazuje także ostatni stan jego powiadomienia e-mail: **Oczekuje**, **Wysłano**, **Fallback**, **Pominięto** albo **Błąd**. Po rozwinięciu widać wyłącznie kanał, czas lub kod próby, bezpieczny opis i liczbę odbiorców. Adresy odbiorców, treść wiadomości oraz dane konfiguracyjne nie są zwracane przez API logów. Nieudana wysyłka poczty nie zmienia ważności incydentu i nie zasłania pierwotnego błędu operacyjnego.

## Powiadomienia e-mail

Administrator konfiguruje pocztę w **Ustawienia -> Poczta**. Jedna konfiguracja przechowuje dwa możliwe kanały:

- **Microsoft Entra / Graph**: Tenant ID, Client ID, Client Secret oraz adres nadawcy (**Od**),
- **SMTP**: host, port, tryb połączenia `TLS`, `STARTTLS` albo `bez szyfrowania`, opcjonalny login i hasło oraz adres i nazwa nadawcy.

Należy wybrać kanał podstawowy. Opcjonalny fallback wykonuje najwyżej jedną natychmiastową próbę drugim kanałem, gdy kanał podstawowy jest niedostępny. Obie próby należą do tej samej logicznej wiadomości. Hasła i Client Secret są szyfrowane w istniejącej bazie SQLite i nie są odsyłane do przeglądarki.

Dla każdego poziomu **Informacja**, **Ostrzeżenie**, **Błąd** i **Krytyczny** dostępny jest osobny blok reguł. W każdym bloku można:

- włączyć lub wyłączyć wysyłanie,
- podać listę adresów rozdzielonych przecinkami,
- zaznaczyć wysłanie także do użytkownika powiązanego z incydentem, jeżeli jego konto ma uzupełniony adres e-mail.

Powtarzające się wystąpienia tego samego incydentu są grupowane, a kolejne powiadomienie może zostać utworzone najwcześniej po 15 minutach. Przycisk wysyłki testowej pozwala sprawdzić kanał podstawowy, Entra albo SMTP oraz opcjonalny fallback. Test nie tworzy incydentu ani trwałego zadania dostawy.

Integracja Graph korzysta z uprawnienia aplikacyjnego Microsoft Graph `Mail.Send`. W dzierżawie Microsoft Entra administrator musi nadać tej aplikacji zgodę administracyjną (**admin consent**), a skonfigurowany adres **Od** musi być skrzynką, z której aplikacja może wysyłać. Dla SMTP można użyć dowolnego dostawcy, między innymi firmowej poczty, Gmaila, Onetu lub O2. Dostawca może wymagać włączenia SMTP i wygenerowania osobnego hasła aplikacji zamiast zwykłego hasła do konta. Preferowane jest połączenie TLS albo STARTTLS; tryb bez szyfrowania powinien być używany wyłącznie w kontrolowanej sieci.

## Stan backendu w nagłówku

Obok nazwy aplikacji widoczny jest tekstowy stan backendu z kropką i medianą czasu odpowiedzi z pięciu ostatnich udanych pomiarów. Szczegóły po najechaniu, ustawieniu fokusu lub kliknięciu pokazują stan backendu, SQLite, procesora zadań oraz ostatni znany stan FTP, SQL, profili SQL i Pimcore. Panel pokazuje wyłącznie znormalizowane stany, bez ścieżek, sekretów i treści wyjątków.

- **Online**: lokalne komponenty odpowiadają prawidłowo, mediana jest poniżej 300 ms i brak stanu ograniczonego.
- **Wolno**: mediana wynosi co najmniej 300 ms albo któryś komponent ma stan ograniczony.
- **Krytyczny**: backend lub SQLite zgłasza problem albo mediana przekracza 1000 ms.
- **Offline**: trzy kolejne próby pobrania stanu zakończyły się błędem; szczegóły zachowują ostatni znany stan komponentów z poprzedniego udanego pomiaru.

Pomiar jest wykonywany co pięć sekund. Przeglądarka wstrzymuje go w ukrytej karcie i odświeża stan natychmiast po powrocie.

## Strefa czasu panelu

Administrator wybiera w **Ustawienia -> Aplikacja** jedną strefę czasu IANA wspólną dla całej instalacji. Wybrana globalna strefa czasu obowiązuje wszystkich użytkowników panelu, a bezpieczną wartością domyślną jest `UTC`. Przykładowa strefa `Europe/Warsaw` automatycznie stosuje czas standardowy i letni CET/CEST zgodnie z regułami IANA; administrator nie przełącza jej ręcznie przy zmianie czasu.

To ustawienie zmienia wyłącznie sposób prezentowania dat i godzin w panelu. Nie modyfikuje znaczników czasu przechowywanych w UTC, progów monitorowania ani kolejności zdarzeń.

## Zasoby backendu

Pod stanem backendu znajduje się kompaktowy wskaźnik odświeżany co pięć sekund. Pierwszy wiersz, **Zasoby systemu**, pokazuje CPU, RAM i aktywność dysku całego hosta: procent czasu obsługi operacji I/O, nie stopień zapełnienia przestrzeni dyskowej. Drugi wiersz pokazuje łączne CPU, RAM i transfer dyskowy I/O bieżącego procesu backendu oraz, wyłącznie podczas ograniczonego testu rzeczywistego, zarejestrowanego pomocniczego procesu testowego. Nie obejmuje dowolnego drzewa procesów potomnych. Szczegóły zawierają też liczbę aktywnych i oczekujących zadań i klientów. **Aktywni w ostatnich 3 min** to liczba rozpoznanych klientów panelu, którzy w tym okresie wykonali obsłużone żądanie HTTP; nie oznacza liczby jednocześnie otwartych połączeń ani obecnie zalogowanych osób.

Administrator może w **Ustawienia -> Monitor** ukryć sam wskaźnik oraz ustawić progi CPU, RAM i I/O backendu. Metryki hosta służą wyłącznie do diagnozy; progi i alerty dotyczą wyłącznie metryk backendu. Domyślne progi to odpowiednio 25%, 20% i 8 MiB/s; dopuszczalne zakresy to 10–90%, 1–90% i 1–256 MiB/s. Przekroczenie oznacza wartość większą od progu. Pierwsze przekroczenie jest widoczne jako **Alarm oczekujący (1. próbka)**. Dopiero gdy monitor zobaczy przekroczenie w dwie kolejne próbki, etap zmienia się na **Alarm aktywny (2 próbki)**, alarm zostaje zatrzaśnięty i powstaje incydent `backend.resource_high`; pojedynczy skok nie tworzy incydentu. Zatrzask zapobiega powtarzaniu tego samego alertu podczas ciągłego przeciążenia i jest zwalniany po dwóch kolejnych próbkach na poziomie nieprzekraczającym progu.

Wartość **brak danych** oznacza, że dany licznik nie jest dostępny; dotyczy to w szczególności licznika aktywności dysku podczas jego rozgrzewania albo gdy Windows nie udostępnia poprawnego odczytu. Brak wartości nie jest zerem ani informacją o wolnej przestrzeni. Przerywa rozpoczętą serię wysokich albo normalnych próbek, ale sama nie tworzy ani nie zwalnia zatrzaśniętego alertu. API udostępnia tylko dozwolone, znormalizowane metryki i krótki powód niedostępności. Nie zwraca ścieżek katalogów tymczasowych, sekretów ani treści wyjątków.

Testy monitora wymagają autoryzacji administracyjnej:

- **Bezpieczna symulacja** nie obciąża zasobów i nie tworzy incydentu. Zapisuje wyłącznie informacyjne zdarzenie testowe z bezpiecznym, bieżącym obrazem metryk i zwraca pomyślny wynik trybu `safe` tylko po trwałym zapisie tego zdarzenia. Brak zapisu zwraca `persistence_failed`.
- **Test rzeczywisty** uruchamia osobno kontrolowane obciążenie CPU, RAM albo dysku. W danej chwili może działać tylko jeden test. Trwa najwyżej około 20 sekund i używa procesu roboczego z twardymi limitami 25% CPU, 256 MiB RAM i 128 MiB danych dyskowych. Na czas testu monitor wyznacza osobny, osiągalny próg z bieżącej wartości i bezpiecznego limitu testu; nie zmienia zapisanego progu produkcyjnego, więc jego normalna wartość nie blokuje CPU ani RAM. Wytworzone obciążenie obserwuje normalny, pięciosekundowy próbnik i ocenia ten sam detektor progów co podczas zwykłej pracy. Sam endpoint testowy nie tworzy incydentu. Błąd procesu roboczego jest zapisywany jako zdarzenie `backend.resource_test_failed` i przekazywany do mechanizmu powiadomień, ale odpowiedź API nie zawiera ścieżki, sekretu ani tracebacku. Po każdym wyniku monitor próbuje zatrzymać proces i usunąć katalog `picsyncra_resource_test_*`; gdy sprzątanie się powiedzie, rejestracja testu jest zwalniana. Wynik `cleanup_failed` oznacza, że monitor zachowuje rezerwację procesu lub katalogu i blokuje następny test rzeczywisty, dopóki późniejsze zatrzymanie lub ponowiona próba sprzątania nie zakończy się powodzeniem. Sprzątanie nie jest więc gwarantowane przy każdym wyniku.

Wynik testu rzeczywistego rozróżnia wykryte przekroczenie, brak wykrycia, błąd trwałego zapisu zdarzenia (`persistence_failed`), błąd uruchomienia lub wykonania, przekroczenie czasu, anulowanie i błąd sprzątania. Wynik **wykryto** oraz alert pojawiają się tylko wtedy, gdy detektor zwykłego próbnika sam zarejestruje rzeczywiste przekroczenie progu backendu w dwie kolejne próbki i trwale zapisze normalne zdarzenie `backend.resource_high`.

## Diagnostyka OCR

W `Ustawienia > OCR` tester łączy wynik szybkiego modelu z wynikiem dokładnego
modelu dla tego samego wycinka. Dwie kolumny są widoczne podczas skanowania i
po jego zakończeniu. Po najechaniu wiersza widoczne są surowe odczyty, pola,
pewności, przyczyna decyzji i czasy etapów.

Próg dokładnego skanowania ma zakres 0-100 i działa jako `pewność <= próg`.
Domyślne `99` pomija tylko odczyty 100%; `100` skanuje wszystkie wycinki.
Porównanie OCR zachowuje części dziesiętne i uznaje `23,4` oraz `23.4` za tę
samą wartość. Wycinek dokładnego modelu powstaje z pola szybkiego modelu,
z symetrycznym marginesem 25% dłuższego boku (minimum 8 px, maksimum 64 px).

### Kolejka dopracowywania OCR

Kolejka jest widoczna bezpośrednio pod zwykłą kolejką po lewej stronie głównego
widoku. Pokazuje najwyżej pięć pozycji: sam wycinek i wynik OCR; licznik
`+N kolejnych` informuje o dalszych zadaniach. Ukończony wynik oraz jego
pomocniczy wycinek są usuwane po 10 sekundach, więc nie zalegają w panelu ani
w cache. Wycinek zawiera dodatkowe 8 px kontekstu z każdej strony, gdy pozwala
na to granica obrazu, a miniatura zachowuje proporcje bez przycinania.

Administrator widzi tę kolejkę zawsze. W `Ustawienia > OCR` może włączyć
widoczność także zwykłym użytkownikom. Samo przeglądanie danych, ustawień,
Pimcore, logów i statusów nie zatrzymuje pracy kolejki. Bezczynność resetują
wyłącznie upload lub zastąpienie zdjęcia, przeniesienie albo zamiana slotów,
usunięcie slotu, `Synchronizuj`/`Aktualizuj` i rozpoczęcie wczytywania produktu
lub jego zdjęć. Usunięcie slotu anuluje oczekujące wycinki tego samego obrazu.

## Bezpieczeństwo LAN

Panel jest przeznaczony do zaufanej sieci LAN albo VPN. Nie wystawiaj tego panelu bezpośrednio do publicznego internetu bez dodatkowej warstwy zabezpieczeń, aktualizacji haseł, kontroli dostępu i przeglądu konfiguracji serwera.

## Zrzuty ekranu

<img width="1912" height="922" alt="Panel webowy" src="https://github.com/user-attachments/assets/1cdeae0d-db34-488f-9565-ad791805cf83" />

<img width="1912" height="922" alt="Panel webowy" src="https://github.com/user-attachments/assets/6f66ecca-6e23-40c5-a46e-63693d1eea40" />

<img width="1283" height="631" alt="Panel webowy" src="https://github.com/user-attachments/assets/e7a44084-5694-4968-a632-6465818b65f2" />

<img width="1275" height="864" alt="Panel webowy" src="https://github.com/user-attachments/assets/613d7141-305a-436c-a7fd-32f72fbdd50e" />

<img width="1272" height="307" alt="Panel webowy" src="https://github.com/user-attachments/assets/24eabef8-57e5-431a-9945-52e14d0eb63b" />

<img width="1249" height="362" alt="Panel webowy" src="https://github.com/user-attachments/assets/16118148-3323-4868-8038-75825fbfa1ca" />

## Cofanie zmian w slotach WEB

Kliknij ↶ w prawym dolnym rogu zdjęcia lub pustego slotu po usunięciu. Zamianę lub przeniesienie cofniesz jednym kliknięciem. Gdy przycisk jest nieaktywny, jego opis wskaże slot z nowszą zmianą. Historia znika po zmianie produktu, wyczyszczeniu formularza lub przyjęciu zadania przez kolejkę. Błąd zgłoszenia zachowuje historię. Administrator ustala limit w ustawieniach slotów (domyślnie 20 operacji na formularz, 0 wyłącza, maksymalnie 100).

### Wklejanie zdjęcia

Kliknij podgląd slotu lub przejdź do niego klawiszem Tab i wklej jeden obraz (Ctrl+V). Obraz zastępuje zawartość wskazanego slotu. Możesz to cofnąć przyciskiem ↶. Jeśli przeglądarka nie przekazuje obrazu, przeciągnij plik lub użyj przycisku wyboru pliku. Administrator może wyłączyć wklejanie w ustawieniach slotów.

### Lupa

Włącz Lupę nad slotami, wybierz opóźnienie (150, 400 lub 800 ms) i powiększenie (2×, 3× lub 4×). Zatrzymaj kursor nad zdjęciem. Przeciąganie lub opuszczenie podglądu zamyka lupę. Domyślnie jest wyłączona. Na gałęzi etapu 2 ustawienia są lokalne dla konta w przeglądarce. Bez logowania obowiązują w tej przeglądarce.

## Równoczesna edycja

W ustawieniach bezpieczeństwa administrator wybiera tryb wyłączony (domyślny), informację lub ostrzeżenie. Panel porównuje pola zapisanego produktu z wczytanym wpisem oraz wykrywa inne karty z tym samym ID. Sprawdza je co 20 sekund i przed wysłaniem. Zamknięcie karty lub zmiana produktu zwalnia obecność. Po utracie sieci wygasa ona po trzech minutach. Sama obecność drugiej karty nie blokuje zapisu. W trybie ostrzeżenia, jeśli pola wpisu uległy zmianie, można kontynuować zapis lub wrócić do formularza. Zmiany samej zawartości zdjęć nie są wykrywane przez tę kontrolę.

## Powiadomienia o zadaniach

Dzwonek pokazuje do 50 wyników bieżącego konta, najpierw nieprzeczytane. Błędy jednego zadania są zgrupowane. Kliknij ID produktu, by go wczytać, lub wybierz „Oznacz jako przeczytane”. Stan odczytu pozostaje po ponownym logowaniu. Administrator może wyłączyć gromadzenie i wyświetlanie nowych wyników w ustawieniach bezpieczeństwa. Zapisane wyniki pozostają w bazie.

## Ponawianie z powiadomień

Wybierz „Sprawdź FTP” lub „Sprawdź SQL”. Po weryfikacji możesz ponowić konkretny etap. Dzwonek pokaże wynik. Administrator może wyłączyć tę funkcję w ustawieniach bezpieczeństwa.

- FTP sprawdza aktualny katalog na serwerze. Wysyła tylko brakujące pliki bez potwierdzonego sukcesu. Istniejące pliki, w tym potencjalnie niepełne, wymagają sprawdzenia przez operatora. Błąd odczytu katalogu uniemożliwia ponowienie.
- SQL można ponowić dla zdjęć, gdy błąd wystąpił przed pierwszą próbą zapisu. Panel nie powtarza usuwania ani poleceń o nieznanym wyniku.
- Zmiana produktu, zdjęcia, konfiguracji celu lub uprawnień może uniemożliwić ponowienie. Dwukrotne zgłoszenie tego samego etapu wskazuje jedno zadanie. Po restarcie panel wznawia oczekujące ponowienia. Jeśli wysyłka już się rozpoczęła, informuje o niepewnym wyniku i nie wysyła automatycznie po raz drugi.

### Wersje robocze WEB

Administrator włącza szkice w ustawieniach przetwarzania. Domyślne opóźnienie wynosi 3 s, czas przechowania 14 dni, a wspólny limit 2048 MiB. Poczekaj na komunikat „Szkic zapisany” przed zamknięciem okna. Przesyłane zdjęcia trafią do szkicu po zakończeniu przesyłania. Szkic nie uruchamia publikacji.

Po zalogowaniu wybierz Przywróć, Później lub Odrzuć. Przycisk Szkice otwiera listę ponownie. Konflikt wersji pozostawia kopię. Udane zadanie bez ostrzeżeń usuwa jedynie przesłaną wersję. Wyłączenie funkcji zachowuje dane. Przy ponownym włączeniu obowiązuje okres przechowania. Przy wykonywaniu kopii zapasowej uwzględnij też web-continuity.sqlite w katalogu danych przy zatrzymanym serwerze.

### Kosz w historii zmian

Administrator włącza ochronę w przetwarzaniu i ustawia retencję oraz limit (domyślnie 30 dni i 10 240 MiB). Przy braku miejsca na kopię zapis zostaje zatrzymany. Kosz obejmuje pliki lokalne zmienione przez WEB od włączenia ochrony. Nie obejmuje archiwalnych operacji ani zdjęć dostępnych wyłącznie na FTP. Opcja Przywróć lokalnie zachowuje bieżący plik w koszu i nie uruchamia synchronizacji. Sprawdź zdjęcie przed osobną synchronizacją produktu.

W koszu zaznacz kopie ręcznie albo odfiltruj identyfikator produktu, operację, użytkownika lub zakres dat i wybierz Zaznacz widoczne. Wybierz po jednej wersji każdego pliku. Podgląd konfliktów zapisuje listę bez zmiany zdjęć. Wznów ją w sekcji Raporty i wznawianie. Zamknięcie okna zatrzymuje partię po bieżącym pliku. Konflikty pozostawiają nowszą wersję bez zmian. Raporty są przechowywane przez czas ustawiony dla kosza.
