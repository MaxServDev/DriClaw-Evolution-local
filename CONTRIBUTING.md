# Guia de Contribuição e Governança de IA ✨🧠

Este documento define os padrões técnicos e arquiteturais do projeto **DriClaw**, garantindo que qualquer desenvolvedor (humano ou IA) mantenha a integridade do sistema.

## 🏗️ Arquitetura: Cérebro (Skills) vs. Mãos (Tools)

O projeto segue estritamente a separação entre execução técnica e lógica comportamental:

1.  **Ferramentas (Mãos - `src/tools/`):** 
    - Devem ser puras e técnicas. 
    - Retornam apenas dados estruturados (JSON).
    - Não tomam decisões de negócio.
    - **⛔ NUNCA contenham nomes de usuário, IDs ou preferências pessoais hardcoded.** Use padrões nativos da API (ex: `'primary'`) ou variáveis de ambiente.
    - **🌐 Portabilidade Obrigatória**: Todo e qualquer caminho de arquivo (tokens, databases, pastas temporárias) **deve** ser resolvido usando `config.BASE_DIR`. Nunca use caminhos relativos ou absolutos fixos.
    - **⚡ Async Obrigatório**: Chamadas HTTP externas dentro de tools **devem** usar `httpx.AsyncClient` (nunca `requests`). O servidor é inteiramente assíncrono (FastAPI + uvicorn). Chamadas síncronas bloqueiam todo o event loop.
2.  **Skills (Cérebro - `.agents/skills/`):** 
    - Definem o comportamento, tom de voz e regras de negócio.
    - Filtram ferramentas necessárias via metadados YAML.
    - Podem conter scripts injetáveis para processamento de dados.
    - **São o único lugar para preferências específicas do usuário** (ex: "Max prefere a aba Principal do Gmail").
    - **Sincronia de Entrega**: Ao baixar arquivos ou gerar imagens, a Skill deve obrigatoriamente incluir a tag de sistema correspondente (`[SISTEMA_SEND_FILE:]` ou `[SISTEMA_SEND_IMAGE:]`) na resposta final.

> [!CAUTION]
> **Anti-Hardcoding Rule:** Qualquer dado específico de usuário encontrado em código Python (nomes de agendas, e-mails, IDs, listas) é uma violação arquitetural e deve ser refatorado. Ver Regra 13 em `.antigravityrules/SKILL.md` para detalhes e exemplos.


## 📜 Metodologia SDD (Spec-Driven Development)

Para garantir estabilidade e evitar erros de "tentativa e erro", seguimos este fluxo:
1.  **Planejamento**: Criar `implementation_plan.md` antes de qualquer alteração.
2.  **Priorização de Conhecimento Interno**: Antes de propor uma nova ferramenta ou script, o desenvolvedor (humano ou IA) **deve** buscar na base de código se já existe algo semelhante que possa ser compartilhado ou adaptado. 
3.  **Especificação**: Definir arquivos e snippets no `spec.md`.
4.  **Implementação**: Codificar apenas após aprovação do plano.

## 🤖 Para Agentes de IA (Instruções Adicionais)

Se você é um assistente de IA trabalhando neste projeto:
- Leia sempre as regras detalhadas em [`.antigravityrules/SKILL.md`](.antigravityrules/SKILL.md).
- **Sincronização Obrigatória**: Nunca refatore uma Tool sem verificar se a Skill correspondente em `.agents/skills/` precisa de atualização.
- **Portabilidade**: Este repositório está preparado para ser interpretado por ferramentas como Cursor (`.cursorrules`) e Windsurf (`.windsurfrules`) através de espelhamento destas diretrizes.

---
*Dri v4.0: Identidade multi-usuário (RBAC), browser headless (Playwright), multi-provider LLM (Gemini/OpenAI/DeepSeek), debouncer e 22 skills ativas. Fundamento Brain vs. Hands consolidado. Modular, escalável e fácil de manter por qualquer inteligência.*

> [!NOTE]
> A skill `gerenciar-rotinas` é a **maestrina do sistema de alarmes**. Ela interpreta tanto pedidos de agendamento quanto órdenes disparadas automaticamente pelo Scheduler (polling SQLite). Qualquer nova rotina proativa deve ser configurada via esta skill, não com código Python estático.
