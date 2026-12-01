from django import forms


class MarketplaceCredentialForm(forms.Form):
    account_label = forms.CharField(max_length=180, required=False, label="Nome desta conta")

    def __init__(self, *args, provider, connection=None, existing=None, initial=None, **kwargs):
        super().__init__(*args, initial=initial, **kwargs)
        self.provider = provider
        existing = existing or {}
        editing = connection is not None

        def add(name, label, *, secret=False, required=True, help_text="", max_length=1000):
            self.fields[name] = forms.CharField(
                max_length=max_length,
                required=(required and not editing),
                label=label,
                help_text=help_text,
                strip=True,
                widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password", "class": "form-control"}) if secret else forms.TextInput(attrs={"class": "form-control"}),
            )

        if provider == "amazon":
            add("client_id", "Credential ID", secret=True, help_text="ID de credencial da Amazon Creators API.")
            add("client_secret", "Credential Secret", secret=True)
            add("partner_tag", "Partner Tag / Tracking ID")
            self.fields["marketplace"] = forms.ChoiceField(
                label="Marketplace", choices=[("www.amazon.com.br", "Amazon Brasil")],
                initial="www.amazon.com.br", widget=forms.Select(attrs={"class": "form-select"}), required=True,
            )
        elif provider == "mercado_livre":
            add("client_id", "Client ID / APP ID", secret=True)
            add("client_secret", "Client Secret", secret=True)
            add("redirect_uri", "Redirect URI", required=True, help_text="Precisa ser idêntica à cadastrada no DevCenter.", max_length=1000)
        elif provider == "magalu":
            add("client_id", "Client ID", secret=True)
            add("client_secret", "Client Secret", secret=True)
            add("redirect_uri", "Redirect URI", required=True, help_text="Precisa ser idêntica à cadastrada no ID Magalu.", max_length=1000)
            add("scopes", "Escopos OAuth", required=False, help_text="Ex.: open:order-order-seller:read", max_length=500)
        elif provider == "shopee":
            add("app_id", "App ID", secret=True, help_text="Credencial da Open API de afiliados, não é o ID de login.")
            add("app_secret", "App Secret / Senha da API", secret=True, help_text="Não use sua senha pessoal da Shopee.")
            add("affiliate_id", "ID de afiliado", required=False, max_length=120)
        else:
            raise ValueError("Provedor não suportado pelo formulário.")

        # No formulário de edição, todos os valores podem ser mantidos em branco.
        # Segredos nunca são repopulados no HTML.
        if editing:
            for name in self.fields:
                if name not in {"account_label", "marketplace"}:
                    self.fields[name].required = False
                if name in {"client_id", "client_secret", "app_id", "app_secret"}:
                    self.fields[name].widget.attrs["placeholder"] = "Deixe vazio para manter o valor salvo"
        for name in self.fields:
            self.fields[name].widget.attrs.setdefault("class", "form-control")


class MetaApplicationCredentialForm(forms.Form):
    label = forms.CharField(max_length=120, label="Nome desta aplicação", widget=forms.TextInput(attrs={"class": "form-control"}))
    app_id = forms.CharField(max_length=120, label="Meta App ID", widget=forms.TextInput(attrs={"class": "form-control"}))
    app_secret = forms.CharField(max_length=300, label="Meta App Secret", required=False, widget=forms.PasswordInput(render_value=False, attrs={"class": "form-control", "autocomplete": "new-password"}))
    api_version = forms.CharField(max_length=20, initial="v25.0", label="Versão da Graph API", widget=forms.TextInput(attrs={"class": "form-control"}))
    redirect_uri = forms.URLField(max_length=500, label="Redirect URI", widget=forms.URLInput(attrs={"class": "form-control"}))
    scopes = forms.CharField(max_length=500, initial="ads_read,business_management,pages_show_list,pages_read_engagement,instagram_basic", label="Permissões (separadas por vírgula)", widget=forms.TextInput(attrs={"class": "form-control"}))


class AmazonConnectionForm(forms.Form):
    """Compatibilidade com o formulário antigo da Central de Integrações."""
    client_id = forms.CharField(max_length=300, label="Credential ID")
    client_secret = forms.CharField(max_length=500, label="Credential Secret", widget=forms.PasswordInput(render_value=False))
    partner_tag = forms.CharField(max_length=120, label="Partner Tag")
    marketplace = forms.ChoiceField(choices=[("www.amazon.com.br", "Amazon Brasil")], initial="www.amazon.com.br")
