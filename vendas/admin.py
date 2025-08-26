from django.contrib import admin

from vendas.models import Venda, ItemVenda


class ItemVendaInline(admin.TabularInline):  # Ou StackedInline
    model = ItemVenda
    extra = 1
    fields = ('produto', 'quantidade', 'preco_unitario', 'subtotal')
    readonly_fields = ('subtotal',)
    autocomplete_fields = ('produto',)  # Usa a busca definida em ProdutoAdmin


@admin.register(Venda)
class VendaAdmin(admin.ModelAdmin):
    autocomplete_fields = ['cliente']
    inlines = (ItemVendaInline,)
    list_display = ('id', 'cliente', 'data_venda', 'total', 'forma_pagamento')
    list_filter = ('data_venda', 'forma_pagamento')
    search_fields = ('cliente__nome', 'id')


@admin.register(ItemVenda)
class ItemVendaAdmin(admin.ModelAdmin):
    list_display = ('venda', 'produto', 'quantidade', 'preco_unitario', 'subtotal')
    list_filter = ('produto__categoria__tipo',)  # Filtrar por tipo de produto vendido