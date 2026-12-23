
import argparse
import pandas as pd
import openpyxl
from pathlib import Path
import calendar
from config import (ANO, MES, PASTA_BASE, DEPARA_CELULAS, DEPARA_TIPO_MIDIA, REGRAS_TIPO_MIDIA,
                    DEPARA_TAXA, TAXA_PADRAO, TAXA_ABANDONO, TAXA_PAUSAS, DEPARA_FILA,
                    MULTIPLICADORES_VOLUME, REGRAS_ZERAR_POR_DIA, REGRAS_QUEBRA_CELULA)

def obter_ultimo_dia_mes(ano, mes):
    return calendar.monthrange(ano, mes)[1]


def extrair_informacoes_dimensionamento(pasta_base):
    pasta_base = Path(pasta_base)
    resultados = []
    
    for pasta_empresa in pasta_base.iterdir():
        if pasta_empresa.is_dir():
            nome_empresa = pasta_empresa.name
            print(f"\nPasta empresa: {nome_empresa}")
            
            for arquivo in pasta_empresa.iterdir():
                if arquivo.is_file() and arquivo.suffix in ['.xlsm', '.xlsx']:
                    nome_arquivo = arquivo.stem
                   
                    if nome_arquivo.lower().startswith("dimens"):
                        conteudo = nome_arquivo
                        conteudo = (
                            conteudo
                            .replace("DIMENS -", "")
                            .replace("DIMENS-", "")
                            .replace("Dimens -", "")
                            .replace("Dimens-", "")
                            .strip()
                        )

                        # O nome não segue um padrão só: a célula pode vir antes de
                        # "(", de " - " ou de " VOL"
                        if "(" in conteudo:
                            celula = conteudo.split("(")[0].strip()
                        elif " - " in conteudo:
                            celula = conteudo.split(" - ")[0].strip()
                        elif " VOL" in conteudo.upper():
                            celula = conteudo.split(" VOL")[0].strip()
                        else:
                            celula = conteudo.strip()

                        celula = celula.title()

                        # O canal também vem escrito de vários jeitos, com ou sem parênteses
                        conteudo_upper = conteudo.upper()
                        if "(CHAT)" in conteudo_upper or " CHAT" in conteudo_upper:
                            tipo_midia = "CHAT"
                        elif "(VOZ)" in conteudo_upper or " VOZ" in conteudo_upper or "(FONADO)" in conteudo_upper or " FONADO" in conteudo_upper:
                            tipo_midia = "VOZ"
                        else:
                            tipo_midia = "NÃO IDENTIFICADO"
                        
                        resultados.append({
                            'empresa': nome_empresa,
                            'celula': celula,
                            'tipo_midia': tipo_midia,
                            'arquivo': str(arquivo)
                        })
                        
                        print(f"   {nome_arquivo}")
                        print(f"      Celula: {celula} | Tipo: {tipo_midia}")
    
    return resultados


def ler_arquivo_excel(caminho_arquivo, ano, mes):
    ultimo_dia_mes = obter_ultimo_dia_mes(ano, mes)
    
    # data_only: queremos o resultado das fórmulas. Os dados ficam na aba OUTPUT
    wb = openpyxl.load_workbook(caminho_arquivo, data_only=True)
    ws = wb['OUTPUT']
    dados = list(ws.values)
    wb.close()
    
    df = pd.DataFrame(dados[1:], columns=dados[0])
    # usa só as 30 primeiras colunas da aba
    df = df.iloc[:, :30]
    df = df.fillna(0)
    
    # o modelo tem 31 dias: corta o que não existe no mês e linha que não é dia (totais etc.)
    df['DIA'] = pd.to_numeric(df['DIA'], errors='coerce')
    df = df[df['DIA'].between(1, ultimo_dia_mes)].reset_index(drop=True)
    
    return df

# Cada linha da planilha é um intervalo de um dia. Aqui cada intervalo ganha a
# empresa, a célula e o canal, pra dar pra juntar tudo numa tabela só
def processar_dados_brutos(df, empresa, celula, tipo_midia, ano, mes):
    num_linhas = len(df)
    
    df_saida = pd.DataFrame()
    
    df_saida['empresa_original'] = [empresa] * num_linhas
    df_saida['celula_original'] = [celula] * num_linhas
    df_saida['tipo_midia_original'] = [tipo_midia] * num_linhas
    
    df_saida['dat_chamada'] = pd.to_datetime(
        df['DIA'].astype(int).astype(str) + f'/{mes:02d}/{ano}',
        format='%d/%m/%Y',
        errors='coerce'
    )
    df_saida['tmp_chamada'] = df['HORA'].values
    
    # Tirar os nulos para trabalhar melhor no power bi
    df_saida['vol_original'] = pd.to_numeric(df['VOL'], errors='coerce').fillna(0)
    df_saida['tmo_original'] = pd.to_numeric(df['TMO'], errors='coerce').fillna(0)
    df_saida['ns_original'] = pd.to_numeric(df['NS'], errors='coerce').fillna(0)
    df_saida['pa_dim_original'] = pd.to_numeric(df['PA LOG.'], errors='coerce').fillna(0)
    
    df_saida['Mês'] = [mes] * num_linhas
    df_saida['Ano'] = [ano] * num_linhas
    
    return df_saida


def aplicar_normalizacoes(df):
    print("\nAplicando normalizacoes")
    
    # o nome vem do arquivo já com .title(), o de-para precisa estar igual
    depara = {nome.title(): celula for nome, celula in DEPARA_CELULAS.items()}
    df['dsc_celula'] = df['celula_original'].map(depara).fillna(df['celula_original'])
    print("Celulas normalizadas")
    
    # canal: primeiro o que veio no arquivo, depois o padrão da célula, por último voz
    df['dsc_tipo_midia'] = df['tipo_midia_original'].map(DEPARA_TIPO_MIDIA)
    
    mask_nao_identificado = df['dsc_tipo_midia'].isna()
    df.loc[mask_nao_identificado, 'dsc_tipo_midia'] = df.loc[mask_nao_identificado, 'dsc_celula'].map(REGRAS_TIPO_MIDIA)
    
    df['dsc_tipo_midia'] = df['dsc_tipo_midia'].fillna('voice')
    print("Tipos de midia normalizados")
    
    df['dsc_empresa'] = df['empresa_original']
    df['dia_semana'] = df['dat_chamada'].dt.dayofweek
    
    return df


def aplicar_quebra_celulas(df):
    print("\nAplicando quebra de celulas")
    
    dfs_novos = []
    dfs_manter = []
    
    for celula_origem, quebras in REGRAS_QUEBRA_CELULA.items():
        mask = df['dsc_celula'] == celula_origem
        df_celula = df[mask].copy()
        
        if len(df_celula) > 0:
            print(f"Quebrando {celula_origem} ({len(df_celula)} linhas)")
            
            for celula_destino, proporcao in quebras:
                df_novo = df_celula.copy()
                df_novo['dsc_celula'] = celula_destino
                
                df_novo['vol_original'] = df_novo['vol_original'] * proporcao
                df_novo['pa_dim_original'] = df_novo['pa_dim_original'] * proporcao
                
                dfs_novos.append(df_novo)
                print(f"   -> {celula_destino} ({proporcao*100:.0f}%)")
            
            df = df[~mask].copy()
    
    if dfs_novos:
        df = pd.concat([df] + dfs_novos, ignore_index=True)
        print(f"Celulas quebradas. Total de linhas: {len(df)}")
    
    return df


def aplicar_cod_fila(df):
    print("\nAplicando codigos de fila")
    
    df = df.merge(
        DEPARA_FILA,
        on=['dsc_empresa', 'dsc_celula', 'dsc_tipo_midia'],
        how='left'
    )
    
    filas_faltantes = df['cod_fila'].isna().sum()
    if filas_faltantes > 0:
        print(f"{filas_faltantes} linhas sem codigo de fila")
        print("\nCombinacoes sem fila:")
        sem_fila = df[df['cod_fila'].isna()][['dsc_empresa', 'dsc_celula', 'dsc_tipo_midia']].drop_duplicates()
        print(sem_fila)
    else:
        print(f"Todas as {len(df)} linhas possuem codigo de fila")
    
    return df

# O HC previsto vem da coluna PA LOG. da planilha (pa_dim_original)
def calcular_metricas_base(df):
    print("\nCalculando metricas base")
    
    df['recebidas'] = df['vol_original']
    df['TMO'] = df['tmo_original']
    df['NS'] = df['ns_original']
    df['HC PREVISTO BRUTO'] = df['pa_dim_original']
    
    df['atendidas'] = df['recebidas'] * (1 - TAXA_ABANDONO)
    
    df['taxa'] = df['dsc_celula'].map(DEPARA_TAXA).fillna(TAXA_PADRAO)
    
    df['PA'] = df['HC PREVISTO BRUTO'] / df['taxa']
    
    df['PA LIQ'] = df['PA'] * (1 - TAXA_PAUSAS)
    
    # NS e TMO não podem ser somados no BI. Esses auxiliares permitem a média
    # ponderada: soma do Aux dividida pela soma de recebidas (NS) ou atendidas (TMO)
    df['Aux_NS'] = df['recebidas'] * df['NS']
    df['Aux_TMO'] = df['atendidas'] * df['TMO']
    
    print(f"Metricas calculadas para {len(df)} linhas")
    
    return df


def aplicar_multiplicadores_volume(df):
    print("\nAplicando multiplicadores de volume")
    
    # muda o volume, então atendidas e os auxiliares são recalculados junto
    for (celula, tipo_midia), multiplicador in MULTIPLICADORES_VOLUME.items():
        if multiplicador != 1:
            mask = (df['dsc_celula'] == celula) & (df['dsc_tipo_midia'] == tipo_midia)
            linhas_afetadas = mask.sum()
            
            if linhas_afetadas > 0:
                print(f"{celula} + {tipo_midia}: {linhas_afetadas} linhas x {multiplicador}")
                
                df.loc[mask, 'recebidas'] = df.loc[mask, 'recebidas'] * multiplicador
                
                df.loc[mask, 'atendidas'] = df.loc[mask, 'recebidas'] * (1 - TAXA_ABANDONO)
                df.loc[mask, 'Aux_NS'] = df.loc[mask, 'recebidas'] * df.loc[mask, 'NS']
                df.loc[mask, 'Aux_TMO'] = df.loc[mask, 'atendidas'] * df.loc[mask, 'TMO']
    
    return df


def aplicar_zeros_por_dia_semana(df):
    print("\nAplicando zeros por dia da semana")
    
    colunas_zerar = ['recebidas', 'TMO', 'NS', 'atendidas', 'HC PREVISTO BRUTO', 'PA', 'PA LIQ', 'Aux_NS', 'Aux_TMO']
    
    for celula, dias_zerar in REGRAS_ZERAR_POR_DIA.items():
        mask = (df['dsc_celula'] == celula) & (df['dia_semana'].isin(dias_zerar))
        linhas_afetadas = mask.sum()
        
        if linhas_afetadas > 0:
            dias_nome = {0:'Seg', 1:'Ter', 2:'Qua', 3:'Qui', 4:'Sex', 5:'Sab', 6:'Dom'}
            dias_str = ', '.join([dias_nome[d] for d in dias_zerar])
            print(f"{celula}: Zerando {linhas_afetadas} linhas ({dias_str})")
            
            df.loc[mask, colunas_zerar] = 0
    
    return df


def limpar_e_ordenar_colunas(df):
    print("\nFinalizando dataframe")
    
    df['dat_chamada'] = df['dat_chamada'].dt.strftime('%d/%m/%Y')
    
    df = df.rename(columns={
        'recebidas': 'RECEBIDAS',
        'atendidas': 'ATENDIDAS'
    })
    
    colunas_finais = [
        'dsc_empresa',
        'dsc_celula',
        'cod_fila',
        'dsc_tipo_midia',
        'dat_chamada',
        'tmp_chamada',
        'RECEBIDAS',
        'ATENDIDAS',
        'TMO',
        'NS',
        'PA',
        'PA LIQ',
        'HC PREVISTO BRUTO',
        'Aux_NS',
        'Aux_TMO',
        'Mês',
        'Ano'
    ]
    
    df = df[colunas_finais]
    
    print(f"DataFrame finalizado com {len(df)} linhas e {len(colunas_finais)} colunas")
    
    return df


def pipeline_completo(pasta_base, ano, mes):
    print("Iniciando processamento")
    
    # Extrai informacoes dos arquivos
    print("\nLendo arquivos")
    arquivos_info = extrair_informacoes_dimensionamento(pasta_base)
    print(f"{len(arquivos_info)} arquivos encontrados")
    
    # Le todos os arquivos e consolida dados brutos
    print("\nConsolidando dados brutos")
    dfs_brutos = []
    arquivos_com_erro = []
    
    for info in arquivos_info:
        try:
            df_excel = ler_arquivo_excel(info['arquivo'], ano, mes)
            df_processado = processar_dados_brutos(
                df_excel,
                info['empresa'],
                info['celula'],
                info['tipo_midia'],
                ano,
                mes
            )
            dfs_brutos.append(df_processado)
            print(f"   {info['empresa']} | {info['celula']} | {info['tipo_midia']} ({len(df_processado)} linhas)")
        except Exception as e:
            print(f"   Erro: {info['celula']} - {e}")
            arquivos_com_erro.append(f"{info['arquivo']} - {e}")
    
    if not dfs_brutos:
        raise FileNotFoundError(f"Nenhuma planilha Dimens válida em {pasta_base}")

    df = pd.concat(dfs_brutos, ignore_index=True)
    print(f"\nTotal consolidado: {len(df)} linhas")
    
    # Aplica transformacoes
    df = aplicar_normalizacoes(df)
    df = aplicar_quebra_celulas(df)
    df = aplicar_cod_fila(df)
    df = calcular_metricas_base(df)
    df = aplicar_multiplicadores_volume(df)
    df = aplicar_zeros_por_dia_semana(df)
    df = limpar_e_ordenar_colunas(df)

    if arquivos_com_erro:
        print(f"\nATENÇÃO: {len(arquivos_com_erro)} arquivo(s) ficaram de fora:")
        for erro in arquivos_com_erro:
            print(f"   {erro}")

    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Consolida as planilhas de dimensionamento")
    parser.add_argument('--ano', type=int, default=ANO)
    parser.add_argument('--mes', type=int, default=MES)
    args = parser.parse_args()

    df_final = pipeline_completo(PASTA_BASE, args.ano, args.mes)
    
    print("\nResultado final")
    print(f"Shape: {df_final.shape}")
    print(f"\nPrimeiras linhas:")
    print(df_final.head(20))
    
    arquivo_saida = f'dimensionamento_{args.ano}_{args.mes}.xlsx'
    df_final.to_excel(arquivo_saida)
    print(f"\nArquivo salvo: {arquivo_saida}")

    print("\nResumo de empresas, celulas e tipos de midia")

    resumo = (
        df_final[['dsc_empresa', 'dsc_celula', 'cod_fila','dsc_tipo_midia']]
        .drop_duplicates()
        .sort_values(by=['dsc_empresa', 'dsc_celula', 'dsc_tipo_midia'])
    )

    print(resumo.to_string(index=False))
    print("\nTotal de combinacoes unicas:", len(resumo))