# Pico W Dual Clock: Santa & Flip

[Polski](#polski) | [English](#english)

<a id="polski"></a>

## Polski

Dwa zegary w jednym urządzeniu: animowany zegar z pomocnikami Mikołaja i klasyczny zegar klapkowy w stylu retro. Działają na Raspberry Pi Pico W z ekranem Waveshare Pico-ResTouch-LCD-2.8 (320×240). Dotknięcie ekranu przełącza wygląd. Całość jest napisana w MicroPythonie i nie wymaga zewnętrznych bibliotek.

### Wygląd zegara

#### Zegar klapkowy (`flip.py`)

To najbardziej efektowna część projektu: mały ekran udaje mechaniczny zegar biurkowy sprzed lat.

- **Dwie duże, czarne karty** pokazują godziny i minuty. Białe, zaokrąglone cyfry mają 100 pikseli wysokości, więc czas dobrze widać z daleka.
- **Opadająca klapka** robi największe wrażenie. Przy zmianie minuty górna połówka karty przyspiesza i opada, a dolna rozwija się i łagodnie wyhamowuje. Ruch trwa 2,5 sekundy, a jaśniejszy odcień klapki i linia zawiasu dodają mu głębi.
- **Chromowana konstrukcja** ma cieniowany słupek, wsporniki, boczne pokrętła i kopułową podstawę. Przejścia szarości dają złudzenie polerowanego metalu.
- **Dyskretne dodatki** nie odciągają uwagi od godziny. U góry jest data i kwadracik stanu Wi-Fi, w lewym dolnym rogu sekundy, a w prawym temperatura.

Czarne tło, biel cyfr i chrom tworzą spójną, elegancką całość, która dobrze wygląda na biurku także po świętach.

#### Zegar z pomocnikami Mikołaja (`santa.py`)

Ten zegar uruchamia się jako pierwszy. Pod koniec każdej minuty na ekran wchodzą małe postacie w czerwonych czapkach, wspinają się po wysuwanych drabinach i przenoszą segmenty cyfr, aż powstanie nowa godzina. W tle pada śnieg, po podłodze spaceruje reszta ekipy, a tęczowy pasek pod nagłówkiem wydłuża się co 10 sekund.

### Pliki

| Plik | Rola | Korzysta z |
|---|---|---|
| `main.py` | Start programu i przełączanie zegarów | `core.py`, `santa.py`, `flip.py` |
| `core.py` | Wspólna obsługa sprzętu, sieci i czasu | `secrets.py` |
| `santa.py` | Zegar 1: pomocnicy Mikołaja | `core.py` |
| `flip.py` | Zegar 2: klapki retro | `core.py` |
| `secrets.py` | Dane sieci Wi-Fi, tworzysz go samodzielnie | – |

#### `main.py`

Pico uruchamia ten plik automatycznie po włączeniu zasilania. Program łączy się z Wi-Fi, pobiera czas i ładuje pierwszy zegar z listy `CLOCKS`. Potem w pętli pilnuje synchronizacji, sprawdza dotyk i rysuje kolejne klatki aktywnego zegara.

#### `core.py`

Fundament projektu. Zawiera:

- definicje pinów i sterownik ekranu ST7789,
- wykrywanie dotyku,
- połączenie z Wi-Fi i synchronizację NTP: co godzinę, a przed pierwszym sukcesem co 30 sekund,
- przeliczanie na czas polski, z automatyczną zmianą na letni i zimowy,
- wspólne funkcje rysujące, między innymi `text2()`, `clear()` i `message()`.

#### `santa.py`

Cała logika zegara świątecznego: układ siedmiosegmentowych cyfr, plan ruchu postaci, drabiny, śnieg, spacerująca ekipa i pasek postępu.

#### `flip.py`

Cała logika zegara klapkowego: chromowana scena, cyfry, animacja klapek, data, sekundy i odczyt temperatury. Najważniejsze ustawienia są na początku pliku:

- `FLIP_MS`: czas obrotu klapki w milisekundach,
- `CLOCK_24H`: `False` włącza tryb 12-godzinny z AM/PM,
- `DEMO`: `True` włącza przyspieszony pokaz, w którym minuta zmienia się co 5 sekund.

### Zależności między plikami

```mermaid
graph TD
    main[main.py] --> core[core.py]
    main -->|ładuje jeden naraz| santa[santa.py]
    main -->|ładuje jeden naraz| flip[flip.py]
    santa --> core
    flip --> core
    core --> secrets[secrets.py]
```

- `santa.py` i `flip.py` nie wiedzą o sobie nawzajem, więc jeden można zmieniać bez ruszania drugiego.
- `core.py` nie zależy od żadnego zegara. Błąd w tym pliku zatrzyma jednak cały projekt.
- W pamięci działa tylko jeden zegar. Przy przełączaniu `main.py` zatrzymuje poprzedni, zwalnia RAM i ładuje następny.

Każdy zegar udostępnia te same trzy funkcje:

| Funkcja | Zadanie |
|---|---|
| `start()` | Przygotowuje bufory i rysuje scenę |
| `step(tk)` | Wykonuje jeden krok animacji |
| `stop()` | Zwalnia pamięć |

Aby dodać trzeci zegar, utwórz plik z tymi funkcjami i dopisz jego nazwę do `CLOCKS` w `main.py`.

### Uruchomienie

1. Wgraj MicroPython na Raspberry Pi Pico W i nałóż płytkę na moduł ekranu.
2. Utwórz plik `secrets.py`:

   ```python
   NETWORKS = [
       ("nazwa_sieci", "haslo"),
   ]
   ```

3. Skopiuj wszystkie pięć plików `.py` do głównego katalogu Pico, na przykład w Thonny.
4. Uruchom Pico ponownie. Po połączeniu z siecią pojawi się zegar z pomocnikami Mikołaja.

**Nie publikuj `secrets.py`.** Dodaj go do `.gitignore`, bo zawiera hasło do Wi-Fi.

### Piny

| Funkcja | GPIO |
|---|---|
| SPI1 SCK / MOSI / MISO | 10 / 11 / 12 |
| Ekran CS / DC / RST / podświetlenie | 9 / 8 / 15 / 13 |
| Dotyk CS / IRQ | 16 / 17 |
| Karta SD CS (nieużywana) | 22 |

### Dobrze wiedzieć

- Temperatura pochodzi z czujnika wewnątrz układu Pico, więc zwykle jest wyższa niż w pokoju.
- Kwadracik Wi-Fi jest zielony po połączeniu i bursztynowy bez połączenia.
- Po utracie sieci zegar liczy czas dalej, ale po restarcie znów potrzebuje internetu.
- Podczas synchronizacji animacja może się na chwilę zatrzymać.

### Inspiracja

Zegar z pomocnikami Mikołaja powstał na bazie pomysłu z projektu [SegmentCrew](https://github.com/pcupit/SegmentCrew) dla ESP32, udostępnionego na licencji MIT.

---

<a id="english"></a>

## English

Two clocks in one device: an animated clock run by Santa's helpers and a classic retro flip clock. They run on a Raspberry Pi Pico W with a Waveshare Pico-ResTouch-LCD-2.8 display (320×240). Tap the screen to switch between them. Everything is written in MicroPython and needs no external libraries.

### How the clock looks

#### Flip clock (`flip.py`)

This is the most striking part of the project: a small screen that passes for a vintage mechanical desk clock.

- **Two large black cards** show the hours and minutes. The rounded white digits are 100 pixels tall, so the time is easy to read from a distance.
- **The falling flap** steals the show. When the minute changes, the top half of the card speeds up as it drops, then the bottom half unfolds and eases to a stop. The move takes 2.5 seconds, and a lighter flap and a hinge line give it depth.
- **The chrome stand** has a shaded post, brackets, side knobs and a domed base. Graded greys create the illusion of polished metal.
- **Subtle extras** leave the focus on the time. The date and a Wi-Fi status square sit at the top, seconds in the bottom left corner and temperature in the bottom right.

The black background, white digits and chrome come together in a clean, elegant design that looks good on a desk long after the holidays.

#### Santa's helpers clock (`santa.py`)

This clock starts first. Towards the end of each minute, tiny figures in red hats walk in, climb extending ladders and carry digit segments around until the new time is built. Snow falls in the background, the rest of the crew strolls along the floor, and a rainbow bar below the header grows every 10 seconds.

### Files

| File | Role | Uses |
|---|---|---|
| `main.py` | Starts the program and switches clocks | `core.py`, `santa.py`, `flip.py` |
| `core.py` | Shared hardware, network and time handling | `secrets.py` |
| `santa.py` | Clock 1: Santa's helpers | `core.py` |
| `flip.py` | Clock 2: retro flip cards | `core.py` |
| `secrets.py` | Wi-Fi credentials, which you create yourself | – |

#### `main.py`

The Pico runs this file automatically at power-up. It connects to Wi-Fi, fetches the time and loads the first clock in the `CLOCKS` list. It then loops, keeping the time in sync, checking for touch and drawing the active clock frame by frame.

#### `core.py`

The foundation of the project. It contains:

- pin definitions and the ST7789 display driver,
- touch detection,
- the Wi-Fi connection and NTP sync: hourly, or every 30 seconds until the first success,
- conversion to Polish local time, with automatic daylight saving changes,
- shared drawing functions, including `text2()`, `clear()` and `message()`.

#### `santa.py`

All the logic of the holiday clock: seven-segment digit layout, movement planning, ladders, snow, the strolling crew and the progress bar.

#### `flip.py`

All the logic of the flip clock: chrome scene, digits, flap animation, date, seconds and temperature reading. The main settings are at the top of the file:

- `FLIP_MS`: flip duration in milliseconds,
- `CLOCK_24H`: `False` enables 12-hour mode with AM/PM,
- `DEMO`: `True` enables a sped-up demo in which the minute changes every 5 seconds.

### How the files depend on each other

```mermaid
graph TD
    main[main.py] --> core[core.py]
    main -->|loads one at a time| santa[santa.py]
    main -->|loads one at a time| flip[flip.py]
    santa --> core
    flip --> core
    core --> secrets[secrets.py]
```

- `santa.py` and `flip.py` know nothing about each other, so you can change one without touching the other.
- `core.py` does not depend on either clock. An error in this file, however, stops the whole project.
- Only one clock is active in memory. When switching, `main.py` stops the previous one, frees RAM and loads the next.

Each clock provides the same three functions:

| Function | Purpose |
|---|---|
| `start()` | Prepares buffers and draws the scene |
| `step(tk)` | Runs one animation step |
| `stop()` | Frees memory |

To add a third clock, create a file with these functions and add its name to `CLOCKS` in `main.py`.

### Getting started

1. Install MicroPython on the Raspberry Pi Pico W and plug the board into the display module.
2. Create `secrets.py`:

   ```python
   NETWORKS = [
       ("network_name", "password"),
   ]
   ```

3. Copy all five `.py` files to the root directory of the Pico, for example with Thonny.
4. Restart the Pico. Once it is online, the Santa's helpers clock appears.

**Do not publish `secrets.py`.** Add it to `.gitignore`, because it contains your Wi-Fi password.

### Pins

| Function | GPIO |
|---|---|
| SPI1 SCK / MOSI / MISO | 10 / 11 / 12 |
| Display CS / DC / RST / backlight | 9 / 8 / 15 / 13 |
| Touch CS / IRQ | 16 / 17 |
| SD card CS (unused) | 22 |

### Good to know

- The temperature comes from the sensor inside the Pico's chip, so it usually reads higher than the room.
- The Wi-Fi square is green when connected and amber when not.
- If the network drops, the clock keeps time, but it needs internet again after a restart.
- The animation may pause briefly during a time sync.

### Inspiration

The Santa's helpers clock is based on the idea behind [SegmentCrew](https://github.com/pcupit/SegmentCrew) for ESP32, released under the MIT licence.
