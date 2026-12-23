# ⌨️ Upload em massa no Salesforce

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-43B02A?logo=selenium&logoColor=white)

Precisava subir no Salesforce dados que vinham de outro sistema. Não dava para integrar no curto prazo, não havia uma API pronta para esse processo e o arquivo tinha limite de tamanho. A solução foi um robô que abre o navegador e **faz os cliques que eram feitos na mão**.

| ⏳ Antes | ⚡ Depois |
|:---:|:---:|
| mais de 1 hora clicando | 5 a 10 minutos, sozinho |

## Como funciona

```mermaid
flowchart LR
    A[📄 CSVs em partes] --> B[🔐 Login + 2FA] --> C[📤 Envia] --> D[🔄 Sincroniza] --> E[📋 Relatório]
```

No fim, ele mostra o que aconteceu com cada arquivo, e o motivo quando falha:

```text
✅ Sucesso: 2/4
  ✓ lista_PARTE1.csv
  ✓ lista_PARTE2.csv
⚠️  Duplicados (já estavam no sistema): 1/4
  - lista_PARTE3.csv
❌ Erros: 1/4
  ✗ lista_PARTE4.csv: Limite de API não liberou
```

## O que deu trabalho

Clicar é a parte fácil. O difícil era a tela não colaborar:

| Erro | Por que acontecia | Como o robô resolve |
|---|---|---|
| 📦 Arquivo recusado | o Salesforce tem limite de tamanho | o script que gera os CSVs (PowerShell, fora deste repositório) já divide em partes de 60KB |
| 🚦 Limite de API | o Salesforce limita a quantidade de requisições | recarrega e tenta de novo, até 10 vezes |
| ⏳ Sincronização pela metade | uma execução nem sempre levava tudo | repete até a tela parar de pedir, até 15 vezes |
| 🔁 Valor duplicado | o arquivo já tinha sido enviado | reconhece o aviso e pula |
| 💥 Navegador travado | o Chrome caía no meio do processo | abre outro, faz login e segue; o arquivo interrompido sai como erro |

> Projeto de portfólio: mostra como resolvi o problema. Os dados e os IDs da tela são de exemplo.
