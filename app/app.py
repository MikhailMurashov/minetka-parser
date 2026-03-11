"""MinETKA — веб-клон SuperETKA. FastAPI + Jinja2."""

import os
import re
from urllib.parse import quote

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from superetka_client import SuperETKAClient
from translator import get_cache, translate

load_dotenv()

app = FastAPI(title="MinETKA")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

client = SuperETKAClient(
    email=os.getenv("SUPERETKA_EMAIL", ""),
    password=os.getenv("SUPERETKA_PASSWORD", ""),
)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Главная: форма ввода VIN."""
    preset_vin = os.getenv("PRESET_VIN", "")
    return templates.TemplateResponse("index.html", {"request": request, "preset_vin": preset_vin})


@app.get("/vin/{vin}", response_class=HTMLResponse)
async def vehicle_info(request: Request, vin: str):
    """Инфо об авто + PR-коды."""
    data = client.get_vehicle_info(vin)
    return templates.TemplateResponse("vehicle.html", {
        "request": request,
        "vin": vin,
        "vehicle_info": data["vehicle_info"],
        "pr_codes": data["pr_codes"],
    })


@app.get("/vin/{vin}/groups", response_class=HTMLResponse)
async def main_groups(request: Request, vin: str):
    """10 главных групп."""
    groups = client.get_main_groups(vin)
    return templates.TemplateResponse("main_groups.html", {
        "request": request,
        "vin": vin,
        "groups": groups,
    })


@app.get("/vin/{vin}/groups/{main_gr}", response_class=HTMLResponse)
async def sub_groups(request: Request, vin: str, main_gr: str):
    """Подгруппы."""
    subs = client.get_sub_groups(vin, main_gr)
    vehicle_pr_codes = client.get_vehicle_pr_codes(vin)

    # Название главной группы
    main_groups = client.get_main_groups(vin)
    main_group_name = next((g["name"] for g in main_groups if g["number"] == main_gr), main_gr)

    for sg in subs:
        sg["compat_class"] = check_compatibility(sg["engine"], sg["compatible"], vehicle_pr_codes)

    return templates.TemplateResponse("sub_groups.html", {
        "request": request,
        "vin": vin,
        "main_gr": main_gr,
        "main_group_name": main_group_name,
        "sub_groups": subs,
    })


def check_compatibility(pr_condition: str, api_compatible: bool, vehicle_pr_codes: set[str]) -> str:
    """Возвращает CSS-класс совместимости: 'compatible', 'api-compatible', или ''."""

    # Ищем PR-коды после "PR:" до конца строки
    # Формат: "PR:0N4+1JA, 1JC,1JD" → (0N4 AND 1JA) OR 1JC OR 1JD
    # Запятая = OR (альтернативы), плюс = AND (все обязательны)
    pr_match = re.search(r"PR:(.+)$", pr_condition)

    if pr_match:
        alternatives = re.split(r",\s*", pr_match.group(1).strip())
        any_match = any(
            all(code in vehicle_pr_codes for code in alt.split("+"))
            for alt in alternatives
        )

        if any_match:
            return "compatible"
        elif api_compatible:
            return "api-compatible"
        else:
            return ""
    else:
        if api_compatible:
            return "compatible"
        return ""


@app.get("/vin/{vin}/groups/{main_gr}/{sub_gr_id}", response_class=HTMLResponse)
async def parts(request: Request, vin: str, main_gr: str, sub_gr_id: str):
    """Таблица запчастей."""
    data = client.get_parts(vin, main_gr, sub_gr_id)
    vehicle_pr_codes = client.get_vehicle_pr_codes(vin)

    # Названия главной группы и подгруппы
    main_groups = client.get_main_groups(vin)
    main_group_name = next((g["name"] for g in main_groups if g["number"] == main_gr), main_gr)
    sub_groups = client.get_sub_groups(vin, main_gr)
    sub_group_name = next((sg["name"] for sg in sub_groups if sg["sub_gr_id"] == sub_gr_id), sub_gr_id)

    # Добавляем CSS-класс совместимости к каждой запчасти
    for part in data["parts"]:
        part["compat_class"] = check_compatibility(part["pr_condition"], part["compatible"], vehicle_pr_codes)

    # Формируем proxy-URL для картинки
    image_proxy_url = None
    if data["image_url"]:
        image_proxy_url = f"/proxy/image?url={quote(data['image_url'], safe='')}"
    return templates.TemplateResponse("parts.html", {
        "request": request,
        "vin": vin,
        "main_gr": main_gr,
        "sub_gr_id": sub_gr_id,
        "main_group_name": main_group_name,
        "sub_group_name": sub_group_name,
        "parts": data["parts"],
        "image_url": image_proxy_url,
    })


@app.post("/api/translate")
async def translate_texts(request: Request):
    """Перевести список текстов EN → RU."""
    data = await request.json()
    texts = data.get("texts", [])
    results = [translate(t) for t in texts]
    return {"translations": results}


@app.get("/translations")
async def translations():
    """Текущий кеш и словарь переводов."""
    return {"active_cache": get_cache()}


@app.get("/proxy/image")
async def proxy_image(url: str):
    """Проксирование картинки узла."""
    content, content_type = client.proxy_image(url)
    return Response(content=content, media_type=content_type)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
