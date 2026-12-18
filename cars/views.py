from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from cars.models import Car
from cars.services.parsers import run_full_scan


def index(request):
    tab = request.GET.get('tab', 'all')
    cars = Car.objects.filter(is_hidden=False)

    if tab == 'favorites':
        cars = cars.filter(is_favorite=True)
    elif tab == 'dropped':
        cars = cars.filter(price_dropped_at__isnull=False)
    else:
        # По умолчанию не показываем проданные в общей ленте
        cars = cars.filter(is_sold=False)

    context = {
        'cars': cars,
        'tab': tab,
        'fav_count': Car.objects.filter(is_favorite=True).count(),
        'dropped_count': Car.objects.filter(price_dropped_at__isnull=False, is_hidden=False, is_sold=False).count(),
        'sold_fav_count': Car.objects.filter(is_favorite=True, is_sold=True).count(),
    }
    return render(request, 'cars/index.html', context)


def scan_now(request):
    if request.method == 'POST':
        stats = run_full_scan()
        messages.success(
            request,
            f"Готово! Новых: {stats['created']}, подешевели: {stats['price_dropped']}, продано из избранного: {stats['sold']}."
        )
    return redirect('index')


def toggle_favorite(request, car_id):
    car = get_object_or_404(Car, id=car_id)
    car.is_favorite = not car.is_favorite
    car.save()
    return redirect(request.META.get('HTTP_REFERER', 'index'))


def hide_car(request, car_id):
    car = get_object_or_404(Car, id=car_id)
    car.is_hidden = True
    car.is_favorite = False
    car.save()
    return redirect(request.META.get('HTTP_REFERER', 'index'))


def clear_sold_favorites(request):
    if request.method == 'POST':
        deleted_count, _ = Car.objects.filter(is_favorite=True, is_sold=True).delete()
        messages.info(request, f"Удалено проданных машин из избранного: {deleted_count}")
    return redirect('/?tab=favorites')


