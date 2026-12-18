import re
from datetime import datetime


def extract_vin_or_plate(text: str) -> str:
    if not text:
        return ""
    vin_match = re.search(r'\b[A-HJ-NPR-Z0-9]{17}\b', text.upper())
    if vin_match:
        return vin_match.group(0)
    plate_match = re.search(r'\b[АВЕКМНОРСТУХ]\d{3}[АВЕКМНОРСТУХ]{2}\d{2,3}\b', text.upper())
    if plate_match:
        return plate_match.group(0)
    return ""


def evaluate_car(title: str, price: int, year: int | None, mileage: int | None, description: str) -> tuple[float, list[str], bool]:
    """
    Возвращает: (оценка_из_10, список_тегов, скрыть_как_хлам)
    """
    text = f"{title} {description}".lower()
    score = 5.0
    tags = []
    is_trash = False

    # 1. ЖЁСТКИЕ СТОП-СЛОВА (сразу в хлам)
    hard_stop = [
        'такси', 'таксопарк', 'брендирован', 'путев', 'лицензи',
        'на запчасти', 'не на ходу', 'после сильного дтп', 'тотал',
        'повело лонжерон', 'сработали подушки', 'запрет на рег', 'арест',
        'без документов', 'утиль'
    ]
    for word in hard_stop:
        if word in text:
            return 1.0, [f"❌ Стоп-фактор: {word}"], True

    # Отсев робота (АМТ) на Гранте — нужна только классическая механика
    if any(w in text for w in ['робот', 'амт', 'amt']):
        return 1.0, ["❌ Коробка робот (АМТ)"], True

    # 2. ПРОВЕРКА ГБО (пожелание сестры)
    if any(w in text for w in ['гбо', 'газ ', 'газовое', 'пропан', 'метан']):
        if any(w in text for w in ['вписан', 'оформлен', 'зарегистрирован', 'в птс', 'отметка']):
            score += 1.5
            tags.append("✅ ГБО вписано в ПТС")
        elif any(w in text for w in ['не вписан', 'не оформлен', 'без отметки']):
            score -= 0.5
            tags.append("⚠️ ГБО не вписано")
        else:
            score += 0.5
            tags.append("ℹ️ Есть ГБО (уточнить ПТС)")

    # 3. НЕСИЛЬНЫЕ ДТП И ДЕФЕКТЫ ПРИ ВКУСНОЙ ЦЕНЕ
    minor_damage = ['притерт', 'притёрт', 'царапин', 'вмятин', 'косметическ', 'подкрас', 'бампер', 'рыжик']
    if any(w in text for w in minor_damage):
        if price <= 450000:
            score += 0.5
            tags.append("⚠️ Мелкие дефекты / выгодная цена")
        else:
            score -= 1.0
            tags.append("⚠️ Есть дефекты по кузову")

    # 4. ПРИЗНАКИ ХОЗЯЙСКОЙ МАШИНЫ И ОБСЛУЖИВАНИЯ
    good_signs = {
        'собственник': ("✅ Собственник", 1.0),
        'оригинал птс': ("✅ Оригинал ПТС", 0.5),
        'птс оригинал': ("✅ Оригинал ПТС", 0.5),
        'без дтп': ("✅ Без ДТП", 1.0),
        'зеленая автотека': ("✅ Зелёная автотека", 1.0),
        'зелёная автотека': ("✅ Зелёная автотека", 1.0),
        'кондиционер': ("❄️ Кондиционер", 0.7),
        'гур': ("🛞 ГУР/ЭУР", 0.5),
        'эур': ("🛞 ГУР/ЭУР", 0.5),
        'грм': ("🔧 Менялся ГРМ", 0.5),
        'сцеплен': ("🔧 Менялось сцепление", 0.5),
        'зимн': ("❄️ Зимняя резина", 0.4),
    }
    added_labels = set()
    for keyword, (label, bonus) in good_signs.items():
        if keyword in text and label not in added_labels:
            score += bonus
            tags.append(label)
            added_labels.add(label)

    # 5. МИНУС-ФАКТОРЫ
    if 'дубликат' in text:
        score -= 0.8
        tags.append("⚠️ Дубликат ПТС")
    if len(description.strip()) < 35:
        score -= 1.0
        tags.append("⚠️ Пустое описание")

    # 6. ОЦЕНКА ПРОБЕГА ОТНОСИТЕЛЬНО ГОДА
    current_year = datetime.now().year
    if year and mileage:
        age = max(1, current_year - year)
        avg_per_year = mileage / age
        if mileage <= 130000 and avg_per_year <= 16000:
            score += 1.2
            tags.append(f"✅ Малый пробег ({avg_per_year // 1000} тыс./год)")
        elif mileage > 175000:
            score -= 1.5
            tags.append(f"⚠️ Большой пробег ({mileage:,} км)".replace(',', ' '))

    # 7. ОЦЕНКА ЦЕНЫ
    if year and year >= 2018 and price <= 480000:
        score += 1.2
        tags.append("🔥 Вкусная цена для года")
    elif year and year >= 2016 and price <= 400000:
        score += 1.0
        tags.append("🔥 Низкая цена")

    # Ограничиваем итоговый балл от 1.0 до 10.0
    final_score = round(min(10.0, max(1.0, score)), 1)
    return final_score, tags, is_trash
