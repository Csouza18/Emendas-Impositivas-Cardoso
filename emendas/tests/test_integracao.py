"""Testes de integração: requisições HTTP completas passando por URLs, views, formulários,
templates, middleware e banco de dados (RF01-RF04, RNF01, RNF02)."""
import shutil
import tempfile
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from emendas.models import Emenda, Usuario

from .utilitarios import SENHA, criar_emenda, criar_usuario, criar_vereador, pdf, pdf_com_texto

MEDIA_TESTE = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
class BaseIntegracao(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TESTE, ignore_errors=True)
        super().tearDownClass()

    def entrar(self, email="servidor@teste.com", senha=SENHA):
        return self.client.post(reverse("emendas:entrar"), {"email": email, "senha": senha})


class PainelPublicoTests(BaseIntegracao):
    def setUp(self):
        self.marta = criar_vereador("Marta Cristina de Assunção")
        self.leandro = criar_vereador("Leandro de Almeida Donato")
        self.e1 = criar_emenda("0001-2026", autores=[self.leandro], valor="38909.14", beneficiario="UBS de Vila Alves")
        self.e7 = criar_emenda("0007-2026", autores=[self.marta], valor="21129.87", beneficiario="Centro de Saúde II",
                               situacao=Emenda.Situacao.CONCLUIDA)

    def test_painel_abre_sem_login_e_mostra_totais(self):
        resposta = self.client.get(reverse("emendas:painel"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "UBS de Vila Alves")
        self.assertContains(resposta, "R$ 60.039,01")
        self.assertContains(resposta, "Emendas por vereador autor")

    def test_filtro_por_vereador(self):
        resposta = self.client.get(reverse("emendas:painel"), {"vereador": self.marta.pk})
        self.assertContains(resposta, "Centro de Saúde II")
        self.assertNotContains(resposta, "UBS de Vila Alves")

    def test_filtro_por_situacao_e_busca(self):
        resposta = self.client.get(reverse("emendas:painel"), {"situacao": "concluida", "busca": "Centro"})
        self.assertContains(resposta, "1 emenda(s) encontrada(s)")

    def test_situacao_aparece_com_texto_e_nao_so_cor(self):
        resposta = self.client.get(reverse("emendas:painel"))
        self.assertContains(resposta, "Concluída")
        self.assertContains(resposta, "Não iniciada")

    def test_painel_nao_expoe_quem_registrou(self):
        usuario = criar_usuario(email="interno@teste.com")
        self.e1.registrado_por = usuario
        self.e1.save()
        self.assertNotContains(self.client.get(reverse("emendas:painel")), "interno@teste.com")

    def test_texto_com_script_e_escapado(self):
        criar_emenda("0002-2026", beneficiario="<script>alert(1)</script>")
        resposta = self.client.get(reverse("emendas:painel"))
        self.assertNotContains(resposta, "<script>alert(1)</script>")
        self.assertContains(resposta, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_busca_com_tentativa_de_sql_injection(self):
        resposta = self.client.get(reverse("emendas:painel"), {"busca": "' OR 1=1 --"})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "0 emenda(s) encontrada(s)")

    def test_exporta_csv(self):
        resposta = self.client.get(reverse("emendas:exportar_csv"), {"vereador": self.leandro.pk})
        self.assertEqual(resposta["Content-Type"], "text/csv; charset=utf-8")
        conteudo = resposta.content.decode("utf-8-sig")
        self.assertIn("0001-2026", conteudo)
        self.assertIn("38909,14", conteudo)
        self.assertNotIn("0007-2026", conteudo)

    def test_detalhe_mostra_pdf_quando_anexado(self):
        self.e1.projeto_pdf.save("emenda.pdf", pdf(), save=True)
        resposta = self.client.get(reverse("emendas:detalhe", args=[self.e1.pk]))
        self.assertContains(resposta, "<iframe")
        self.assertContains(resposta, "Baixar PDF")

    def test_detalhe_sem_pdf(self):
        resposta = self.client.get(reverse("emendas:detalhe", args=[self.e7.pk]))
        self.assertContains(resposta, "ainda não foi anexado")

    def test_detalhe_inexistente(self):
        self.assertEqual(self.client.get(reverse("emendas:detalhe", args=[999])).status_code, 404)


class AutenticacaoTests(BaseIntegracao):
    def setUp(self):
        self.usuario = criar_usuario()

    def test_area_interna_exige_login(self):
        for nome in ["menu", "cadastrar", "lista", "usuarios", "trocar_senha"]:
            with self.subTest(pagina=nome):
                resposta = self.client.get(reverse(f"emendas:{nome}"))
                self.assertRedirects(resposta, f"{reverse('emendas:entrar')}?next={reverse(f'emendas:{nome}')}")

    def test_login_valido(self):
        self.assertRedirects(self.entrar(), reverse("emendas:menu"))

    def test_login_invalido_mostra_mensagem_generica(self):
        for email in ["servidor@teste.com", "naoexiste@teste.com"]:
            with self.subTest(email=email):
                resposta = self.entrar(email=email, senha="errada123")
                self.assertContains(resposta, "E-mail ou senha incorretos.")

    def test_usuario_inativo_nao_entra(self):
        self.usuario.is_active = False
        self.usuario.save()
        self.assertContains(self.entrar(), "E-mail ou senha incorretos.")

    @override_settings(LOGIN_MAX_TENTATIVAS=5, LOGIN_BLOQUEIO_MINUTOS=15)
    def test_bloqueio_apos_cinco_tentativas(self):
        for _ in range(5):
            resposta = self.entrar(senha="errada123")
        self.assertContains(resposta, "Acesso bloqueado por 15 minutos")
        resposta = self.entrar()  # mesmo com a senha certa
        self.assertContains(resposta, "bloqueado temporariamente")
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.esta_bloqueado())

    def test_sair_encerra_a_sessao(self):
        self.entrar()
        self.client.post(reverse("emendas:sair"))
        resposta = self.client.get(reverse("emendas:menu"))
        self.assertEqual(resposta.status_code, 302)


class CadastroEmendaTests(BaseIntegracao):
    def setUp(self):
        self.usuario = criar_usuario()
        self.vereador = criar_vereador()
        self.client.force_login(self.usuario)

    def dados(self, **extra):
        base = {"exercicio": 2027, "numero": "0010-2026", "autores": [self.vereador.pk], "valor": "15.000,00",
                "area": "saude", "beneficiario": "UBS Teste", "finalidade": "Compra de equipamentos", "situacao": "naoiniciada"}
        base.update(extra)
        return base

    def test_cadastra_emenda_com_pdf_e_publica_no_painel(self):
        resposta = self.client.post(reverse("emendas:cadastrar"), self.dados(projeto_pdf=pdf()))
        self.assertRedirects(resposta, reverse("emendas:lista"))
        emenda = Emenda.objects.get(numero="0010-2026")
        self.assertEqual(emenda.valor, Decimal("15000.00"))
        self.assertEqual(emenda.registrado_por, self.usuario)
        self.assertTrue(emenda.projeto_pdf.name.endswith(".pdf"))
        self.assertContains(self.client.get(reverse("emendas:painel")), "0010-2026")

    def test_recusa_valor_zero(self):
        resposta = self.client.post(reverse("emendas:cadastrar"), self.dados(valor="0,00"))
        self.assertContains(resposta, "Informe um valor maior que zero.")
        self.assertFalse(Emenda.objects.exists())

    def test_recusa_arquivo_que_nao_e_pdf(self):
        resposta = self.client.post(reverse("emendas:cadastrar"), self.dados(projeto_pdf=pdf("falso.pdf", b"texto comum")))
        self.assertContains(resposta, "não é um PDF válido")
        self.assertFalse(Emenda.objects.exists())

    def test_atualiza_situacao_pela_lista(self):
        emenda = criar_emenda()
        self.client.post(reverse("emendas:atualizar", args=[emenda.pk]), {"situacao": "execucao"})
        emenda.refresh_from_db()
        self.assertEqual(emenda.situacao, Emenda.Situacao.EM_EXECUCAO)

    def test_anexa_pdf_pela_lista(self):
        emenda = criar_emenda()
        self.client.post(reverse("emendas:anexar_pdf", args=[emenda.pk]), {"projeto_pdf": pdf()})
        emenda.refresh_from_db()
        self.assertTrue(emenda.projeto_pdf)

    def test_anexa_lei_aprovada_pela_lista(self):
        emenda = criar_emenda()
        resposta = self.client.post(reverse("emendas:anexar_lei", args=[emenda.pk]), {"lei_pdf": pdf("lei.pdf")}, follow=True)
        emenda.refresh_from_db()
        self.assertTrue(emenda.lei_pdf.name.endswith(".pdf"))
        self.assertContains(resposta, "Lei aprovada da emenda")

    def test_recusa_lei_que_nao_e_pdf(self):
        emenda = criar_emenda()
        self.client.post(reverse("emendas:anexar_lei", args=[emenda.pk]), {"lei_pdf": pdf("lei.pdf", b"texto comum")})
        emenda.refresh_from_db()
        self.assertFalse(emenda.lei_pdf)

    def test_detalhe_mostra_lei_aprovada_quando_anexada(self):
        emenda = criar_emenda()
        resposta = self.client.get(reverse("emendas:detalhe", args=[emenda.pk]))
        self.assertContains(resposta, "A lei aprovada ainda não foi anexada")
        emenda.lei_pdf.save("lei.pdf", pdf("lei.pdf"), save=True)
        resposta = self.client.get(reverse("emendas:detalhe", args=[emenda.pk]))
        self.assertContains(resposta, "Lei aprovada da emenda impositiva")
        self.assertContains(resposta, emenda.lei_pdf.url)

    def test_anexar_lei_gera_sugestao_e_servidor_aplica(self):
        emenda = criar_emenda(numero="0003-2026")
        arquivo = pdf_com_texto("LEI No 3.890, DE 15 DE DEZEMBRO DE 2026", "Emenda Impositiva no 03 incluida.", nome="lei.pdf")
        self.client.post(reverse("emendas:anexar_lei", args=[emenda.pk]), {"lei_pdf": arquivo})
        emenda.refresh_from_db()
        self.assertEqual(emenda.lei_numero, "3.890")
        self.assertEqual(emenda.sugestao_situacao, Emenda.Situacao.APROVADA)
        self.assertEqual(emenda.situacao, Emenda.Situacao.NAO_INICIADA)  # nada muda sem confirmação
        self.assertContains(self.client.get(reverse("emendas:lista")), "Sugestão automática")
        self.client.post(reverse("emendas:decidir_sugestao", args=[emenda.pk]), {"acao": "aplicar"})
        emenda.refresh_from_db()
        self.assertEqual(emenda.situacao, Emenda.Situacao.APROVADA)
        self.assertEqual(emenda.sugestao_situacao, "")

    def test_servidor_pode_ignorar_sugestao(self):
        emenda = criar_emenda(sugestao_situacao=Emenda.Situacao.APROVADA, sugestao_motivo="teste")
        self.client.post(reverse("emendas:decidir_sugestao", args=[emenda.pk]), {"acao": "ignorar"})
        emenda.refresh_from_db()
        self.assertEqual(emenda.situacao, Emenda.Situacao.NAO_INICIADA)
        self.assertEqual(emenda.sugestao_situacao, "")

    def test_salva_dotacao_pela_lista(self):
        emenda = criar_emenda()
        self.client.post(reverse("emendas:atualizar", args=[emenda.pk]), {"situacao": "naoiniciada", "dotacao": "10.301.0010.2.015 - 4.4.90.52 - Ficha 123"})
        emenda.refresh_from_db()
        self.assertEqual(emenda.dotacao, "10.301.0010.2.015 - 4.4.90.52 - Ficha 123")
        self.assertContains(self.client.get(reverse("emendas:detalhe", args=[emenda.pk])), "Ficha 123")

    def test_atualizacao_exige_post(self):
        emenda = criar_emenda()
        self.assertEqual(self.client.get(reverse("emendas:atualizar", args=[emenda.pk])).status_code, 405)


class UsuariosESenhaTests(BaseIntegracao):
    def setUp(self):
        self.admin = criar_usuario(email="admin@teste.com", perfil=Usuario.Perfil.ADMIN, nome="Admin")
        self.servidor = criar_usuario()

    def test_servidor_nao_acessa_usuarios(self):
        self.client.force_login(self.servidor)
        self.assertEqual(self.client.get(reverse("emendas:usuarios")).status_code, 403)

    def test_admin_cria_usuario_com_senha_provisoria(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("emendas:usuarios"), {"nome": "Joana Servidora", "email": "joana@teste.com", "perfil": "servidor",
                                                       "senha1": "Provisoria#2027", "senha2": "Provisoria#2027"})
        joana = Usuario.objects.get(email="joana@teste.com")
        self.assertTrue(joana.trocar_senha)
        self.assertTrue(joana.password.startswith("pbkdf2_sha256$"))

    def test_primeiro_acesso_obriga_troca_de_senha(self):
        self.servidor.trocar_senha = True
        self.servidor.save()
        self.assertRedirects(self.entrar(), reverse("emendas:trocar_senha"))
        self.assertRedirects(self.client.get(reverse("emendas:menu")), reverse("emendas:trocar_senha"))
        resposta = self.client.post(reverse("emendas:trocar_senha"), {"old_password": SENHA, "new_password1": "NovaSenha#2028", "new_password2": "NovaSenha#2028"})
        self.assertRedirects(resposta, reverse("emendas:menu"))
        self.servidor.refresh_from_db()
        self.assertFalse(self.servidor.trocar_senha)
        self.assertTrue(self.servidor.check_password("NovaSenha#2028"))
        self.assertEqual(self.client.get(reverse("emendas:menu")).status_code, 200)

    def test_nova_senha_igual_a_atual_e_recusada(self):
        self.client.force_login(self.servidor)
        resposta = self.client.post(reverse("emendas:trocar_senha"), {"old_password": SENHA, "new_password1": SENHA, "new_password2": SENHA})
        self.assertContains(resposta, "precisa ser diferente da atual")

    def test_admin_redefine_senha(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("emendas:redefinir_senha", args=[self.servidor.pk]), {"senha": "Temporaria#2027"})
        self.servidor.refresh_from_db()
        self.assertTrue(self.servidor.trocar_senha)
        self.assertTrue(self.servidor.check_password("Temporaria#2027"))

    def test_admin_desativa_servidor(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("emendas:alternar_ativo", args=[self.servidor.pk]))
        self.servidor.refresh_from_db()
        self.assertFalse(self.servidor.is_active)

    def test_ultimo_admin_nao_pode_ser_desativado(self):
        outro_admin = criar_usuario(email="admin2@teste.com", perfil=Usuario.Perfil.ADMIN, is_active=False)
        self.client.force_login(self.admin)
        self.client.post(reverse("emendas:alternar_ativo", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertFalse(outro_admin.is_active)


class CargaInicialTests(BaseIntegracao):
    def test_comando_carrega_emendas_reais(self):
        from django.core.management import call_command

        call_command("carregar_dados_iniciais", "--sem-pdf", "--com-usuarios-demo", verbosity=0)
        self.assertEqual(Emenda.objects.count(), 9)
        self.assertEqual(sum(e.valor for e in Emenda.objects.all()), Decimal("380337.71"))
        self.assertEqual(Emenda.objects.get(numero="0003-2026").autores.count(), 6)
        self.assertTrue(Usuario.objects.filter(email="admin@exemplo.com", perfil="admin").exists())
        call_command("carregar_dados_iniciais", "--sem-pdf", verbosity=0)  # não duplica
        self.assertEqual(Emenda.objects.count(), 9)
