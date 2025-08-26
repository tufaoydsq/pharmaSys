from django.urls import path, include
from . import views

urlpatterns = [
    path('criar_cliente/', views.criar_cliente, name='criar_cliente'),
]

