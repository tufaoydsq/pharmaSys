from clientes.models import Cliente





def criar_cliente(request):
    if request.method == "POST":
        nome_cliente = request.POST['nome_cliente']
        telefone_cliente = request.POST['telefone_cliente']
        email_cliente = request.POST['email_cliente']

        cliente =Cliente.objects.create(
            nome=nome_cliente,
            telefone=telefone_cliente,
            email=email_cliente,


        )
        cliente.save()

    return render(request, 'clientes/clientes.html')
