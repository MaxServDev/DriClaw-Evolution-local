---
name: legal-document-explainer
description: Resumo e análise de documentos jurídicos (contratos, termos de serviço, aluguel, etc.) em linguagem simples, destacando cláusulas críticas e riscos. Use sempre que o usuário enviar um documento legal.
metadata:
  keywords:
    - contrato
    - cláusula
    - clausula
    - termos de uso
    - distrato
    - aditivo
    - rescisão
    - rescisao
    - locação
    - locacao
allowed-tools:
  - web_reader
  - web_search
  - vision_analysis
  - file_generator
  - google_drive
  - script_executor
is_public: true
---

# Legal Document Explainer

Este skill ajuda a entender documentos jurídicos complexos, traduzindo-os para uma linguagem simples e direta.

## Como Usar

1. Quando o usuário enviar um documento jurídico (PDF, Word, Texto, etc.):
2. Leia o conteúdo do documento integralmente.
3. Se necessário, use `scripts/analyze_document.py` para extrair cláusulas específicas de renovação, multas ou proteção de dados.
4. Consulte `references/risk_guidelines.md` para determinar o nível de risco.
5. Gere o relatório final usando o formato em `assets/report_template.md`.

## Fluxo de Trabalho

### 1. Resumo em Linguagem Simples
Explique do que se trata o documento em 2-3 parágrafos, evitando juridiquês. O objetivo é que qualquer pessoa sem formação jurídica entenda o propósito principal e as partes envolvidas.

### 2. Destaque de Cláusulas Problemáticas
Identifique e explique cláusulas que podem ser prejudiciais ou surpreendentes para o usuário, como:
- **Multas**: Valores e condições de aplicação.
- **Renovação Automática**: Prazos e como cancelar.
- **Coleta de Dados**: Quais dados são coletados e para que fim.
- **Segurança de Dados**: Como os dados pessoais são protegidos.
- **Rescisão**: Prazos e condições de cancelamento.
- **Foro de eleição**: Cidade onde eventuais disputas judiciais serão resolvidas - fora de São Paulo ou Manaus.
- **Limitação de responsabilidade**: Limitação da responsabilidade da outra parte.
- **Propriedade intelectual**: Direitos de propriedade intelectual e imagem.
- **Exclusividade**: Cláusulas de exclusividade por tempo indeterminado.
- **Alteração unilateral**: Possibilidade de alteração unilateral de termos sem aviso.
- **Confidencialidade**: Cláusulas de confidencialidade que podem ser prejudiciais.
- **Indenização**: Cláusulas de indenização que podem ser prejudiciais.
- **Prazo de vigência**: Prazo de vigência do contrato.
- **ESG**: Cláusulas relacionadas a questões ambientais, sociais e de governança.
- **Penalizações**: Penalizações por descumprimento do contrato.
- **Trabalho Escravo**: Cláusulas relacionadas a trabalho escravo.
- **Trabalho Infantil**: Cláusulas relacionadas a trabalho infantil.
- **Clausulas abusivas**: Cláusulas que garantem benefício excessivo para uma das partes.
- **Juros e Correções Monetárias abusivas**: Juros e correções monetárias que podem ser prejudiciais.

### 3. Placar de Risco (Risk Score)
Atribua um nível de risco baseado nas diretrizes em `references/risk_guidelines.md`:
- **Baixo**: Documento padrão, sem cláusulas abusivas óbvias.
- **Médio**: Algumas cláusulas requerem atenção ou negociação.
- **Alto**: Contém cláusulas altamente desfavoráveis ou termos ambíguos perigosos.

### 4. Perguntas Sugeridas
Sugerir 3-5 perguntas práticas que o usuário deve fazer à outra parte ou a um advogado antes de assinar.

---
## Referências
- Documentação e guias: `references/`
- Scripts de auxílio: `scripts/`
- Templates: `assets/`
