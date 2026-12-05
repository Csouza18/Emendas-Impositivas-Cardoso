from decimal import Decimal, InvalidOperation

from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import Emenda, Usuario, Vereador


def converter_valor(texto):
    """Converte '15.000,00', 'R$ 15000,00' ou '15000.00' em Decimal."""
    limpo = str(texto or "").replace("R$", "").replace(" ", "").strip()
    if not limpo:
        raise forms.ValidationError("Informe o valor em reais (ex.: 15.000,00).")
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    try:
        valor = Decimal(limpo).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise forms.ValidationError("Informe o valor em reais (ex.: 15.000,00).")
    if valor <= 0:
        raise forms.ValidationError("Informe um valor maior que zero.")
    return valor


class LoginForm(forms.Form):
    email = forms.EmailField(label="E-mail", widget=forms.EmailInput(attrs={"autocomplete": "username"}))
    senha = forms.CharField(label="Senha", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))


class EmendaForm(forms.ModelForm):
    valor = forms.CharField(label="Valor (R$)", widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "Ex.: 15.000,00"}))

    class Meta:
        model = Emenda
        fields = ["exercicio", "numero", "autores", "valor", "area", "beneficiario", "finalidade", "situacao", "dotacao", "projeto_pdf", "lei_pdf"]
        widgets = {
            "autores": forms.CheckboxSelectMultiple,
            "numero": forms.TextInput(attrs={"placeholder": "Ex.: 0010-2026"}),
            "beneficiario": forms.TextInput(attrs={"placeholder": "Unidade, entidade ou órgão que recebe o recurso"}),
            "finalidade": forms.Textarea(attrs={"rows": 3, "maxlength": 300}),
            "projeto_pdf": forms.ClearableFileInput(attrs={"accept": "application/pdf,.pdf"}),
            "lei_pdf": forms.ClearableFileInput(attrs={"accept": "application/pdf,.pdf"}),
            "dotacao": forms.TextInput(attrs={"placeholder": "Ex.: 10.301.0010.2.015 – 4.4.90.52 – Ficha 123"}),
        }
        error_messages = {
            "autores": {"required": "Marque pelo menos um vereador autor."},
            "beneficiario": {"required": "Informe quem recebe o recurso."},
            "finalidade": {"required": "Descreva a finalidade da emenda."},
            "numero": {"required": "Informe o número da emenda."},
            "area": {"required": "Selecione a área da emenda."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["autores"].queryset = Vereador.objects.filter(ativo=True)
        if not self.instance.pk:
            self.fields["exercicio"].initial = 2027

    def clean_valor(self):
        return converter_valor(self.cleaned_data.get("valor"))

    def clean_numero(self):
        return self.cleaned_data["numero"].strip()

    def clean(self):
        dados = super().clean()
        exercicio, numero = dados.get("exercicio"), dados.get("numero")
        if exercicio and numero:
            existe = Emenda.objects.filter(exercicio=exercicio, numero__iexact=numero).exclude(pk=self.instance.pk)
            if existe.exists():
                self.add_error("numero", "Esta emenda já está cadastrada neste exercício.")
        return dados


class AtualizarEmendaForm(forms.Form):
    """Atualização feita pela lista interna: situação e, se faltar, o valor."""

    situacao = forms.ChoiceField(label="Situação da execução", choices=Emenda.Situacao.choices)
    valor = forms.CharField(label="Valor (R$)", required=False)
    dotacao = forms.CharField(label="Dotação orçamentária", required=False, max_length=160)

    def clean_valor(self):
        texto = self.cleaned_data.get("valor")
        return converter_valor(texto) if texto else None


class AnexarPdfForm(forms.ModelForm):
    class Meta:
        model = Emenda
        fields = ["projeto_pdf"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["projeto_pdf"].required = True
        self.fields["projeto_pdf"].error_messages["required"] = "Selecione o arquivo PDF."


class AnexarLeiForm(forms.ModelForm):
    class Meta:
        model = Emenda
        fields = ["lei_pdf"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lei_pdf"].required = True
        self.fields["lei_pdf"].error_messages["required"] = "Selecione o arquivo PDF da lei aprovada."


class UsuarioCriarForm(forms.ModelForm):
    senha1 = forms.CharField(label="Senha provisória", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    senha2 = forms.CharField(label="Confirmar senha", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = Usuario
        fields = ["nome", "email", "perfil"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe um usuário com este e-mail.")
        return email

    def clean(self):
        dados = super().clean()
        s1, s2 = dados.get("senha1"), dados.get("senha2")
        if s1 and s2 and s1 != s2:
            self.add_error("senha2", "As senhas não conferem.")
        elif s1:
            provisorio = Usuario(nome=dados.get("nome", ""), email=dados.get("email", ""))
            try:
                validate_password(s1, user=provisorio)
            except forms.ValidationError as erro:
                self.add_error("senha1", erro)
        return dados

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.set_password(self.cleaned_data["senha1"])
        usuario.trocar_senha = True
        if commit:
            usuario.save()
        return usuario


class RedefinirSenhaForm(forms.Form):
    senha = forms.CharField(label="Nova senha provisória", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_senha(self):
        senha = self.cleaned_data["senha"]
        validate_password(senha, user=self.usuario)
        return senha
