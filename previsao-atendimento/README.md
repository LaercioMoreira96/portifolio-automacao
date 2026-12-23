# 📊 Consolidação de previstos de call center

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![Power BI](https://img.shields.io/badge/sa%C3%ADda-Power%20BI-F2C811)

## O contexto

Uma operação de call center é dividida em **células** (atendimento, suporte, ouvidoria...), cada uma com atendimento por voz ou chat. Todo mês chegava a **previsão** de cada uma: quantas chamadas esperar, em que horários, o tempo médio de atendimento, o nível de serviço e quantas pessoas seriam necessárias.

O problema é que os arquivos vinham sem padrão e **não batiam com os nossos relatórios**: a mesma célula tinha um nome na planilha e outro nas nossas tabelas. Para usar os dados, era preciso ajustar tudo à mão no Excel.

O script faz essa tradução e entrega os dados prontos para entrar nas tabelas que o time já consumia.

| ⏳ Antes | ⚡ Depois |
|:---:|:---:|
| 2 a 3 horas no Excel | 5 minutos |

## Como funciona

```mermaid
flowchart LR
    A[📁 Planilhas por empresa] --> B[🏷️ Padroniza nomes] --> C[🔗 Liga às filas] --> D[🧮 Calcula posições] --> E[📈 Base para o BI]
```

1. **Lê as planilhas**, separadas em uma pasta por empresa.
2. **Descobre pelo nome do arquivo** qual é a célula e se é voz ou chat:
   ```text
   EMPRESA2/Dimens - Célula_Base_2 (CHAT).xlsx
      → empresa: EMPRESA2 | célula: Suporte Técnico | mídia: chat
   ```
3. **Padroniza os nomes** para os mesmos usados nos relatórios, e liga cada célula ao código da sua fila.
4. **Calcula os indicadores:** chamadas atendidas (descontando abandono) e posições de atendimento (descontando pausas).
5. **Aplica as regras da operação:** zera dia sem atendimento, multiplica o volume do chat com várias telas e reparte célula dividida.
6. **Gera um Excel único**, com uma linha por empresa, célula, fila, dia e horário.

## O que deu trabalho

O desafio não era juntar planilhas, e sim lidar com várias versões do mesmo arquivo e com erros de preenchimento. O código já prevê os casos:

| No arquivo | Como o script resolve |
|---|---|
| 🏷️ Mesma célula com nomes diferentes | `Variação_CB2_1` vira `Suporte Técnico` |
| ❓ Sem dizer se é voz ou chat | usa o padrão da célula |
| 🕳️ Campo vazio ou com texto no lugar de número | considera zero |
| 📅 Dia que não existe no mês | descarta |
| ⚠️ Planilha que não abre como esperado | lista no final, sem travar o resto |

> Projeto de portfólio: mostra como resolvi o problema. Empresas, células e filas são de exemplo.
