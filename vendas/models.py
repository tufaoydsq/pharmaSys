from django.contrib.auth.models import User
from django.db import models

from clientes.models import Cliente
from productos.models import Produto, Lote


class Venda(models.Model):
    cliente = models.ForeignKey(Cliente, on_delete=models.SET_NULL, null=True, blank=True)
    atendente = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)  # Usuário do Django
    data_venda = models.DateTimeField(auto_now_add=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    forma_pagamento = models.CharField(
        max_length=20,
        choices=[("dinheiro", "Dinheiro"), ("pos", "POS"), ("mpesa", "M-Pesa"), ("emola", "E-Mola")]
    )
    nfe_emitida = models.BooleanField(default=False)

    def __str__(self):
        return f"Venda #{self.id} - {self.cliente.nome if self.cliente else 'Consumidor não identificado'}"


class ItemVenda(models.Model):
    venda = models.ForeignKey(Venda, on_delete=models.CASCADE)
    produto = models.ForeignKey(Produto, on_delete=models.SET_NULL, null=True)
    lote = models.ForeignKey(Lote, on_delete=models.SET_NULL, null=True, blank=True)  # Opcional (ex.: shampoo não tem lote)
    quantidade = models.PositiveIntegerField()
    preco_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    desconto = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    def subtotal(self):
        return (self.preco_unitario - self.desconto) * self.quantidade



