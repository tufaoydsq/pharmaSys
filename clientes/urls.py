from django.urls import path
from . import views

urlpatterns = [
    path('', views.criar_cliente, name='criar_cliente'),
    path('/', views.listar_cliente, name='listar_cliente'),
    path('clientes/editar/<int:cliente_id>/', views.editar_cliente, name='editar_cliente'),
    path('clientes/deletar/<int:cliente_id>/', views.deletar_cliente, name='deletar_cliente'),
]
