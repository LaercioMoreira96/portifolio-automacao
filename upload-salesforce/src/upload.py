"""
===============================================================================
RESUMO - AUTOMAÇÃO DE UPLOAD NO SALESFORCE
===============================================================================

👉 OBJETIVO:
Automatizar o upload diário de arquivos CSV no Salesforce,
tratando erros de duplicação, limites de API e sincronizações pendentes.

-------------------------------------------------------------------------------
🔹 PRINCIPAIS ETAPAS
-------------------------------------------------------------------------------
1. **Geração dos arquivos CSV**
   - Executa script PowerShell que consulta a base de dados.
   - Busca os dados dos últimos dias.
   - Gera CSVs e divide em partes de 60KB (limite do Salesforce).

2. **Login automático**
   - Acessa Salesforce via Selenium.
   - Faz login com credenciais salvas localmente.
   - Autentica com código TOTP (2FA) gerado automaticamente.

3. **Seleção de arquivos**
   - Identifica a pasta com a data mais recente.
   - Pega apenas os arquivos da geração mais recente (evita reprocessar).

4. **Upload e processamento de cada arquivo**
   - Faz upload do CSV.
   - Clica em "Carregar Requisições" e "Confirmar".
   - Ajusta zoom para 67% (melhora visualização de elementos).

5. **Tratamento de duplicação**
   - Verifica se aparece erro "DUPLICATE_VALUE".
   - Se duplicado, clica em "Reiniciar" e pula para próximo arquivo.

6. **Ajuste de contas**
   - Clica em "Ajustar Contas" (validação feita pelo próprio Salesforce).
   - Verifica se apareceu erro de "limite máximo de API excedido".
   - Se sim, recarrega a página e tenta novamente (loop).

7. **Sincronização**
   - Clica em "Executar Sincronização" (envia dados pro sistema).
   - Verifica novamente erro de limite de API.
   - Se sim, recarrega e tenta novamente.

8. **Loop de verificação "Executar Sincronização"**
   - Após sincronizar, verifica se aparece mensagem pedindo pra executar de novo.
   - Se sim, repete: Ajustar Contas → Executar Sincronização → Verificar.
   - Limite de 15 ciclos (evita loop infinito).

9. **Relatório final**
   - Exibe quantos arquivos foram processados com sucesso.
   - Lista separado os duplicados e os com falha.

-------------------------------------------------------------------------------
🔹 TRATAMENTOS DE ERRO
-------------------------------------------------------------------------------
- **Erro de duplicação**: Pula arquivo (já foi carregado antes).
- **Erro de limite de API**: Recarrega página e tenta novamente (até 10x).
- **Mensagem "Executar Sincronização"**: Repete ajuste + sincronização até 15x.
- **Navegador travado**: Detecta e reinicia o Chrome automaticamente.

-------------------------------------------------------------------------------
🔹 CONFIGURAÇÕES IMPORTANTES
-------------------------------------------------------------------------------
- **.env**: link, usuário, senha, token 2FA e pasta dos CSVs (veja o .env.example).
- **config.py**: IDs dos botões/campos da sua tela do Salesforce.

===============================================================================
"""


from selenium.webdriver.common.by import By
from time import sleep
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import Select
from selenium.common.exceptions import NoSuchElementException, TimeoutException
import os
from datetime import datetime
import pyotp
import subprocess
from config import Config


MAX_TENTATIVAS_LIMITE = 10      # quantas vezes recarregar quando estoura o limite da API
INTERVALO_MAXIMO = 10 * 60      # segundos entre arquivos da mesma geração

# ============== CLASSE DE AUTOMAÇÃO ============== #

class Automacao_Salesforce:
    """Automação de upload de arquivos no Salesforce"""
    
    def __init__(self, headless=False):
        print("Iniciando automação...")
        
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless=new')
        
        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.maximize_window()
    
    def redirecionar(self, url):
        """Navega para URL"""
        self.driver.get(url)
    
    def interagir_com_elemento(self, tipo_localizador, localizador, acao, texto=None, tempo_espera=10):
        """Interage com elemento da página"""
        try:
            # SEMPRE aguardar o elemento estar presente primeiro
            WebDriverWait(self.driver, tempo_espera).until(
                EC.presence_of_element_located((tipo_localizador, localizador))
            )
            
            if acao == "clicar":
                # Aguarda elemento estar clicável E visível
                elemento = WebDriverWait(self.driver, tempo_espera).until(
                    EC.element_to_be_clickable((tipo_localizador, localizador))
                )
                # # Scroll até o elemento (importante!)
                # self.driver.execute_script("arguments[0].scrollIntoView(true);", elemento)
                # sleep(0.5)  # Pequena pausa após scroll
                elemento.click()
                print(f"✓ Elemento clicado")
                
            elif acao == "digitar" and texto:
                elemento = WebDriverWait(self.driver, tempo_espera).until(
                    EC.visibility_of_element_located((tipo_localizador, localizador))
                )
                if "hour" in localizador.lower():
                    self.driver.execute_script(f"arguments[0].value = '{texto}';", elemento)
                else:
                    elemento.clear()
                    sleep(0.3)
                    elemento.send_keys(texto)
                print(f"✓ Texto digitado")
                
            elif acao == "upload" and texto:
                try:
                    if not os.path.exists(texto):
                        raise FileNotFoundError(f"Arquivo não encontrado: {texto}")

                    elemento = WebDriverWait(self.driver, tempo_espera).until(
                        EC.presence_of_element_located((tipo_localizador, localizador))
                    )
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", elemento)
                    sleep(0.5)
                    elemento.send_keys(texto)
                    print(f"✓ Arquivo '{os.path.basename(texto)}' enviado com sucesso.")
                except Exception as e:
                    print(f"✗ Falha no upload: {e}")
                    raise
                                
            elif acao == "selecionar" and texto:
                select_element = WebDriverWait(self.driver, tempo_espera).until(
                    EC.element_to_be_clickable((tipo_localizador, localizador))
                )
                select = Select(select_element)
                select.select_by_visible_text(texto)
                print(f"✓ Opção selecionada: {texto}")
            else:
                print("✗ Ação não reconhecida")
                
        except Exception as e:
            print(f"✗ Erro ao interagir: {e}")
            raise
    
    def obter_credenciais(self):
        """Lê usuário e senha do .env"""
        if not Config.USUARIO or not Config.SENHA:
            raise ValueError("Preencha SF_USUARIO e SF_SENHA no arquivo .env")

        print("✓ Credenciais lidas")
        return Config.USUARIO, Config.SENHA

    def login(self, login, password):
        """Faz login no sistema"""
        # O aviso de cookies nem sempre aparece
        try:
            self.interagir_com_elemento(By.XPATH, Config.Elementos.BTN_COOKIES, 'clicar', '')
        except TimeoutException:
            print("Sem aviso de cookies, seguindo")

        try:
            self.interagir_com_elemento(By.ID, Config.Elementos.INPUT_USUARIO, 'digitar', login)
            self.interagir_com_elemento(By.ID, Config.Elementos.INPUT_SENHA, 'digitar', password)
            self.interagir_com_elemento(By.ID, Config.Elementos.BTN_LOGIN, 'clicar', '')
            print("✓ Login realizado")
        except Exception as e:
            print(f"✗ Falha no login: {e}")
            raise
    
    def entrar(self):
        """Abre o Salesforce, faz login, 2FA e configura a sessão"""
        self.redirecionar(Config.URL_SALESFORCE)
        email, senha = self.obter_credenciais()
        self.login(email, senha)

        # Token 2FA
        self.interagir_com_elemento(By.ID, Config.Elementos.INPUT_TOKEN, 'clicar')
        totp = pyotp.TOTP(Config.TOTP_SECRET)
        token = totp.now()
        self.interagir_com_elemento(By.ID, Config.Elementos.INPUT_TOKEN, 'digitar', token)
        self.interagir_com_elemento(By.ID, Config.Elementos.BTN_SALVAR_TOKEN, 'clicar')

        # Configuração inicial
        self.interagir_com_elemento(By.XPATH, Config.Elementos.OPCAO_SESSAO, 'clicar')
        self.interagir_com_elemento(By.NAME, Config.Elementos.BTN_AVANCAR_SESSAO, 'clicar')

        if not self.aguardar_interface_upload(timeout=60):
            raise Exception("A tela de upload não carregou")

    def verificar_erro_duplicacao(self, timeout=10):
        """Verifica se apareceu erro de duplicação"""
        try:
            elemento = WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.ID, Config.Elementos.DIV_MENSAGEM_ERRO))
            )
            texto = elemento.text
            
            if 'DUPLICATE_VALUE' in texto or 'valor duplicado' in texto:
                print("⚠️  Erro de duplicação detectado")
                return True
            else:
                pass
                
        except:
            print("✓ Nenhum erro encontrado")
            return False
    
    def aguardar_pagina_carregar(self, timeout=30):
        """Espera a página carregar completamente"""
        try:
            # Aguarda document.readyState
            WebDriverWait(self.driver, timeout).until(
                lambda driver: driver.execute_script("return document.readyState") == "complete"
            )
            # Aguarda jQuery (se existir)
            WebDriverWait(self.driver, 5).until(
                lambda driver: driver.execute_script("return typeof jQuery != 'undefined' ? jQuery.active == 0 : true")
            )
            sleep(1)  # Pausa adicional de segurança
            print("✓ Página carregada")
        except Exception as e:
            print(f"⚠️  Timeout ao aguardar página: {e}")
    
    def aguardar_interface_upload(self, timeout=30):
        """Aguarda a interface de upload estar pronta"""
        try:
            print("⏳ Aguardando interface de upload...")
            
            # Aguarda o input de arquivo aparecer
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.ID, Config.Elementos.INPUT_ESCOLHER_ARQUIVO))
            )
            
            # Aguarda também o botão de carregar
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.NAME, Config.Elementos.BTN_CARREGAR_REQUISICOES))
            )
            
            print("✓ Interface de upload pronta!")
            return True
            
        except Exception as e:
            print(f"✗ Timeout aguardando interface: {e}")
            return False
    
    def fechar_navegador(self):
        """Fecha o navegador"""
        self.driver.quit()
        print("✓ Automação finalizada")
        
    def verificar_ajuste_contas(self, timeout=120):
        """Aguarda página carregar após clicar em Ajustar Contas"""
        try:
            self.aguardar_pagina_carregar(timeout)
            print("✓ Página carregada após ajuste de contas.")
            return True
        except Exception as e:
            print(f"⚠️ Erro ao aguardar ajuste de contas: {e}")
            return False
    def ajustar_zoom(self, porcentagem=67):
        """Ajusta o zoom do navegador"""
        try:
            zoom = porcentagem / 100
            self.driver.execute_script(f"document.body.style.zoom = '{zoom}'")
            print(f"🔍 Zoom ajustado para {porcentagem}%")
            sleep(1)  # pausa curta para o navegador aplicar
        except Exception as e:
            print(f"⚠️ Erro ao ajustar zoom: {e}")

# ============== FUNÇÕES AUXILIARES ============== #

def obter_arquivos_mais_recentes(diretorio_base):
    """Retorna os arquivos da geração mais recente"""
    # Obter pasta mais recente
    pastas = sorted(os.listdir(diretorio_base), reverse=True)
    pasta_data = os.path.join(diretorio_base, pastas[0])
    
    # Obter arquivos PARTE
    arquivos = [f for f in os.listdir(pasta_data) 
                if 'PARTE' in f and f.endswith('.csv')]
    
    # Do mais novo pro mais antigo: enquanto a diferença entre um arquivo e outro
    # for pequena, é a mesma geração (mesmo que vire a hora no meio)
    modificado = lambda f: os.path.getmtime(os.path.join(pasta_data, f))
    arquivos.sort(key=modificado, reverse=True)

    recentes = arquivos[:1]
    for arquivo in arquivos[1:]:
        if modificado(recentes[-1]) - modificado(arquivo) > INTERVALO_MAXIMO:
            break
        recentes.append(arquivo)

    if not recentes:
        raise FileNotFoundError(f"Nenhum CSV com PARTE no nome em {pasta_data}")

    horario = datetime.fromtimestamp(modificado(recentes[0])).strftime('%H')

    return pasta_data, sorted(recentes), horario



def executar_script_powershell():
    """
    Gera os CSVs que o robô vai subir. Roda antes de abrir o navegador.

    O script PowerShell:
    1. Consulta a base e busca os dados dos últimos dias
    2. Gera o CSV e divide em partes de até 60KB (limite do Salesforce)
    3. Salva numa pasta com a data, dentro da DIRETORIO_BASE, com PARTE no nome

    O script original depende da base da empresa e não está aqui.
    Coloque o seu em script_ps, seguindo o mesmo formato de saída.
    Se ele falhar ou escrever "erro" na tela, a automação para.
    """
    script_ps = """
 
    """
    
   
    print("Executando script PowerShell...")
    resultado = subprocess.run(
        ["powershell", "-ExecutionPolicy", "Bypass", "-Command", script_ps],
        capture_output=True,
        text=True
    )
    
    # Verificar se houve erro
    if resultado.returncode != 0:
        print("✗ ERRO no PowerShell!")
        if resultado.stderr:
            print(f"Detalhes: {resultado.stderr}")
        raise Exception("Falha ao executar script PowerShell")
    
    # Verificar se tem "erro" na saída
    if resultado.stdout:
        print(resultado.stdout)
        if 'erro' in resultado.stdout.lower() or 'error' in resultado.stdout.lower():
            print("✗ ERRO detectado na saída do PowerShell!")
            raise Exception("Erro encontrado na execução do PowerShell")
    
    if resultado.stderr:
        print(f"⚠️  Avisos PowerShell:\n{resultado.stderr}")
    
    print("✓ Script PowerShell finalizado com sucesso")

# ============== EXECUÇÃO PRINCIPAL COM DEBUG COMPLETO ============== #

if __name__ == "__main__":
    try:
        # Executar PowerShell
        executar_script_powershell()
        
        # Iniciar automação
        bot = Automacao_Salesforce(headless=False)
        
        # Login
        bot.entrar()
        
        # Obter arquivos
        pasta_data, arquivos, horario = obter_arquivos_mais_recentes(Config.DIRETORIO_BASE)
        print(f"\n{'='*60}")
        print(f"Pasta: {pasta_data}")
        print(f"Horário: {horario}h")
        print(f"Total de arquivos: {len(arquivos)}")
        print('='*60)
        
        # Processar cada arquivo
        arquivos_sucesso = []
        arquivos_erro = []
        arquivos_duplicados = []
        motivos = {}  # por que cada arquivo deu erro
        
        for i, arquivo in enumerate(arquivos, 1):
            print(f"\n{'='*80}")
            print(f"🔄 [{i}/{len(arquivos)}] INICIANDO PROCESSAMENTO: {arquivo}")
            print('='*80)
            
            try:
                # ========== VERIFICAR SE NAVEGADOR ESTÁ VIVO ========== #
                try:
                    current_url = bot.driver.current_url
                    print(f"✓ Navegador ativo - URL atual: {current_url}")
                except Exception as e:
                    print(f"✗ NAVEGADOR MORREU! Erro: {e}")
                    print("🔄 Reiniciando navegador...")
                    bot = Automacao_Salesforce(headless=False)
                    try:
                        bot.entrar()
                    except Exception:
                        bot.driver.quit()  # assim o próximo arquivo tenta de novo
                        raise
                
                caminho_completo = os.path.join(pasta_data, arquivo)
                
                # ========== UPLOAD ========== #
                print(f"\n📤 ETAPA 1: Upload do arquivo")
                print(f"Caminho: {caminho_completo}")
                bot.interagir_com_elemento(By.ID, Config.Elementos.INPUT_ESCOLHER_ARQUIVO, 'upload', caminho_completo)
                sleep(2)
                
                # ========== CARREGAR ========== #
                print(f"\n⏳ ETAPA 2: Carregar requisições")
                bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_CARREGAR_REQUISICOES, 'clicar')
                sleep(2)
                
                # ========== CONFIRMAR ========== #
                print(f"\n✔️ ETAPA 3: Confirmar carregamento")
                bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_CONFIRMAR_CARREGAMENTO, 'clicar')
                
                # ========== AJUSTAR ZOOM ========== #
                print(f"\n🔍 ETAPA 4: Ajustar zoom")
                bot.ajustar_zoom(67)
                
                # ========== VERIFICAR DUPLICAÇÃO ========== #
                print(f"\n🔎 ETAPA 5: Verificar duplicação")
                if bot.verificar_erro_duplicacao():
                    print("⚠️  ARQUIVO DUPLICADO - Pulando para próximo")
                    bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_REINICIAR, 'clicar')
                    arquivos_duplicados.append(arquivo)
                    continue

                # ========== AJUSTAR CONTAS ========== #
                print(f"\n🔧 ETAPA 6: Ajustar contas")
                bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_AJUSTAR_CONTAS, 'clicar')
                bot.verificar_ajuste_contas()
                
                # ========== LOOP 1: RESOLVER ERRO DE LIMITE APÓS AJUSTAR ========== #
                print(f"\n{'─'*80}")
                print("🔍 LOOP 1: Verificando erro de limite após ajustar contas")
                print('─'*80)
                
                for tentativa_erro_ajuste in range(1, MAX_TENTATIVAS_LIMITE + 1):
                    print(f"\n  ↪ Tentativa {tentativa_erro_ajuste} de verificação de erro")
                    
                    try:
                        erro_elemento = bot.driver.find_element(By.ID, Config.Elementos.ERRO_PAGINA)
                        texto_erro = erro_elemento.text
                        texto_erro_lower = texto_erro.lower()
                        
                        print(f"  📝 ERRO ENCONTRADO:")
                        print(f"  {'-'*76}")
                        print(f"  {texto_erro}")
                        print(f"  {'-'*76}")
                        
                        if "limite máximo" in texto_erro_lower or "excedido" in texto_erro_lower:
                            print(f"  ⚠️  É ERRO DE LIMITE!")
                            print(f"  🔄 Redirecionando para: {Config.URL_SALESFORCE}")
                            bot.driver.get(Config.URL_SALESFORCE)
                            bot.aguardar_pagina_carregar()
                            print(f"  ⏱️  Aguardando 3 segundos...")
                            sleep(3)
                            print(f"  ↻ Verificando erro novamente...")
                            continue
                        else:
                            print(f"  ⚠️  ERRO DESCONHECIDO - Abortando arquivo")
                            arquivos_erro.append(arquivo)
                            try:
                                bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_REINICIAR, 'clicar')
                            except:
                                print("  ⚠️  Não foi possível clicar em Reiniciar")
                            raise Exception(f"Erro desconhecido após ajustar: {texto_erro[:100]}")
                            
                    except Exception as ex:
                        if Config.Elementos.ERRO_PAGINA in str(ex) or "no such element" in str(ex).lower():
                            print(f"  ✓ Nenhum erro de limite encontrado")
                            break
                        else:
                            print(f"  ✗ Exception inesperada: {type(ex).__name__}: {ex}")
                            raise
                else:
                    raise Exception("Limite de API não liberou")
                
                # ========== EXECUTAR SINCRONIZAÇÃO ========== #
                print(f"\n{'─'*80}")
                print("▶️  EXECUTANDO SINCRONIZAÇÃO INICIAL")
                print('─'*80)
                bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_EXECUTAR_SINCRONIZACAO, 'clicar')
                bot.aguardar_pagina_carregar()
                
                # ========== LOOP 2: RESOLVER ERRO DE LIMITE APÓS SINCRONIZAÇÃO ========== #
                print(f"\n{'─'*80}")
                print("🔍 LOOP 2: Verificando erro de limite após sincronização")
                print('─'*80)
                
                for tentativa_erro_sinc in range(1, MAX_TENTATIVAS_LIMITE + 1):
                    print(f"\n  ↪ Tentativa {tentativa_erro_sinc} de verificação de erro")
                    
                    try:
                        erro_elemento = bot.driver.find_element(By.ID, Config.Elementos.ERRO_PAGINA)
                        texto_erro = erro_elemento.text
                        texto_erro_lower = texto_erro.lower()
                        
                        print(f"  📝 ERRO ENCONTRADO:")
                        print(f"  {'-'*76}")
                        print(f"  {texto_erro}")
                        print(f"  {'-'*76}")
                        
                        if "limite máximo" in texto_erro_lower or "excedido" in texto_erro_lower:
                            print(f"  ⚠️  É ERRO DE LIMITE!")
                            print(f"  🔄 Redirecionando para: {Config.URL_SALESFORCE}")
                            bot.driver.get(Config.URL_SALESFORCE)
                            bot.aguardar_pagina_carregar()
                            print(f"  ⏱️  Aguardando 3 segundos...")
                            sleep(3)
                            print(f"  ↻ Verificando erro novamente...")
                            continue
                        else:
                            print(f"  ⚠️  ERRO DESCONHECIDO - Abortando arquivo")
                            arquivos_erro.append(arquivo)
                            try:
                                bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_REINICIAR, 'clicar')
                            except:
                                print("  ⚠️  Não foi possível clicar em Reiniciar")
                            raise Exception(f"Erro desconhecido após sincronização: {texto_erro[:100]}")
                            
                    except Exception as ex:
                        if Config.Elementos.ERRO_PAGINA in str(ex) or "no such element" in str(ex).lower():
                            print(f"  ✓ Nenhum erro de limite encontrado")
                            break
                        else:
                            print(f"  ✗ Exception inesperada: {type(ex).__name__}: {ex}")
                            raise
                else:
                    raise Exception("Limite de API não liberou")
                
                # ========== LOOP 3: RESOLVER MENSAGEM "EXECUTAR SINCRONIZAÇÃO" ========== #
                print(f"\n{'='*80}")
                print("🔍 LOOP 3: Verificando mensagem 'Executar Sincronização'")
                print('='*80)
                
                tentativas_sinc = 0
                max_tentativas_sinc = 15
                
                while tentativas_sinc < max_tentativas_sinc:
                    print(f"\n{'─'*80}")
                    print(f"🔄 Ciclo {tentativas_sinc + 1}/{max_tentativas_sinc} de verificação")
                    print('─'*80)
                    
                    try:
                        print("  ⏱️  Aguardando 3 segundos antes de verificar...")
                        sleep(3)
                        
                        print("  🔎 Procurando elemento de mensagem...")
                        elemento_exec = bot.driver.find_element(By.ID, Config.Elementos.DIV_MENSAGEM_ERRO)
                        
                        texto_msg = elemento_exec.text
                        texto_msg_lower = texto_msg.lower()
                        
                        print(f"  📝 TEXTO ENCONTRADO:")
                        print(f"  {'-'*76}")
                        print(f"  {texto_msg}")
                        print(f"  {'-'*76}")
                        print(f"  📏 Tamanho: {len(texto_msg)} caracteres")
                        
                        # Verificações detalhadas
                        tem_dados = "dados carregados" in texto_msg_lower
                        tem_executar = "executar" in texto_msg_lower or "sincronização" in texto_msg_lower or "sincronizacao" in texto_msg_lower
                        
                        print(f"  ✓ Contém 'dados carregados': {tem_dados}")
                        print(f"  ✓ Contém 'executar sincronização': {tem_executar}")
                        
                        if tem_dados or tem_executar:
                            tentativas_sinc += 1
                            print(f"\n  ⚠️  MENSAGEM 'EXECUTAR SINCRONIZAÇÃO' CONFIRMADA!")
                            print(f"  📊 Progresso: {tentativas_sinc}/{max_tentativas_sinc}")
                            
                            # ========== SUB-LOOP: AJUSTAR CONTAS ========== #
                            print(f"\n  {'┄'*76}")
                            print(f"  🔧 SUB-ETAPA 1: Ajustando contas")
                            print(f"  {'┄'*76}")
                            bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_AJUSTAR_CONTAS, 'clicar')
                            bot.verificar_ajuste_contas()
                            
                            # Verificar erro após ajustar
                            print(f"\n  🔍 Verificando erro de limite após ajustar...")
                            for sub_tent_ajuste in range(1, MAX_TENTATIVAS_LIMITE + 1):
                                print(f"    ↪ Sub-tentativa {sub_tent_ajuste}")
                                
                                try:
                                    erro_elemento = bot.driver.find_element(By.ID, Config.Elementos.ERRO_PAGINA)
                                    texto_erro = erro_elemento.text.lower()
                                    
                                    if "limite máximo" in texto_erro or "excedido" in texto_erro:
                                        print(f"    ⚠️  Erro de limite detectado")
                                        print(f"    🔄 Redirecionando...")
                                        bot.driver.get(Config.URL_SALESFORCE)
                                        bot.aguardar_pagina_carregar()
                                        sleep(3)
                                        continue
                                    else:
                                        print(f"    ⚠️  Outro erro - abortando")
                                        raise Exception("Erro desconhecido")
                                except NoSuchElementException:
                                    print(f"    ✓ Sem erro de limite")
                                    break
                            else:
                                raise Exception("Limite de API não liberou")
                            
                            # ========== SUB-LOOP: EXECUTAR SINCRONIZAÇÃO ========== #
                            print(f"\n  {'┄'*76}")
                            print(f"  ▶️  SUB-ETAPA 2: Executando sincronização")
                            print(f"  {'┄'*76}")
                            bot.interagir_com_elemento(By.NAME, Config.Elementos.BTN_EXECUTAR_SINCRONIZACAO, 'clicar')
                            bot.aguardar_pagina_carregar()
                            
                            # Verificar erro após sincronização
                            print(f"\n  🔍 Verificando erro de limite após sincronização...")
                            for sub_tent_sinc in range(1, MAX_TENTATIVAS_LIMITE + 1):
                                print(f"    ↪ Sub-tentativa {sub_tent_sinc}")
                                
                                try:
                                    erro_elemento = bot.driver.find_element(By.ID, Config.Elementos.ERRO_PAGINA)
                                    texto_erro = erro_elemento.text.lower()
                                    
                                    if "limite máximo" in texto_erro or "excedido" in texto_erro:
                                        print(f"    ⚠️  Erro de limite detectado")
                                        print(f"    🔄 Redirecionando...")
                                        bot.driver.get(Config.URL_SALESFORCE)
                                        bot.aguardar_pagina_carregar()
                                        sleep(3)
                                        continue
                                    else:
                                        print(f"    ⚠️  Outro erro - abortando")
                                        raise Exception("Erro desconhecido")
                                except NoSuchElementException:
                                    print(f"    ✓ Sem erro de limite")
                                    break
                            else:
                                raise Exception("Limite de API não liberou")
                            
                            print(f"\n  🔄 Recarregando página para atualizar status...")
                            bot.driver.get(Config.URL_SALESFORCE)
                            bot.aguardar_pagina_carregar()
                            sleep(3)
                            
                            print(f"\n  ↻ Voltando para verificar mensagem novamente...")
                            continue
                        else:
                            print(f"\n  ✓ MENSAGEM 'EXECUTAR SINCRONIZAÇÃO' NÃO ENCONTRADA")
                            print(f"  ➡️  Arquivo processado com sucesso!")
                            break
                            
                    except Exception as ex:
                        error_msg = str(ex).lower()
                        if "no such element" in error_msg or "unable to locate" in error_msg:
                            print(f"  ✓ Elemento de mensagem não encontrado")
                            print(f"  ➡️  Assumindo sucesso")
                            break
                        else:
                            print(f"  ✗ Exception inesperada: {type(ex).__name__}")
                            print(f"  ✗ Mensagem: {ex}")
                            raise
                
                # ========== VERIFICAR LIMITE DE TENTATIVAS ========== #
                if tentativas_sinc >= max_tentativas_sinc:
                    print(f"\n⚠️  LIMITE DE TENTATIVAS ATINGIDO ({max_tentativas_sinc})")
                    print(f"⚠️  Marcando arquivo como erro")
                    motivos[arquivo] = f"sincronização não terminou em {max_tentativas_sinc} tentativas"
                    arquivos_erro.append(arquivo)
                    continue
                
                # ========== SUCESSO! ========== #
                arquivos_sucesso.append(arquivo)
                print(f"\n{'='*80}")
                print(f"✅ ARQUIVO CONCLUÍDO COM SUCESSO: {arquivo}")
                print('='*80)
                
            except Exception as e:
                print(f"\n{'='*80}")
                print(f"✗ ERRO AO PROCESSAR ARQUIVO: {arquivo}")
                print(f"✗ Tipo: {type(e).__name__}")
                print(f"✗ Mensagem: {e}")
                print('='*80)
                
                # primeira linha da mensagem (o Selenium manda um texto enorme)
                linhas_erro = str(e).replace("Message:", "").strip().splitlines()
                motivos[arquivo] = linhas_erro[0] if linhas_erro else type(e).__name__

                if arquivo not in arquivos_erro:
                    arquivos_erro.append(arquivo)

                # volta pra tela de upload, senão o próximo arquivo começa na tela de erro
                try:
                    bot.driver.get(Config.URL_SALESFORCE)
                    bot.aguardar_interface_upload(timeout=60)
                except Exception:
                    pass  # navegador caiu: o início do próximo arquivo abre outro
                continue
        
        # ========== RELATÓRIO FINAL ========== #
        print(f"\n{'='*80}")
        print("📊 RELATÓRIO FINAL")
        print('='*80)
        print(f"✅ Sucesso: {len(arquivos_sucesso)}/{len(arquivos)}")
        if arquivos_sucesso:
            for arq in arquivos_sucesso:
                print(f"  ✓ {arq}")
        
        if arquivos_duplicados:
            print(f"\n⚠️  Duplicados (já estavam no sistema): {len(arquivos_duplicados)}/{len(arquivos)}")
            for arq in arquivos_duplicados:
                print(f"  - {arq}")

        if arquivos_erro:
            print(f"\n❌ Erros: {len(arquivos_erro)}/{len(arquivos)}")
            for arq in arquivos_erro:
                print(f"  ✗ {arq}: {motivos.get(arq, 'motivo não identificado')}")
        print('='*80)
        
    except Exception as e:
        print(f"\n{'='*80}")
        print(f"✗ ERRO FATAL NA AUTOMAÇÃO")
        print(f"✗ Tipo: {type(e).__name__}")
        print(f"✗ Mensagem: {e}")
        print('='*80)
    
    finally:
        try:
            bot.fechar_navegador()
        except:
            print("⚠️  Navegador já estava fechado")