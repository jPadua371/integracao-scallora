from django.db import migrations, models


def seed_tutorials(apps, schema_editor):
    Tutorial = apps.get_model("integrations", "IntegrationTutorial")
    tutorials = [
        {
            "provider": "amazon",
            "title": "Amazon Associates — Creators API",
            "steps": [
                "Mantenha uma conta Amazon Associates ativa e confirme que sua conta recebeu acesso à Creators API na região Brasil.",
                "No painel de desenvolvedor da Amazon, gere o Credential ID e o Credential Secret de acordo com a versão regional de suas credenciais.",
                "Informe as credenciais e o Partner Tag da loja Amazon Brasil na Central de Integrações. O Scallora guarda esses campos cifrados.",
                "A geração de URL automática está disponível para produto com ASIN identificável na URL. O sistema consulta GetItems e confere domínio Amazon Brasil e Partner Tag retornado.",
                "A Creators API de catálogo não importa histórico de comissões. Use o modelo Scallora para comissões históricas e confirme BRL e ID externo por linha.",
            ],
            "references": [{"label": "Guia oficial Creators API — cURL e GetItems", "url": "https://affiliate-program.amazon.com/creatorsapi/docs/en-us/get-started/using-curl"}],
            "notice": "A emissão de token não prova por si só a aprovação final da conta para catálogo, nem garante comissão em toda compra. A chamada GetItems com suas credenciais reais está NÃO TESTADA, EXIGE API.",
        },
        {
            "provider": "magalu",
            "title": "Magalu — ID Magalu e pedidos seller",
            "steps": [
                "Crie um cliente de aplicação no portal Magalu Devs e obtenha client_id e client_secret.",
                "Cadastre como Redirect URI a URL exibida em MAGALU_REDIRECT_URI no ambiente do Scallora. Ela deve coincidir exatamente com o painel da aplicação.",
                "Solicite apenas escopos seller autorizados para o seu aplicativo. Defina MAGALU_SCOPES no ambiente antes de conectar.",
                "Clique em Autorizar com ID Magalu, entre com a conta da organização/loja e selecione o tenant quando o provedor solicitar.",
                "Após OAuth, use Testar conexão e Sincronizar pedidos seller. Essa API retorna pedidos de vendedores; os registros são mantidos fora do LTV e não são tratados como comissões de afiliado.",
                "Para importar comissões históricas de afiliado, use o arquivo no modelo Scallora. A leitura de pedidos Magalu com credenciais reais está NÃO TESTADA, EXIGE API.",
            ],
            "references": [
                {"label": "Autorização OAuth 2.0 — ID Magalu", "url": "https://developers.magalu.com/docs/first-steps/create-an-application/authentication-authorization/index.html"},
                {"label": "API oficial de consulta de pedidos seller", "url": "https://developers.magalu.com/docs/apis/orders/ref/seller-v-1-get-order-list/index.html"},
            ],
            "notice": "A autorização OAuth não confirma automaticamente acesso ao endpoint de pedidos. Valide escopos, tenant e contrato de resposta em homologação antes de produção.",
        },
        {
            "provider": "mercado_livre",
            "title": "Mercado Livre — OAuth e conta autorizada",
            "steps": [
                "Crie uma aplicação no portal de desenvolvedores do Mercado Livre e configure a Redirect URI igual a MERCADOLIVRE_REDIRECT_URI.",
                "Cadastre MERCADOLIVRE_CLIENT_ID, MERCADOLIVRE_CLIENT_SECRET e MERCADOLIVRE_REDIRECT_URI no ambiente do servidor; nunca coloque o segredo no JavaScript ou em repositório público.",
                "Clique em Conectar com Mercado Livre e autorize com a conta que deve pertencer ao Scallora.",
                "O retorno troca o authorization code por tokens e consulta /users/me para identificar a conta. O refresh token rotativo é substituído no banco sempre que renovado.",
                "Nesta entrega, a conexão valida identidade OAuth; não lê comissões de afiliado nem gera links afiliados automaticamente.",
                "Para gerar um link de afiliado, use o Gerador de Links ou a Barra de Afiliados no Portal do Afiliado oficial. Cole a URL do produto, gere e copie o link retornado pelo próprio Mercado Livre. Não use o OAuth de vendedor como substituto da conta de afiliado.",
                "O link gerado manualmente ainda não é importado automaticamente para o registro do produto nesta versão. O histórico de comissões pode ser importado pelo modelo Scallora.",
            ],
            "references": [
                {"label": "Documentação oficial de autenticação e autorização da API", "url": "https://developers.mercadolivre.com.br/pt_br/autenticacao-e-autorizacao"},
                {"label": "Central oficial do programa de afiliados — gerar links", "url": "https://www.mercadolivre.com.br/l/afiliados-gere-seus-links"},
            ],
            "notice": "OAuth seller e geração manual de link de afiliado são fluxos distintos. OAuth e /users/me NÃO TESTADOS com credenciais reais nesta entrega: EXIGE API.",
        },
        {
            "provider": "shopee",
            "title": "Shopee — importação de histórico",
            "steps": [
                "Confira no portal oficial da sua conta afiliada quais relatórios e formatos de exportação estão disponíveis para sua conta/região.",
                "Para gerar link, entre no Portal de Afiliados ou na área Afiliados do aplicativo Shopee, escolha o produto/loja e use a função oficial de obter/compartilhar link. A conversão de link existente também é feita pelo recurso Link de Conversão.",
                "O Scallora ainda não possui conector técnico/API de afiliados Shopee verificado nem fluxo automático de geração/importação de links. Não informe senha, cookie de sessão ou token fora de um conector oficial aprovado.",
                "Quando houver exportação que contenha ID externo estável, comissão, status, data e moeda, normalize as colunas para o modelo Scallora e selecione Shopee na importação.",
                "A importação atual aceita somente BRL e exige ID externo único por linha e dentro do arquivo. Valores em outra moeda ou sem identificador são rejeitados para evitar mistura e duplicidade.",
            ],
            "references": [{"label": "Central de Ajuda oficial Shopee — gerar links de afiliado", "url": "https://help.shopee.com.br/portal/10/article/128461-Passo-a-Passo-para-Gerar-Seus-Links-de-Afiliado"}],
            "notice": "Geração via portal/app manual é documentada pela Shopee; integração automatizada/API permanece NÃO IMPLEMENTADA / NÃO TESTADA, EXIGE API e contrato técnico oficial.",
        },
    ]
    for item in tutorials:
        Tutorial.objects.update_or_create(provider=item["provider"], defaults=item)


def remove_tutorials(apps, schema_editor):
    apps.get_model("integrations", "IntegrationTutorial").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("integrations", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="IntegrationTutorial",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(choices=[("amazon", "Amazon Associates / Creators API"), ("magalu", "Magalu"), ("mercado_livre", "Mercado Livre"), ("shopee", "Shopee")], max_length=32, unique=True)),
                ("title", models.CharField(max_length=180)),
                ("steps", models.JSONField(blank=True, default=list)),
                ("references", models.JSONField(blank=True, default=list)),
                ("notice", models.TextField(blank=True)),
                ("active", models.BooleanField(default=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["provider"], "verbose_name": "tutorial de integração", "verbose_name_plural": "tutoriais de integração"},
        ),
        migrations.RunPython(seed_tutorials, remove_tutorials),
    ]
