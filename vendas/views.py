from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.http import JsonResponse
from django.db import transaction
from django.db.models import Sum, F, Q, Count
from django.contrib import messages
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import datetime, timedelta
import json

from django.views.decorators.csrf import csrf_exempt

from productos.models import Produto, Lote
from .models import Venda, ItemVenda

from clientes.models import Cliente


@login_required
def listar_vendas(request):
    """Lista todas as vendas com filtros e paginação"""
    # Filtros

    data_inicio = request.GET.get('data_inicio', '')
    data_fim = request.GET.get('data_fim', '')
    cliente = request.GET.get('cliente', '')

    vendas = Venda.objects.select_related('cliente', 'atendente').prefetch_related('itemvenda_set__produto')

    # Aplicar filtros

    if data_inicio:
        vendas = vendas.filter(data_venda__date__gte=data_inicio)
    if data_fim:
        vendas = vendas.filter(data_venda__date__lte=data_fim)
    if cliente:
        vendas = vendas.filter(cliente__nome__icontains=cliente)

    # Ordenação
    ordenacao = request.GET.get('ordenacao', '-data_venda')
    vendas = vendas.order_by(ordenacao)

    # Paginação
    paginator = Paginator(vendas, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Estatísticas
    total_vendas = vendas.count()
    vendas_hoje = Venda.objects.filter(
        data_venda__date=timezone.now().date(),

    ).count()

    total_mensal = Venda.objects.filter(
        data_venda__month=timezone.now().month,
        data_venda__year=timezone.now().year,

    ).aggregate(total=Sum('total'))['total'] or 0

    context = {
        'page_obj': page_obj,
        'total_vendas': total_vendas,
        'vendas_hoje': vendas_hoje,
        'total_mensal': total_mensal,
        'filtros': {

            'data_inicio': data_inicio,
            'data_fim': data_fim,
            'cliente': cliente,
            'ordenacao': ordenacao
        }
    }

    return render(request, 'vendas/listar_vendas.html', context)


@login_required
@transaction.atomic
def criar_venda(request):
    """Cria uma nova venda com todos os itens"""
    if request.method == 'POST':
        try:
            # Obter dados do formulário
            cliente_id = request.POST.get('cliente')
            forma_pagamento = request.POST.get('forma_pagamento')
            observacoes = request.POST.get('observacoes', '')
            itens_json = request.POST.get('itens_venda')

            if not itens_json:
                messages.error(request, 'Nenhum item adicionado à venda')
                return redirect('criar_venda')

            itens = json.loads(itens_json)

            # Validar se há itens
            if not itens:
                messages.error(request, 'Nenhum item adicionado à venda')
                return redirect('criar_venda')

            # Criar a venda
            venda = Venda(
                cliente=Cliente.objects.get(id=cliente_id) if cliente_id else None,
                atendente=request.user,
                forma_pagamento=forma_pagamento,
                observacoes=observacoes,

            )

            # Calcular totais
            total_venda = 0
            total_desconto = 0

            # Primeiro salvar a venda para ter ID
            venda.save()

            # Processar cada item
            for item_data in itens:
                produto = Produto.objects.get(id=item_data['produto_id'])
                quantidade = int(item_data['quantidade'])
                preco_unitario = float(item_data['preco_unitario'])
                desconto = float(item_data.get('desconto', 0))

                # Verificar estoque
                estoque_disponivel = produto.estoque_total()
                if estoque_disponivel < quantidade:
                    raise Exception(f'Estoque insuficiente para {produto.nome}. Disponível: {estoque_disponivel}')

                # Encontrar lote adequado (FIFO)
                lotes_disponiveis = Lote.objects.filter(
                    produto=produto,
                    quantidade_disponivel__gt=0,
                    data_validade__gte=timezone.now().date()
                ).order_by('data_validade')

                quantidade_restante = quantidade
                lotes_usados = []

                for lote in lotes_disponiveis:
                    if quantidade_restante <= 0:
                        break

                    qtd_usar = min(quantidade_restante, lote.quantidade_disponivel)
                    lotes_usados.append((lote, qtd_usar))
                    quantidade_restante -= qtd_usar

                if quantidade_restante > 0:
                    raise Exception(f'Estoque insuficiente para {produto.nome}')

                # Criar item de venda e atualizar lotes
                for lote, qtd_usar in lotes_usados:
                    item_venda = ItemVenda(
                        venda=venda,
                        produto=produto,
                        lote=lote,
                        quantidade=qtd_usar,
                        preco_unitario=preco_unitario,
                        desconto=desconto
                    )
                    item_venda.save()

                    # Atualizar estoque do lote
                    lote.quantidade_disponivel -= qtd_usar
                    lote.save()

                # Calcular totais
                subtotal = (preco_unitario - desconto) * quantidade
                total_venda += subtotal
                total_desconto += desconto * quantidade

            # Atualizar totais da venda
            venda.total = total_venda
            venda.total_desconto = total_desconto
            venda.save()

            messages.success(request, f'Venda #{venda.id} criada com sucesso!')
            return redirect('detalhes_venda', venda_id=venda.id)

        except Exception as e:
            messages.error(request, f'Erro ao criar venda: {str(e)}')
            return redirect('criar_venda')

    # GET request - mostrar formulário
    clientes = Cliente.objects.all().order_by('nome')
    produtos = Produto.objects.filter(
        Q(lote__quantidade_disponivel__gt=0) |
        Q(lote__data_validade__gte=timezone.now().date())
    ).distinct().select_related('categoria', 'fornecedor')

    formas_pagamento = Venda.FORMA_PAGAMENTO_CHOICES

    context = {
        'clientes': clientes,
        'produtos': produtos,
        'formas_pagamento': formas_pagamento,
        'total_venda': 0
    }

    return render(request, 'vendas/criar_venda.html', context)


@login_required
def editar_venda(request, venda_id):
    """Edita uma venda existente"""
    venda = get_object_or_404(Venda, id=venda_id)

    # Verificar permissões
    if venda.status != 'pendente':
        messages.error(request, 'Apenas vendas pendentes podem ser editadas')
        return redirect('listar_vendas')

    if request.method == 'POST':
        try:
            with transaction.atomic():
                # Obter dados do formulário
                cliente_id = request.POST.get('cliente')
                forma_pagamento = request.POST.get('forma_pagamento')
                observacoes = request.POST.get('observacoes', '')

                # Atualizar dados básicos
                venda.cliente = Cliente.objects.get(id=cliente_id) if cliente_id else None
                venda.forma_pagamento = forma_pagamento
                venda.observacoes = observacoes
                venda.save()

                messages.success(request, f'Venda #{venda.id} atualizada com sucesso!')
                return redirect('detalhes_venda', venda_id=venda.id)

        except Exception as e:
            messages.error(request, f'Erro ao editar venda: {str(e)}')

    # GET request - mostrar formulário
    clientes = Cliente.objects.all().order_by('nome')
    formas_pagamento = Venda.FORMA_PAGAMENTO_CHOICES

    context = {
        'venda': venda,
        'clientes': clientes,
        'formas_pagamento': formas_pagamento,
        'itens': venda.itemvenda_set.select_related('produto', 'lote')
    }

    return render(request, 'vendas/editar_venda.html', context)


@login_required
@permission_required('vendas.cancelar_venda', raise_exception=True)
def deletar_venda(request, venda_id):
    """Cancela/Deleta uma venda (devolve estoque)"""
    venda = get_object_or_404(Venda, id=venda_id)

    if request.method == 'POST':
        try:
            with transaction.atomic():
                motivo = request.POST.get('motivo', '')

                # Devolver estoque para cada item
                for item in venda.itemvenda_set.select_related('lote'):
                    if item.lote:
                        item.lote.quantidade_disponivel += item.quantidade
                        item.lote.save()

                # Marcar venda como cancelada
                venda.status = 'cancelada'
                if motivo:
                    venda.observacoes = f"{venda.observacoes or ''}\nCancelamento: {motivo}"
                venda.save()

                messages.success(request, f'Venda #{venda.id} cancelada com sucesso!')
                return redirect('listar_vendas')

        except Exception as e:
            messages.error(request, f'Erro ao cancelar venda: {str(e)}')
            return redirect('detalhes_venda', venda_id=venda.id)

    # GET request - mostrar confirmação
    return render(request, 'vendas/confirmar_cancelamento.html', {'venda': venda})


# Views adicionais para funcionalidades extras
@login_required
def detalhes_venda(request, venda_id):
    """Mostra os detalhes de uma venda específica"""
    venda = get_object_or_404(Venda.objects.select_related('cliente', 'atendente'), id=venda_id)
    itens = venda.itemvenda_set.select_related('produto', 'lote')

    context = {
        'venda': venda,
        'itens': itens
    }

    return render(request, 'vendas/detalhes_venda.html', context)


@login_required
def buscar_produtos(request):
    """API para buscar produtos (usado pelo AJAX)"""
    termo = request.GET.get('q', '')

    if not termo:
        return JsonResponse({'produtos': []})

    produtos = Produto.objects.filter(
        Q(nome__icontains=termo) |
        Q(codigo_barras__icontains=termo) |
        Q(principio_ativo__icontains=termo)
    ).filter(
        Q(lote__quantidade_disponivel__gt=0) |
        Q(lote__data_validade__gte=timezone.now().date())
    ).distinct()[:10]

    resultados = []
    for produto in produtos:
        resultados.append({
            'id': produto.id,
            'nome': produto.nome,
            'codigo_barras': produto.codigo_barras,
            'preco_venda': float(produto.preco_venda),
            'controlado': produto.controlado,
            'estoque_total': produto.estoque_total(),
            'categoria': produto.categoria.nome if produto.categoria else '',
            'fornecedor': produto.fornecedor.nome if produto.fornecedor else ''
        })

    return JsonResponse({'produtos': resultados})


@login_required
def criar_cliente_rapido(request):
    """API para criar cliente rapidamente"""
    if request.method == 'POST':
        try:
            nome = request.POST.get('nome')
            telefone = request.POST.get('telefone')
            email = request.POST.get('email', '')

            if not nome or not telefone:
                return JsonResponse({'success': False, 'error': 'Nome e telefone são obrigatórios'})

            cliente = Cliente.objects.create(
                nome=nome,
                telefone=telefone,
                email=email
            )

            return JsonResponse({

                'cliente': {
                    'id': cliente.id,
                    'nome': cliente.nome,
                    'telefone': cliente.telefone
                }
            })

        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    return JsonResponse({'success': False, 'error': 'Método não permitido'})




@csrf_exempt
def api_produtos(request):
    """Retorna todos os produtos disponíveis"""
    if request.method == 'GET':
        try:
            # Buscar produtos com estoque disponível
            produtos = Produto.objects.filter(
                Q(lote__quantidade_disponivel__gt=0) |
                Q(lote__data_validade__gte=timezone.now().date())
            ).distinct().select_related('categoria', 'fornecedor')

            produtos_data = []
            for produto in produtos:
                produtos_data.append({
                    'id': produto.id,
                    'nome': produto.nome,
                    'preco_venda': float(produto.preco_venda),
                    'controlado': produto.controlado,
                    'estoque_total': produto.estoque_total(),
                    'categoria': produto.categoria.nome if produto.categoria else '',
                    'fornecedor': produto.fornecedor.nome if produto.fornecedor else ''
                })

            return JsonResponse(produtos_data, safe=False)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    return JsonResponse({'error': 'Método não permitido'}, status=405)


@csrf_exempt
def api_buscar_produtos(request):
    """Busca produtos por nome"""
    if request.method == 'GET':
        try:
            nome = request.GET.get('nome', '')

            if not nome:
                return JsonResponse([], safe=False)

            # Busca por nome
            produtos = Produto.objects.filter(
                Q(nome__icontains=nome)
            ).filter(
                Q(lote__quantidade_disponivel__gt=0) |
                Q(lote__data_validade__gte=timezone.now().date())
            ).distinct()[:10]

            produtos_data = []
            for produto in produtos:
                produtos_data.append({
                    'id': produto.id,
                    'nome': produto.nome,
                    'preco_venda': float(produto.preco_venda),
                    'controlado': produto.controlado,
                    'estoque_total': produto.estoque_total(),
                    'categoria': produto.categoria.nome if produto.categoria else '',
                    'fornecedor': produto.fornecedor.nome if produto.fornecedor else ''
                })

            return JsonResponse(produtos_data, safe=False)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    return JsonResponse({'error': 'Método não permitido'}, status=405)


@csrf_exempt
def api_criar_cliente(request):
    """Cria um novo cliente via API"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)

            # Verificar se cliente já existe pelo telefone
            telefone = data.get('telefone')
            if telefone and Cliente.objects.filter(telefone=telefone).exists():
                return JsonResponse({'error': 'Já existe um cliente com este telefone'}, status=400)

            cliente = Cliente.objects.create(
                nome=data.get('nome'),
                telefone=telefone,
                email=data.get('email', '')
            )

            return JsonResponse({
                'id': cliente.id,
                'nome': cliente.nome,
                'telefone': cliente.telefone,
                'email': cliente.email
            })

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'error': 'Método não permitido'}, status=405)