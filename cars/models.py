from django.db import models


class Car(models.Model):
    SOURCE_CHOICES = [
        ('avito', 'Авито'),
        ('drom', 'Дром'),
        ('autoru', 'Авто.ру'),
    ]

    external_id = models.CharField(max_length=100, unique=True, verbose_name="ID на площадке")
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, verbose_name="Площадка")
    url = models.URLField(max_length=500, verbose_name="Ссылка")
    
    title = models.CharField(max_length=255, verbose_name="Заголовок")
    year = models.IntegerField(null=True, blank=True, verbose_name="Год выпуска")
    mileage = models.IntegerField(null=True, blank=True, verbose_name="Пробег (км)")
    city = models.CharField(max_length=100, blank=True, verbose_name="Город")
    
    price = models.IntegerField(verbose_name="Текущая цена")
    old_price = models.IntegerField(null=True, blank=True, verbose_name="Предыдущая цена")
    price_dropped_at = models.DateTimeField(null=True, blank=True, verbose_name="Когда снизили цену")
    
    description = models.TextField(blank=True, verbose_name="Описание")
    image_url = models.URLField(max_length=500, blank=True, verbose_name="Фото")
    vin = models.CharField(max_length=30, blank=True, verbose_name="VIN / Госномер")
    
    score = models.FloatField(default=5.0, verbose_name="Оценка (из 10)")
    tags = models.JSONField(default=list, blank=True, verbose_name="Теги анализа")
    
    is_favorite = models.BooleanField(default=False, verbose_name="В избранном")
    is_hidden = models.BooleanField(default=False, verbose_name="Скрыто (хлам)")
    is_sold = models.BooleanField(default=False, verbose_name="Продано / Снято")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Найдено")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлено")

    class Meta:
        ordering = ['-is_favorite', '-price_dropped_at', '-score', '-created_at']

    def __str__(self):
        return f"{self.title} ({self.price} ₽)"

    @property
    def price_diff(self):
        if self.old_price and self.old_price > self.price:
            return self.old_price - self.price
        return 0
