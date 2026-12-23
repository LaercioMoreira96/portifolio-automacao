"""Regras da consolidação. Para mudar mês, nomes, taxas ou filas, é só aqui."""
import pandas as pd

# Mês e ano da previsão. Também dá pra passar na hora: --ano 2026 --mes 4
ANO = 2026
MES = 4

# Onde ficam as planilhas recebidas, uma pasta por empresa
PASTA_BASE = r"./dados"

# Cada versão da planilha chama a célula de um jeito. Aqui vai cada variação
# e o nome que os nossos relatórios usam. Apareceu nome novo? É só incluir.
DEPARA_CELULAS = {
    'Célula_Base_1': 'Atendimento N1',
    'Variação_CB1_1': 'Atendimento N1',
    'Variação_CB1_2': 'Atendimento N1',
    'Variação_CB1_3': 'Atendimento N1',
    'Variação_CB1_4': 'Atendimento N1',
    'Variação_CB1_5': 'Atendimento N1',
    'Variação_CB1_6': 'Atendimento N1',
    'Célula_Base_2': 'Suporte Técnico',
    'Variação_CB2_1': 'Suporte Técnico',
    'Célula_Base_3': 'Procon',
    'Célula_Base_4': 'Atendimento N2',
    'Célula_Base_5': 'Atendimento N1',
    'Variação_CB2_2': 'Suporte Técnico',
    'Variação_CB2_3': 'Suporte Técnico',
    'Célula_Base_6': 'Atendimento N1',
    'Célula_Base_7': 'Atendimento N2',
    'Variação_CB2_4': 'Ouvidoria',
    'Variação_CB2_5': 'Ouvidoria'
}

# Do que vem no nome do arquivo para o que o relatório usa (FONADO também é voz)
DEPARA_TIPO_MIDIA = {
    'VOZ': 'voice',
    'CHAT': 'chat',
    'FONADO': 'voice',
    'NÃO IDENTIFICADO': None
}

# Arquivo que não diz se é voz ou chat: usa o canal padrão da célula (o resto vira voz)
REGRAS_TIPO_MIDIA = {
    'Suporte Técnico': 'chat',
    'Atendimento N2': 'voice',
    'Ouvidoria': 'voice'
}

# Parte das chamadas abandonadas e do tempo em pausa (referências gerais de call center)
TAXA_ABANDONO = 0.049
TAXA_PAUSAS = 0.1033

# PA = posição de atendimento. O HC previsto da planilha é dividido por essa taxa
# pra virar PA: 1.77 é o padrão, essas duas células contam 1 pra 1
DEPARA_TAXA = {
    'Suporte Técnico': 1.0,
    'Atendimento N2': 1.0
}
TAXA_PADRAO = 1.77

# Código da fila no sistema, por empresa + célula + canal. É a chave que liga
# a previsão aos dados de atendimento. Sem fila aqui, a linha sai sem código.
DEPARA_FILA = pd.DataFrame([
    ['EMPRESA1', 'Procon', 'FILA-E1-PC-001', 'chat'],
    ['EMPRESA1', 'Atendimento N2', 'FILA-E1-N2-001', 'chat'],
    ['EMPRESA1', 'Ouvidoria', 'FILA-E1-OV-001', 'voice'],
    ['EMPRESA2', 'Suporte Técnico', 'FILA-E2-ST-001', 'chat'],
    ['EMPRESA2', 'Procon', 'FILA-E2-PC-001', 'chat'],
    ['EMPRESA2', 'Procon', 'FILA-E2-PC-002', 'voice'],
    ['EMPRESA2', 'Atendimento N2', 'FILA-E2-N2-001', 'chat'],
    ['EMPRESA2', 'Atendimento N2', 'FILA-E2-N2-002', 'voice'],
    ['EMPRESA2', 'Atendimento N1', 'FILA-E2-N1-001', 'chat'],
    ['EMPRESA2', 'Atendimento N1', 'FILA-E2-N1-002', 'voice'],
    ['EMPRESA3', 'Suporte Técnico', 'FILA-E3-ST-001', 'chat'],
    ['EMPRESA3', 'Procon', 'FILA-E3-PC-001', 'chat'],
    ['EMPRESA3', 'Procon', 'FILA-E3-PC-002', 'voice'],
    ['EMPRESA3', 'Atendimento N2', 'FILA-E3-N2-001', 'chat'],
    ['EMPRESA3', 'Atendimento N2', 'FILA-E3-N2-002', 'voice'],
    ['EMPRESA3', 'Atendimento N1', 'FILA-E3-N1-001', 'chat'],
    ['EMPRESA3', 'Atendimento N1', 'FILA-E3-N1-002', 'voice'],
    ['EMPRESA3', 'Ouvidoria', 'FILA-E3-OV-001', 'voice']
], columns=['dsc_empresa', 'dsc_celula', 'cod_fila', 'dsc_tipo_midia'])

# No chat o atendente fica com várias telas ao mesmo tempo, então o volume
# da planilha é multiplicado pelo número de telas
MULTIPLICADORES_VOLUME = {
    ('Atendimento N1', 'chat'): 3,
    ('Atendimento N2', 'chat'): 3,
    ('Procon', 'chat'): 3,
    ('Suporte Técnico', 'chat'): 4,
    ('Atendimento N2', 'voice'): 1,
    ('Ouvidoria', 'voice'): 1
}

# Dias em que a célula não atende: a planilha às vezes traz valor, então zera
# (0=segunda, 6=domingo)
REGRAS_ZERAR_POR_DIA = {
    'Suporte Técnico': [5, 6],
    'Atendimento N2': [6],
    'Atendimento N1': [6],
}

# Célula que vem somada na planilha mas é acompanhada separada no relatório.
# Volume e PA são repartidos na proporção abaixo
REGRAS_QUEBRA_CELULA = {
    'Atendimento N1': [
        ('Procon', 0.5),
        ('Atendimento N2', 0.5)
    ]
}
