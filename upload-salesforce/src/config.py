"""Configurações da automação. Dados sensíveis ficam no .env, botões e campos aqui."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class Config:
    """Configurações da automação"""
    # SF_TOTP_SECRET é a chave secreta em texto que aparece no cadastro do app autenticador (opção "não
    # consigo ler o QR code"), não o código de 6 dígitos. Depois de copiar, finalize o cadastro no app
    # (escolha app autenticador de terceiros, não o da Salesforce)
    TOTP_SECRET = os.getenv('SF_TOTP_SECRET')
    URL_SALESFORCE = os.getenv('SF_URL')
    USUARIO = os.getenv('SF_USUARIO')
    SENHA = os.getenv('SF_SENHA')
    DIRETORIO_BASE = os.getenv('SF_DIRETORIO_BASE')

    class Elementos:
        ## Esses elementos podem mudar em algum momento, ficar atento para mudar caso quebre a automação
        """IDs dos elementos da página (troque pelos da sua tela, F12 no navegador)"""
        # Login e 2FA
        BTN_COOKIES = '//*[@id="id-aviso-cookies"]//button'
        INPUT_USUARIO = 'id-usuario'
        INPUT_SENHA = 'id-senha'
        BTN_LOGIN = 'id-botao-entrar'
        INPUT_TOKEN = 'id-token'
        BTN_SALVAR_TOKEN = 'id-botao-salvar-token'
        OPCAO_SESSAO = '//*[@id="id-tipo-sessao"]/option[2]'
        BTN_AVANCAR_SESSAO = 'id-botao-avancar'

        # Tela de upload
        INPUT_ESCOLHER_ARQUIVO = 'id-input-arquivo'
        BTN_CARREGAR_REQUISICOES = 'id-botao-carregar'
        BTN_CONFIRMAR_CARREGAMENTO = 'id-botao-confirmar'
        BTN_REINICIAR = 'id-botao-reiniciar'
        BTN_AJUSTAR_CONTAS = 'id-botao-ajustar'
        BTN_EXECUTAR_SINCRONIZACAO = 'id-botao-sincronizar'
        DIV_MENSAGEM_ERRO = 'id-mensagem-erro'
        DIV_AJUSTE_CONTAS = 'id-mensagem-ajuste'
        ERRO_PAGINA = 'theErrorPage:theError'
