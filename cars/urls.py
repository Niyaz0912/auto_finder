from django.urls import path
from cars import views

urlpatterns = [
    path('', views.index, name='index'),
    path('scan/', views.scan_now, name='scan_now'),
    path('favorite/<int:car_id>/', views.toggle_favorite, name='toggle_favorite'),
    path('hide/<int:car_id>/', views.hide_car, name='hide_car'),
    path('clear-sold/', views.clear_sold_favorites, name='clear_sold_favorites'),
    
]
