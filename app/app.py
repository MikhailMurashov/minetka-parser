"""MinETKA — веб-клон SuperETKA. FastAPI + Jinja2."""

import os
import re
from urllib.parse import quote, urlparse

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from superetka_client import SuperETKAClient

ALLOWED_IMAGE_HOST = "superetka.com"

load_dotenv()

app = FastAPI(title="MinETKA")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

client = SuperETKAClient(
    email=os.getenv("SUPERETKA_EMAIL", ""),
    password=os.getenv("SUPERETKA_PASSWORD", ""),
)


@app.exception_handler(RuntimeError)
async def runtime_error_handler(request: Request, exc: RuntimeError):
    return templates.TemplateResponse(
        "error.html", {"request": request, "message": str(exc)}, status_code=503
    )


@app.exception_handler(requests.RequestException)
async def request_error_handler(request: Request, exc: requests.RequestException):
    return templates.TemplateResponse(
        "error.html",
        {"request": request, "message": "Ошибка соединения с SuperETKA"},
        status_code=503,
    )


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Главная: форма ввода VIN."""
    preset_vin = os.getenv("PRESET_VIN", "")
    return templates.TemplateResponse("index.html", {"request": request, "preset_vin": preset_vin})


@app.get("/vin/{vin}", response_class=HTMLResponse)
async def vehicle_info(
    request: Request,
    vin: str = Path(pattern=r"^[A-HJ-NPR-Z0-9]{17}$"),
):
    """Инфо об авто + PR-коды."""
    data = client.get_vehicle_info(vin)
    if not data["vehicle_info"]:
        return templates.TemplateResponse(
            "error.html", {"request": request, "message": "VIN не найден"}, status_code=404
        )
    return templates.TemplateResponse("vehicle.html", {
        "request": request,
        "vin": vin,
        "vehicle_info": data["vehicle_info"],
        "pr_codes": data["pr_codes"],
    })


@app.get("/vin/{vin}/groups", response_class=HTMLResponse)
async def main_groups(
    request: Request,
    vin: str = Path(pattern=r"^[A-HJ-NPR-Z0-9]{17}$"),
):
    """10 главных групп."""
    groups = client.get_main_groups(vin)
    return templates.TemplateResponse("main_groups.html", {
        "request": request,
        "vin": vin,
        "groups": groups,
    })


@app.get("/vin/{vin}/groups/{main_gr}", response_class=HTMLResponse)
async def sub_groups(
    request: Request,
    vin: str = Path(pattern=r"^[A-HJ-NPR-Z0-9]{17}$"),
    main_gr: str = Path(pattern=r"^\d$"),
):
    """Подгруппы."""
    subs = client.get_sub_groups(vin, main_gr)
    vehicle_pr_codes = client.get_vehicle_pr_codes(vin)

    # Название главной группы
    all_main_groups = client.get_main_groups(vin)
    main_group_name = next((g["name"] for g in all_main_groups if g["number"] == main_gr), main_gr)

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
async def parts(
    request: Request,
    vin: str = Path(pattern=r"^[A-HJ-NPR-Z0-9]{17}$"),
    main_gr: str = Path(pattern=r"^\d$"),
    sub_gr_id: str = Path(pattern=r"^\d{1,6}$"),
):
    """Таблица запчастей."""
    data = client.get_parts(vin, main_gr, sub_gr_id)
    vehicle_pr_codes = client.get_vehicle_pr_codes(vin)

    # Названия главной группы и подгруппы
    all_main_groups = client.get_main_groups(vin)
    main_group_name = next((g["name"] for g in all_main_groups if g["number"] == main_gr), main_gr).split("<br")[0]
    all_sub_groups = client.get_sub_groups(vin, main_gr)
    sub_group = next((sg for sg in all_sub_groups if sg["sub_gr_id"] == sub_gr_id), None)
    sub_group_name = sub_group["name"].split("<br")[0] if sub_group else sub_gr_id
    sub_group_code = sub_group["code"] if sub_group else ""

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
        "sub_group_code": sub_group_code,
        "parts": data["parts"],
        "image_url": image_proxy_url,
    })



@app.get("/proxy/image")
async def proxy_image(url: str):
    """Проксирование картинки узла."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc.endswith(ALLOWED_IMAGE_HOST):
        raise HTTPException(status_code=400, detail="Недопустимый URL изображения")
    content, content_type = client.proxy_image(url)
    return Response(content=content, media_type=content_type, headers={"Cache-Control": "public, max-age=86400"})


if __name__ == "__main__":
    import uvicorn
    debug = os.getenv("DEBUG", "false").lower() == "true"
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=debug)
