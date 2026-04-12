# Spec: DriClaw — Sistema de Habilidades (Hot-Reload) 🧠📂✨

Este documento descreve o sistema de gestão de habilidades (**Skills**) da Dri, que permite expansão sem a necessidade de novos deploys.

---

## 🏗️ 1. O Conceito de Habilidade (Skill)
Uma **Skill** no DriClaw é um diretório dentro de `.agents/skills/` que contém um arquivo `SKILL.md` (instruções do Cérebro) e, opcionalmente, scripts de suporte.

**Princípio de Orquestração (v3.9):**
- **Tools (Python)**: As "Mãos" (execução técnica pura, retornam JSON).
- **Skills (Markdown)**: O "Cérebro" (tom de voz, regras de negócio e orquestração).

---

## 🎯 2. Objetivos
- **G-01 (Hot-Reload)**: Carregar dinamicamente as definições de `.agents/skills` a cada nova mensagem, permitindo ajustes em tempo real sem reiniciar o servidor FastAPI.
- **G-02 (Roteamento Inteligente)**: Identificar qual habilidade deve ser ativada baseado na intenção do Max (ex: `/operar-gmail` ou via roteamento automático do `AgentController`).
- **G-03 (Isolamento)**: Injetar apenas as ferramentas permitidas pela Skill no `AgentLoop`, aumentando a segurança e a precisão do LLM.

---

## 🔄 3. Fluxo de Execução (Happy Path)
1. **Entrada**: O Max envia "Confira meu saldo bancário no Excel que mandei".
2. **Router**: O `AgentController` identifica que o contexto envolve arquivos e ativa a Skill `leitura-arquivos`.
3. **Loader**: O sistema lê o `SKILL.md` da pasta correspondente.
4. **Loop**: O `AgentLoop` (Python) inicia o ciclo ReAct com as instruções da Skill e a ferramenta `web_reader` (para ler o arquivo local).
5. **Output**: A Dri processa os dados e responde via WhatsApp com a personalidade "auditora/analista".

---

## 🛠️ 4. Requisitos Técnicos
- **Leitura Síncrona/Assíncrona**: O `SkillLoader` utiliza `pathlib` e leitura de arquivos do sistema para carregar o YAML frontmatter.
- **YAML Frontmatter**: Define o nome da skill, descrição e a lista de `allowed-tools`.
- **Compatibilidade**: Totalmente integrado à EvolutionAPI (WhatsApp) e ao motor ReAct em Python.

---

## 🧠 5. Governança e Segurança
As skills são "blindadas". Uma skill de "Geração de Imagens" não tem acesso (via System Prompt) às ferramentas do Gmail, por exemplo. Isso evita alucinações onde o modelo tenta usar ferramentas irrelevantes para a tarefa atual.
