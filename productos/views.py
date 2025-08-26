from django.shortcuts import render
from .models import Produto, Categoria, Fornecedor
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator


# Listar categorias
def categorias_list(request):
    categorias = Categoria.objects.all()

    search = request.GET.get('search', '')
    if search:
        categorias = categorias.filter(nome__icontains=search)

    paginator = Paginator(categorias, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "productos/categorias.html", {
        "categorias": page_obj,
        "page_obj": page_obj,
        "search": search,
    })


def criar_categoria(request):
    if request.method == "POST":
        nome = request.POST.get("nome")
        tipo = request.POST.get("tipo")
        descricao = request.POST.get("descricao")

        categoria = Categoria.objects.create(
            nome=nome,
            tipo=tipo,
            descricao=descricao
        )
        print(categoria)
        categoria.save()

        return redirect('categorias_list')

    return render(request, "productos/nova_categoria.html")


# Excluir categoria
def remover_categoria(request, categoria_id):
    categoria = get_object_or_404(Categoria, pk=categoria_id)
    categoria.delete()
    return redirect("categorias_list")


# Listar productos
def productos_list(request):
    # Obtém todos os productos
    productos = Produto.objects.all()

    # Filtro por nome
    search = request.GET.get('search', '')
    if search:
        productos = productos.filter(nome__icontains=search)

    # Paginação: 5 productos por página
    paginator = Paginator(productos, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "productos/productos.html", {
        "productos": page_obj,
        "page_obj": page_obj,
        "search": search,  # útil para manter o valor no input
    })


def cadastrar_producto(request):
    categorias = Categoria.objects.all()
    fornecedores = Fornecedor.objects.all()

    if request.method == "POST":
        nome = request.POST.get("nome")
        categoria_id = request.POST.get("categoria")
        fornecedor_id = request.POST.get("fornecedor")
        codigo_barras = request.POST.get("codigo_barras")
        preco_venda = request.POST.get("preco_venda")
        preco_compra = request.POST.get("preco_compra")
        estoque_minimo = request.POST.get("estoque_minimo")

        # campos opcionais
        forma_farmaceutica = request.POST.get("forma_farmaceutica") or None
        dosagem = request.POST.get("dosagem") or None
        nivel_prescricao = request.POST.get("nivel_prescricao") or None
        principio_ativo = request.POST.get("principio_ativo") or None
        controlado = request.POST.get("controlado") == "on"

        categoria = get_object_or_404(Categoria, id=categoria_id) if categoria_id else None
        fornecedor = get_object_or_404(Fornecedor, id=fornecedor_id) if fornecedor_id else None

        produto = Produto(
            nome=nome,
            categoria=categoria,
            fornecedor=fornecedor,
            codigo_barras=codigo_barras,
            preco_venda=preco_venda,
            preco_compra=preco_compra,
            estoque_minimo=estoque_minimo,
            forma_farmaceutica=forma_farmaceutica,
            dosagem=dosagem,
            nivel_prescricao=nivel_prescricao,
            principio_ativo=principio_ativo,
            controlado=controlado
        )
        produto.save()

        messages.success(request, "✅ Produto cadastrado com sucesso!")
        return redirect("productos_list")

    return render(request, "productos/novo_produto.html", {
        "categorias": categorias,
        "fornecedores": fornecedores
    })


# Excluir producto
def remover_producto(request, producto_id):
    producto = get_object_or_404(Produto, pk=producto_id)
    producto.delete()
    return redirect("productos_list")
