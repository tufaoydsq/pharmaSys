from django.urls import path
from . import views

urlpatterns = [
    path('', views.listar_vendas, name='listar_vendas'),
    path('criar/', views.criar_venda, name='criar_venda'),
    path('editar/<int:venda_id>/', views.editar_venda, name='editar_venda'),
    path('deletar/<int:venda_id>/', views.deletar_venda, name='deletar_venda'),
    path('api/produtos/', views.api_produtos, name='api_produtos'),
    path('api/produtos/buscar/', views.api_buscar_produtos, name='api_buscar_produtos'),

]
