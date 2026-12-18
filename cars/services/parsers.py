import re
import time
import random
import requests
from bs4 import BeautifulSoup
from django.utils import timezone

from cars.models import Car
from cars.services.scorer import evaluate_car, extract_vin_or_plate

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

DROM_HOST = "https://magnitogorsk." + "drom.ru"
AVITO_HOST = "https://www." + "avito.ru"

DROM_URLS = [
    DROM_HOST + "/lada/granta/used/?minyear=2016&minprice=300000&maxprice=600000&distance=100&unsold=1",
    DROM_HOST + "/renault/logan/used/?minyear=2016&minprice=300000&maxprice=600000&distance=100&unsold=1",
]

AVITO_URLS = [
    AVITO_HOST + "/magnitogorsk/avtomobili/s_probegom/vaz_lada/granta?radius=100&pmin=300000&pmax=600000",
    AVITO_HOST + "/magnitogorsk/avtomobili/s_probegom/renault/logan?radius=100&pmin=300000&pmax=600000",
]

ALLOWED_CITIES = [
    "магнитогорск", "аскарово", "белорецк", "сибай", "баймак",
    "абзаково", "банн", "ташбулат", "агаповка", "верхнеуральск",
    "кизильск", "бреды", "карталы", "фершампенуаз", "нагайбак",
    "межозерн", "красная башкирия", "бурангул", "учалы"
]


def clean_int(text: str) -> int | None:
    digits = re.sub(r'\D', '', text or '')
    return int(digits) if digits else None

def save_or_update_car(data: dict) -> str:
    ext_id = data['external_id']
    price = data['price']
    
    score, tags, is_trash = evaluate_car(
        title=data['title'],
        price=price,
        year=data.get('year'),
        mileage=data.get('mileage'),
        description=data.get('description', '')
    )
    vin = extract_vin_or_plate(f"{data['title']} {data.get('description', '')}")

    car = Car.objects.filter(external_id=ext_id).first()
    if car:
        if price < car.price:
            car.old_price = car.price
            car.price = price
            car.price_dropped_at = timezone.now()
            car.score = score
            car.tags = tags
            car.is_sold = False
            car.save()
            return "price_dropped"
        elif price > car.price:
            car.price = price
            car.save()
        if car.is_sold:
            car.is_sold = False
            car.save()
        return "exists"

    Car.objects.create(
        external_id=ext_id,
        source=data['source'],
        url=data['url'],
        title=data['title'],
        year=data.get('year'),
        mileage=data.get('mileage'),
        city=data.get('city', 'Магнитогорск'),
        price=price,
        description=data.get('description', ''),
        image_url=data.get('image_url', ''),
        vin=vin,
        score=score,
        tags=tags,
        is_hidden=is_trash,
    )
    return "created"

def parse_drom() -> dict:
    stats = {"created": 0, "price_dropped": 0, "errors": 0}
    for search_url in DROM_URLS:
        try:
            resp = requests.get(search_url, headers=HEADERS, timeout=15)
            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select('[data-ftid="bulls-list_bull"]')
            
            for card in cards[:25]:
                link_el = card if card.name == 'a' else card.select_one('a[href*=".html"]')
                href = link_el.get("href", "") if link_el else ""
                if not href:
                    continue
                id_match = re.search(r'/(\d+)\.html', href)
                ext_id = f"drom_{id_match.group(1)}" if id_match else f"drom_{hash(href)}"
                
                title_el = card.select_one('[data-ftid="bull_title"]')
                title = title_el.get_text(strip=True) if title_el else "Авто с Дрома"
                year_match = re.search(r'\b(201[6-9]|202[0-6])\b', title)
                year = int(year_match.group(1)) if year_match else None
                if not year:
                    continue
                
                price_el = card.select_one('[data-ftid="bull_price"]')
                price = clean_int(price_el.get_text() if price_el else "")
                if not price or not (300000 <= price <= 600000):
                    continue
                
                desc_el = card.select_one('[data-ftid="component_inline-bull-description"]')
                desc_text = desc_el.get_text(" ", strip=True) if desc_el else ""
                if any(w in desc_text.lower() for w in ['акпп', 'автомат', 'робот', 'вариатор']):
                    continue
                
                mileage_match = re.search(r'(\d[\d\s]*)\s*км', desc_text)
                mileage = clean_int(mileage_match.group(1)) if mileage_match else None
                if mileage and mileage > 180000:
                    continue

                city_el = card.select_one('[data-ftid="bull_location"]')
                city = city_el.get_text(strip=True) if city_el else ""
                if city and not any(c in city.lower() for c in ALLOWED_CITIES):
                    continue
 
                
                
                img_el = card.select_one('img')
                img_url = img_el.get('src', '') if img_el else ""

                res = save_or_update_car({
                    "external_id": ext_id,
                    "source": "drom",
                    "url": href,
                    "title": title,
                    "year": year,
                    "mileage": mileage,
                    "city": city,
                    "price": price,
                    "description": desc_text,
                    "image_url": img_url,
                })
                if res in stats:
                    stats[res] += 1
            time.sleep(random.uniform(1.5, 2.5))
        except Exception as e:
            print(f"Ошибка Дром: {e}")
            stats["errors"] += 1
    return stats


def parse_avito() -> dict:
    stats = {"created": 0, "price_dropped": 0, "errors": 0}
    session = requests.Session()
    session.headers.update(HEADERS)

    for search_url in AVITO_URLS:
        try:
            resp = session.get(search_url, timeout=15)
            if resp.status_code != 200 or "проблема с ip" in resp.text.lower():
                print("Авито временно ограничил выдачу без кук, пропускаем...")
                stats["errors"] += 1
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            items = soup.select('[data-marker="item"]')
            for item in items[:25]:
                item_id = item.get("data-item-id")
                if not item_id:
                    continue
                
                link_el = item.select_one('a[data-marker="item-title"]')
                if not link_el:
                    continue
                href = AVITO_HOST + link_el.get("href", "")
                title = link_el.get_text(strip=True)
                
                year_match = re.search(r'\b(201[6-9]|202[0-6])\b', title)
                year = int(year_match.group(1)) if year_match else None
                if not year:
                    continue
                
                price_el = item.select_one('[data-marker="item-price"]')
                price = clean_int(price_el.get_text() if price_el else "")
                if not price or not (300000 <= price <= 600000):
                    continue
                
                full_text = item.get_text(" ", strip=True)
                if any(w in full_text.lower() for w in ['акпп', 'автомат', 'робот', 'вариатор']):
                    continue

                mileage_match = re.search(r'(\d[\d\s]*)\s*км', full_text)
                mileage = clean_int(mileage_match.group(1)) if mileage_match else None
                if mileage and mileage > 180000:
                    continue

                img_el = item.select_one('img')
                img_url = img_el.get("src", "") if img_el else ""

                res = save_or_update_car({
                    "external_id": f"avito_{item_id}",
                    "source": "avito",
                    "url": href,
                    "title": title,
                    "year": year,
                    "mileage": mileage,
                    "city": "Магнитогорск +100 км",
                    "price": price,
                    "description": full_text,
                    "image_url": img_url,
                })
                if res in stats:
                    stats[res] += 1
            time.sleep(random.uniform(2.5, 4.0))
        except Exception as e:
            print(f"Ошибка Авито: {e}")
            stats["errors"] += 1
    return stats

def check_favorites_sold() -> int:
    sold_count = 0
    for fav in Car.objects.filter(is_favorite=True, is_sold=False):
        try:
            resp = requests.get(fav.url, headers=HEADERS, timeout=10)
            text = resp.text.lower()
            if resp.status_code == 404 or any(p in text for p in ["объявление закрыто", "объявление снято", "машина продана", "объявление не посмотреть"]):
                fav.is_sold = True
                fav.save()
                sold_count += 1
            time.sleep(1.0)
        except Exception:
            pass
    return sold_count

def run_full_scan() -> dict:
    drom_res = parse_drom()
    avito_res = parse_avito()
    sold = check_favorites_sold()
    return {
        "created": drom_res["created"] + avito_res["created"],
        "price_dropped": drom_res["price_dropped"] + avito_res["price_dropped"],
        "sold": sold,
        "errors": drom_res["errors"] + avito_res["errors"],
    }
