from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum, F, DecimalField, Q
from django.core.validators import MinValueValidator
from decimal import Decimal
import uuid
from clientes.models import Cliente
from productos.models import Lote, Produto


class Venda(models.Model):
    FORMA_PAGAMENTO_CHOICES = [
        ("dinheiro", "Dinheiro"),
        ("mpesa", "M-Pesa"),
        ("emola", "E-Mola"),
        ('pos','POS'),
        ("transferencia", "Transferência Bancária"),
    ]

    STATUS_CHOICES = [
        ("pendente", "Pendente"),
        ("concluida", "Concluída"),
        ("cancelada", "Cancelada"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cliente = models.ForeignKey(Cliente, on_delete=models.SET_NULL, null=True, blank=True)
    atendente = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    data_venda = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_desconto = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    forma_pagamento = models.CharField(max_length=20, choices=FORMA_PAGAMENTO_CHOICES)
    nfe_emitida = models.BooleanField(default=False)
    numero_nfe = models.CharField(max_length=50, blank=True, null=True)
    observacoes = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-data_venda']
        permissions = [
            ("cancelar_venda", "Pode cancelar vendas"),
            ("reembolsar_venda", "Pode reembolsar vendas"),
            ("emitir_nfe", "Pode emitir NFE"),
        ]

    def __str__(self):
        cliente_nome = self.cliente.nome if self.cliente else 'Consumidor não identificado'
        return f"Venda #{self.id} - {cliente_nome}"

    def calcular_totais(self):
        """Recalcula totais baseado nos itens"""
        # Usando aggregate corretamente
        from django.db.models import Sum, F
        resultado = self.itemvenda_set.aggregate(
            total=Sum(F('quantidade') * (F('preco_unitario') - F('desconto'))),
            total_desconto=Sum(F('quantidade') * F('desconto'))
        )

        self.total = resultado['total'] or Decimal('0.00')
        self.total_desconto = resultado['total_desconto'] or Decimal('0.00')
        return self

    def save(self, *args, **kwargs):
        # Só calcular totais se a venda já existir (tem itens)
        if self.pk and self.itemvenda_set.exists():
            self.calcular_totais()
        super().save(*args, **kwargs)

    # ... restante do código igual ...

class ItemVenda(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    venda = models.ForeignKey(Venda, on_delete=models.CASCADE)
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT)
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, null=True, blank=True)
    quantidade = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    preco_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    desconto = models.DecimalField(max_digits=5, decimal_places=2, default=0)


    class Meta:
        verbose_name = 'Item de Venda'
        verbose_name_plural = 'Itens de Venda'

    def save(self, *args, **kwargs):
        # Se o item ainda não tem preço definido, pega do produto
        if not self.preco_unitario:
            self.preco_unitario = self.produto.preco_venda

        # Validação de estoque
        if self.lote and self.lote.quantidade_disponivel < self.quantidade:
            raise ValidationError(
                f"Estoque insuficiente. Disponível: {self.lote.quantidade_disponivel}"
            )

        # Atualiza estoque se for edição
        if self.pk and ItemVenda.objects.filter(pk=self.pk).exists():
            original = ItemVenda.objects.get(pk=self.pk)
            if self.lote and original.quantidade != self.quantidade:
                diferenca = original.quantidade - self.quantidade
                self.lote.quantidade_disponivel += diferenca
                self.lote.save()
        elif self.lote:
            # Novo item - reduz estoque
            self.lote.quantidade_disponivel -= self.quantidade
            self.lote.save()

        super().save(*args, **kwargs)

        # Atualiza totais da venda
        self.venda.calcular_totais().save()

    def delete(self, *args, **kwargs):
        # Devolve estoque ao deletar item
        if self.lote:
            self.lote.quantidade_disponivel += self.quantidade
            self.lote.save()

        super().delete(*args, **kwargs)

        # Atualiza totais da venda
        self.venda.calcular_totais().save()

    def subtotal(self):
        preco = self.preco_unitario or Decimal('0.00')
        desconto = self.desconto or Decimal('0.00')
        quantidade = self.quantidade or 0
        return (preco - desconto) * quantidade

    def __str__(self):
        return f"{self.quantidade}x {self.produto.nome} - {self.subtotal()} MT"