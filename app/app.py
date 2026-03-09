"""MinETKA — веб-клон SuperETKA. FastAPI + Jinja2."""

import os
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
    return templates.TemplateResponse("sub_groups.html", {
        "request": request,
        "vin": vin,
        "main_gr": main_gr,
        "sub_groups": subs,
    })


@app.get("/vin/{vin}/groups/{main_gr}/{sub_gr_id}", response_class=HTMLResponse)
async def parts(request: Request, vin: str, main_gr: str, sub_gr_id: str):
    """Таблица запчастей."""
    data = client.get_parts(vin, main_gr, sub_gr_id)
    # Формируем proxy-URL для картинки
    image_proxy_url = None
    if data["image_url"]:
        image_proxy_url = f"/proxy/image?url={quote(data['image_url'], safe='')}"
    return templates.TemplateResponse("parts.html", {
        "request": request,
        "vin": vin,
        "main_gr": main_gr,
        "sub_gr_id": sub_gr_id,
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
