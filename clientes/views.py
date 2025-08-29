from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from pyexpat.errors import messages

from .models import Cliente

# ---------- CRIAR CLIENTE ----------
def criar_cliente(request):
    if request.method == "POST":
        nome_cliente = request.POST.get('nome')
        telefone_cliente = request.POST.get("phone")
        email_cliente = request.POST.get("email")

        # Criação do fornecedor
        cliente = Cliente.objects.create(
            nome=nome_cliente,
            telefone=telefone_cliente,
            email=email_cliente,

        )
        print(cliente)
        cliente.save()

        return redirect("listar_cliente")

    return render(request, "clientes/novos_clientes.html")


# ---------- LISTAR CLIENTES ----------
# Listar fornecedores
def listar_cliente(request):
    # Obtém todos os fornecedores
    cliente = Cliente.objects.all()
    # Filtro por nome
    search = request.GET.get('search', '')
    if search:
        cliente = Cliente.filter(nome__icontains=search)

    # Paginação: 5 fornecedores por página
    paginator = Paginator(cliente, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "clientes/clientes.html", {
        "cliente": page_obj,
        "page_obj": page_obj,
        "search": search,  # útil para manter o valor no input
    })

# ---------- EDITAR CLIENTE ----------
def editar_cliente(request, cliente_id):
    cliente = get_object_or_404(Cliente, id=cliente_id)

    if request.method == "POST":
        cliente.nome = request.POST.get('nome')       # ✅ agora é "nome"
        cliente.telefone = request.POST.get("telefone")  # ✅ garantir que no template o name="telefone"
        cliente.email = request.POST.get("email")

        cliente.save()
        return redirect("listar_cliente")

    context = {
        "cliente": cliente,
    }
    return render(request, "clientes/novos_clientes.html", context)



def deletar_cliente(request, cliente_id):
    cliente = get_object_or_404(Cliente, pk=cliente_id)
    cliente.delete()
    return redirect("listar_cliente")
