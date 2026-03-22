"""HTTP-клиент к WAP-интерфейсу superetka.com с парсингом HTML."""

import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://superetka.com"
WAP_URL = f"{BASE_URL}/etka/wap.php"
AJAX_URL = f"{BASE_URL}/ajax/ajax.php"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


class SuperETKAClient:
    def __init__(self, email: str, password: str):
        self.email = email
        self.password = password
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        })
        self._logged_in = False
        self._vehicle_pr_cache: dict[str, set[str]] = {}
        self._main_groups_cache: dict[str, list[dict]] = {}
        self._sub_groups_cache: dict[tuple[str, str], list[dict]] = {}

    def _ensure_session(self):
        """Lazy login: авторизуемся при первом запросе, переиспользуем сессию."""
        if self._logged_in:
            return
        # Получаем PHPSESSID
        self.session.get(WAP_URL)
        # Логин
        resp = self.session.post(AJAX_URL, data={
            "cat": "auth",
            "lang": "",
            "lgn": self.email,
            "pwd": self.password,
            "tkn": "",
        })
        if resp.text.strip() != "1":
            raise RuntimeError(f"Ошибка авторизации SuperETKA: код {resp.text.strip()}")
        self._logged_in = True

    def _get(self, params: dict) -> BeautifulSoup:
        """GET-запрос к WAP с автоматическим перелогином при необходимости."""
        self._ensure_session()
        resp = self.session.get(WAP_URL, params=params)
        # Если редирект на логин — перелогиниваемся
        if resp.status_code == 403 or "cat=auth" in resp.url:
            self._logged_in = False
            self._ensure_session()
            resp = self.session.get(WAP_URL, params=params)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")

    def get_vehicle_info(self, vin: str) -> dict:
        """Информация об авто и PR-коды.

        Возвращает:
            {
                "vehicle_info": [{"label": ..., "value": ...}, ...],
                "pr_codes": [{"label": ..., "code": ..., "description": ...}, ...]
            }
        """
        soup = self._get({"cat": "info", "vin": vin})
        table = soup.find("table", attrs={"border": "1"})
        if not table:
            return {"vehicle_info": [], "pr_codes": []}

        vehicle_info = []
        pr_codes = []
        in_pr = False

        for tr in table.find_all("tr"):
            tds = tr.find_all("td")
            if not tds:
                continue

            # Разделитель PR-секции
            if len(tds) == 1 and tds[0].get("colspan"):
                text = tds[0].get_text(strip=True)
                if text.startswith("PR"):
                    in_pr = True
                    continue

            if not in_pr:
                # Поля авто: label | value (colspan=2)
                if len(tds) >= 2:
                    label = tds[0].get_text(separator=" ", strip=True)
                    value = tds[1].get_text(separator=" ", strip=True)
                    vehicle_info.append({"label": label, "value": value})
            else:
                # PR-коды: label | code | description
                if len(tds) >= 3:
                    pr_codes.append({
                        "label": tds[0].get_text(separator=" ", strip=True),
                        "code": tds[1].get_text(strip=True),
                        "description": tds[2].get_text(separator=" ", strip=True),
                    })

        return {"vehicle_info": vehicle_info, "pr_codes": pr_codes}

    def get_vehicle_pr_codes(self, vin: str) -> set[str]:
        """Возвращает set PR-кодов авто (с кешированием)."""
        if vin not in self._vehicle_pr_cache:
            data = self.get_vehicle_info(vin)
            self._vehicle_pr_cache[vin] = {pc["code"] for pc in data["pr_codes"]}
        return self._vehicle_pr_cache[vin]

    def get_main_groups(self, vin: str) -> list[dict]:
        """10 главных групп (0–9).

        Возвращает: [{"number": "1", "name": "Engine", "url_number": "1"}, ...]
        """
        if vin in self._main_groups_cache:
            return self._main_groups_cache[vin]
        soup = self._get({"cat": "mainGrs", "vin": vin})
        groups = []
        for li in soup.find_all("li"):
            a = li.find("a")
            if not a:
                continue
            text = a.get_text(strip=True)
            # Формат: "1. Engine"
            match = re.match(r"(\d+)\.\s*(.+)", text)
            if match:
                groups.append({
                    "number": match.group(1),
                    "name": match.group(2),
                })
        self._main_groups_cache[vin] = groups
        return groups

    def get_sub_groups(self, vin: str, main_gr: str) -> list[dict]:
        """Подгруппы внутри главной группы.

        Возвращает: [{
            "code": "100-012",
            "sub_gr_id": "3696",
            "name": "Base engine",
            "size": "1.4ltr.",
            "engine": "Petrol eng.+ CHPA,CPTA",
            "compatible": True
        }, ...]
        """
        cache_key = (vin, main_gr)
        if cache_key in self._sub_groups_cache:
            return self._sub_groups_cache[cache_key]
        soup = self._get({"cat": "subGrs", "mainGr": main_gr, "vin": vin})
        table = soup.find("table", attrs={"border": "1"})
        if not table:
            return []

        sub_groups = []
        for tr in table.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 4:
                continue

            code = tds[0].get_text(strip=True)
            a = tds[1].find("a")
            if not a:
                continue

            name = a.get_text(separator=" ", strip=True)
            # Извлекаем subGr из href
            href = a.get("href", "")
            sub_gr_match = re.search(r"subGr=(\d+)", href)
            sub_gr_id = sub_gr_match.group(1) if sub_gr_match else ""

            size = tds[2].get_text(strip=True) if len(tds) > 2 else ""
            engine = tds[3].get_text(separator=" ", strip=True) if len(tds) > 3 else ""
            compatible = False
            if len(tds) > 4:
                compatible = "Совместимо" in tds[4].get_text()

            sub_groups.append({
                "code": code,
                "sub_gr_id": sub_gr_id,
                "name": name,
                "size": size,
                "engine": engine,
                "compatible": compatible,
            })

        self._sub_groups_cache[cache_key] = sub_groups
        return sub_groups

    def get_parts(self, vin: str, main_gr: str, sub_gr_id: str) -> dict:
        """Таблица запчастей.

        Возвращает: {
            "image_url": "...",  # URL картинки узла (или None)
            "parts": [{
                "position": "1",
                "part_number": "04E100033B",
                "description": "Base engine",
                "size": "1.4ltr.",
                "quantity": "1",
                "pr_condition": "CHPA PR:G1C",
                "compatible": True
            }, ...]
        }
        """
        soup = self._get({"cat": "details", "mainGr": main_gr, "subGr": sub_gr_id, "vin": vin})

        # Извлекаем URL картинки
        img = soup.find("img")
        image_url = None
        if img and img.get("src"):
            raw_url = img["src"]
            parsed = urlparse(raw_url)
            params = parse_qs(parsed.query, keep_blank_values=True)
            params["zoom"] = ["2.2"]
            new_query = urlencode({k: v[0] for k, v in params.items()})
            image_url = urlunparse(parsed._replace(query=new_query))

        table = soup.find("table", attrs={"border": "1"})
        if not table:
            return {"image_url": image_url, "parts": []}

        parts = []
        for tr in table.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 7:
                continue

            position = tds[0].get_text(strip=True)
            a = tds[1].find("a")
            part_number = a.get_text(strip=True) if a else tds[1].get_text(strip=True)
            description = tds[2].get_text(separator=" ", strip=True)
            size = tds[3].get_text(separator=" ", strip=True)
            quantity = tds[4].get_text(strip=True)

            # PR-условие: текст из span или td
            pr_span = tds[5].find("span")
            pr_condition = ""
            if pr_span:
                pr_condition = pr_span.get_text(separator=" ", strip=True)
            else:
                pr_condition = tds[5].get_text(separator=" ", strip=True)

            compatible = "Совместимо" in tds[6].get_text()

            parts.append({
                "position": position,
                "part_number": part_number,
                "description": description,
                "size": size,
                "quantity": quantity,
                "pr_condition": pr_condition,
                "compatible": compatible,
            })

        return {"image_url": image_url, "parts": parts}

    def proxy_image(self, url: str) -> tuple[bytes, str]:
        """Проксирует картинку, возвращает (content, content_type)."""
        self._ensure_session()
        resp = self.session.get(url)
        resp.raise_for_status()
        return resp.content, resp.headers.get("Content-Type", "image/png")
