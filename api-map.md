# SuperETKA API Map

**Базовый URL:** `https://superetka.com`
**Дата разведки:** 2026-03-08
**Тестовый VIN:** `WVWZZZAUZJP580559` (Golf Variant 1.4 TSI, 2018)

---

## Два интерфейса

Сайт предоставляет два интерфейса:

1. **WAP (мобильный)** — `/etka/wap.php` — простой HTML, не требует JS, идеален для парсинга
2. **Full ETKA** — `/etka/` (AJAX) — возвращает JSON с HTML-фрагментами, сложный JS-интерфейс

**Рекомендация для парсера: использовать WAP-интерфейс** — структура проще, парсится регулярками/BeautifulSoup, все данные доступны.

---

## Сессия

| Параметр | Значение |
|----------|----------|
| Cookie | `PHPSESSID` |
| Max-Age | `9999999` (~116 дней) |
| Domain | `.superetka.com` |
| Path | `/` |
| Авторизация | Только cookie, заголовок Authorization не используется |
| Продление | Отдельного endpoint нет; сессия обновляется при любом запросе |

**Важно:** без User-Agent сайт возвращает `403 Forbidden`. Обязательно передавать браузерный UA.

---

## Эндпоинты WAP-интерфейса (рекомендуемый)

Все запросы — `GET` к `/etka/wap.php` с параметрами в query string, кроме логина.

| # | Действие | Метод | URL | Параметры | Формат ответа |
|---|----------|-------|-----|-----------|---------------|
| 1 | Получить сессию | GET | `/etka/wap.php` | — | Set-Cookie: PHPSESSID=...; форма логина |
| 2 | Логин | POST | `/ajax/ajax.php` | `cat=auth`, `lang=`, `lgn=<email>`, `pwd=<пароль>`, `tkn=` | Тело: `1` = успех, иначе числовой код ошибки |
| 3 | Домашняя VIN | GET | `/etka/wap.php` | `vin=<VIN>` | HTML: ссылки на info, mainGrs, spareDetails |
| 4 | Информация об авто + PR-коды | GET | `/etka/wap.php` | `cat=info`, `vin=<VIN>` | HTML-таблица: модель, двигатель, КП, PR-коды |
| 5 | Главные группы | GET | `/etka/wap.php` | `cat=mainGrs`, `vin=<VIN>` | HTML: 10 групп (0–9) со ссылками |
| 6 | Подгруппы | GET | `/etka/wap.php` | `cat=subGrs`, `mainGr=<0-9>`, `vin=<VIN>` | HTML-таблица: код, название, двигатель, совместимость |
| 7 | Таблица запчастей | GET | `/etka/wap.php` | `cat=details`, `mainGr=<N>`, `subGr=<ID>`, `vin=<VIN>` | HTML-таблица: позиция, артикул, описание, кол-во, PR-условие, совместимость |
| 8 | Изображение узла | GET | `/etka/wap.php` | `cat=imageGen`, `marke=VW`, `mainGr=<N>`, `subGr=<ID>`, `image=<ID>`, `zoom=1`, `vin=<VIN>` | PNG-изображение |
| 9 | Запчасти для ТО (категории) | GET | `/etka/wap.php` | `cat=spareDetails`, `vin=<VIN>` | HTML: service parts / wear parts |
| 10 | Запчасти для ТО (группа) | GET | `/etka/wap.php` | `cat=spareGroup`, `vin=<VIN>`, `spare=<1\|2>`, `spareGroup=<КОД>` | HTML-таблица: артикул, описание, производитель, кол-во |
| 11 | С фильтром совместимости | GET | `/etka/wap.php` | `cat=subGrs`, `mainGr=<N>`, `vin=<VIN>`, `comp=1` | HTML — то же, но показывает только совместимые |

---

## Эндпоинты Full ETKA (AJAX, справочно)

Все запросы — `GET` к `/etka/` с `cat=ajax*` параметрами. Требуют заголовок `X-Requested-With: XMLHttpRequest`.

| Действие | Параметры `cat=` | Дополнительные параметры | Ответ |
|----------|------------------|--------------------------|-------|
| Проверка VIN | `getStateVin` (на `/ajax.php`) | `vin` | Числовой код: `0`=OK, `13`=нет подписки |
| Выбор модели VIN | `ajaxSelectVinModel` | `vin`, `lang` | JSON: `{marke, model, year, market, vin, kat}` |
| Главные группы | `ajaxShowMainGr` | `marke, market, lang, model, year, vin` | JSON: `{rightTable: "<HTML>", mainGr: "<options>", kat: "132"}` |
| Подгруппы | `ajaxSubGr` | `marke, market, lang, model, year, mainGr, vin` | JSON: `{rightTable, options, options2, imgTable}` |
| Узел с деталями | `ajaxShowSubGr` | `marke, market, lang, model, year, mainGr, subGr, vin` | HTML (34KB): изображение + карта + таблица деталей |
| PR-коды | `ajaxPR` | `marke, katalog, detail, group, year1, vin` | HTML с PR-описаниями |
| CarPort (доп. данные) | `ajaxGetCarPort` | `vin` | HTML |
| CarPort PO | `ajaxGetCarPortPO` | `vin` | HTML |
| История | `ajaxHistoryData` | `marke, market, lang, model, year, historyGr` | HTML |
| Стандартные детали | `ajaxStandartParts` | `marke, market` | HTML |
| Корзина | `ajaxBasketAddItem` | `detail, qty, vin` | HTML |
| Поиск по Sales Code | `ajaxSc` | `sc` | HTML |

---

## Формат PR-условий в таблице запчастей

### В WAP-интерфейсе (`cat=details`)

PR-условие — 6-я ячейка `<td>` в строке таблицы:

```html
<span class="href" onclick="showPageMsp(&quot;&quot;,&quot;CHP;G1C&quot;)">CHPA<br>PR:G1C</span>
```

**Структура:**
- Видимый текст: `CHPA\nPR:G1C` (код двигателя + PR-код через `<br>`)
- Данные в `onclick`: `"CHP;G1C"` — точка с запятой как разделитель
- Может быть несколько PR: `"CHP;G1C"` → двигатель `CHP*` + PR `G1C`
- Формат — **строка**, не массив

### Пример строки таблицы запчастей (WAP):

```
| Позиция | Артикул     | Описание               | Доп.инфо | Кол-во | PR-условие      | Совместимо |
|---------|-------------|------------------------|----------|--------|-----------------|------------|
| 1       | 04E100033B  | Base engine             |          | 1      | CHPA  PR:G1C    | Совместимо |
| 2       | 06B105313D  | needle bearing          | 15X21... | 1      | PR:G1C          | Совместимо |
```

---

## Коды ошибок логина

| Код | Значение |
|-----|----------|
| 1 | Успешный вход |
| 2 | Аккаунт заблокирован |
| 3 | Ошибка авторизации |
| 5 | Введите email |
| 6 | Пользователь не найден |
| 7 | Ссылка для сброса пароля отправлена |

## Коды ошибок VIN (getStateVin)

| Код | Значение |
|-----|----------|
| 0 | OK, VIN декодирован |
| 1 | VIN пустой |
| 2 | VIN некорректный |
| 5 | VIN не существует |
| 9 | Нет свободных обработчиков |
| 13 | Требуется подписка |
| 16 | Дневной лимит исчерпан |
| 17 | Не удалось получить VIN |

---

## Цепочка вызовов для парсера (WAP)

```
1. GET /etka/wap.php                        → получить PHPSESSID
2. POST /ajax/ajax.php (cat=auth)           → логин (ответ "1")
3. GET /etka/wap.php?cat=info&vin=<VIN>     → данные авто + все PR-коды
4. GET /etka/wap.php?cat=mainGrs&vin=<VIN>  → 10 главных групп
5. GET /etka/wap.php?cat=subGrs&mainGr=1&vin=<VIN>     → подгруппы
6. GET /etka/wap.php?cat=details&mainGr=1&subGr=3696&vin=<VIN>  → запчасти + PR
```

---

## Примеры реальных ответов

См. файлы в папке `raw/`:
- `raw/01_login_response.txt` — ответ логина
- `raw/02_vin_home.html` — домашняя страница VIN
- `raw/03_vehicle_info.html` — информация об авто + PR-коды
- `raw/04_main_groups.html` — главные группы
- `raw/05_sub_groups.html` — подгруппы (Engine)
- `raw/06_parts_table.html` — таблица запчастей с PR-условиями
- `raw/07_spare_details.html` — запчасти для ТО
- `raw/08_spare_group.html` — конкретная группа ТО (свечи)
- `raw/09_full_etka_mainGr.json` — AJAX: главные группы (JSON)
- `raw/10_full_etka_subGr.html` — AJAX: узел с деталями (HTML)
