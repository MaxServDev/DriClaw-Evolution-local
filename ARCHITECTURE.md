# DriClaw v4.0 — Architecture & Context Manifesto

> **CRITICAL INSTRUCTION FOR ALL AI CODING AGENTS (ANTIGRAVITY / CURSOR / WINDSURF):**
> READ THIS FILE BEFORE MODIFYING THE CODEBASE.
> DO NOT DELETE OR OVERWRITE EXISTING FEATURES OUTLINED HERE.
> Context loss between agent sessions MUST be mitigated by consulting this document.

## 1. System Topology
- **Core Strategy:** Brain vs. Hands.
  - **Hands (Tools):** `src/tools/*.py`. Generic, stateless Python functions. No hardcoded logic. Return pure JSON/Text.
  - **Brain (Skills):** `.agents/skills/*/SKILL.md`. Markdown instructions dictating personality, filtering, and LLM orchestration.
- **Database Topology (Segmented):**
  - `data/driclaw.db`: Core system data (Messages, Users, Memory, Knowledge, Routines).
  - `database/finances.db`: Financial modules (Transactions, Categories, Accounts).
  - `database/tasks.db`: Local task management.
- **API Router:** `FastAPI` + Webhook listening for `EvolutionAPI` (`messages.upsert`).
- **Engine:** `AgentLoop` (ReAct format) + `AgentController`.
- **Debouncer:** `MessageDebouncer` consolida mensagens consecutivas antes de processar.
- **Browser Headless:** `BrowserSubagentTool` (Playwright/Chromium) para OSINT e leitura de sites que bloqueiam scrapers simples.

## 2. Multi-Provider LLM Architecture
- **Primary:** Gemini 2.5 Flash (Google `google-genai` SDK).
- **Fallbacks:** OpenAI GPT-4o (Visão + TTS/STT), DeepSeek Chat.
- **Registry:** `ProviderFactory` seleciona o provider ativo via `LLM_PROVIDER` no `.env`.
- **Vision:** Delegada a `VisionAssistantTool` (GPT-4o) — o motor principal de raciocínio não vê imagens diretamente.

## 3. Multi-User Architecture & Security (March 2026 Update)
- Replaced flat `.env` whitelist with database-driven `users` table.
- **RBAC (Role Based Access Control):** Users are evaluated via `UserRepository`.
- Skills and Tools possess an `is_public` attribute in metadata. Admin-only tools (like explicit messaging or server management) are hidden dynamically.
- `user_id` is automatically injected into tools by `AgentController` to enforce strict data isolation inside the SQLite database, particularly for financial tools (`ControleFinanceiroTool`).

## 4. Persistent Memory Subsystem
- The framework has two distinct memory layers:
  1. **Short-Term Context:** Maintained by `MemoryManager` (truncating at 40 messages to prevent LLM hallucination). Wiped via the `/memoria` or `/reset` command triggering `reset_memory.py`.
  2. **Long-Term Memory (Knowledge Base):** A table in SQLite named `knowledge_base` (created manually/implicitly) accessed through `src/memory/knowledge_repo.py`. The `ManageMemoryTool` (`manage_memory.py`) exposes this repository to the agents. It allows the agent to persist user preferences across resets. 
  - **Do NOT delete the `knowledge_base` integration** when refactoring memory management. It is a core feature for the user.

## 5. Stability Guarantees
- **AgentLoop Self-Correction:** The AgentLoop has a fallback mechanism parsing `[SISTEMA: ERRO DE FORMATO]` instead of crashing if the LLM breaks the ReAct format.
- **System Tags Scrubber:** Tokens like `[SISTEMA_REQUISICAO_RESET]` or `[SISTEMA_SEND_FILE:]` are scrubbed from textual replies before being sent via `WhatsAppOutputHandler`.
- **GeminiProvider Exception Bubbling (March 2026):** `ResourceExhausted` and `GoogleAPIError` are re-raised (not swallowed) so the `AgentController` can execute its recovery logic (memory cleanup + user notification). Only truly unknown exceptions return `""`.
- **Brace-Balanced JSON Parser (March 2026):** `AgentLoop` uses a character-by-character parser (not regex) to extract `Action Input` JSON, correctly handling nested braces inside strings (scripts, email templates with `{}`).
- **DB Singleton Lock (March 2026):** `db.get_connection()` uses `asyncio.Lock` with double-checked locking to prevent race conditions during concurrent initialization at startup.
- **Context-Aware Skill Routing (March 2026):** The `SkillRouter` LLM fallback receives the last 3 conversation messages as context, enabling correct routing for ambiguous follow-up messages (e.g., "id 7 pode apagar" after a routine listing).

## 6. Code Quality Standards (Mandatory)

> [!IMPORTANT]
> **PEP 8 Compliance is Mandatory for all Python code in this project.** This is enforced via Ruff linter (configured in `pyproject.toml`).

### 6.1 Python Style Guide (PEP 8)

All Python code **MUST** adhere strictly to [PEP 8 — Style Guide for Python Code](https://www.python.org/dev/peps/pep-0008/). Key rules:

#### **Imports**
- ✅ **Rule 1:** All imports must be at the **top of the file**, before any code.
- ✅ **Rule 2:** Import order: `stdlib` → `third-party` → `local imports`.
- ✅ **Rule 3:** One import per line (except: `from x import a, b, c` is acceptable).
- ✅ **Rule 4:** Remove **unused imports** immediately. Use `ruff check --select F401` to find them.

```python
# ❌ WRONG: Imports scattered
import logging
from fastapi import FastAPI

logger = logging.getLogger(__name__)

from src.tools.tool_registry import ToolRegistry  # ← Import in middle of code!

# ✅ CORRECT: All imports at top
import logging
from fastapi import FastAPI

from src.tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)
```

#### **Line Length**
- ✅ **Rule 5:** Maximum **79 characters** per line (strict).
- ✅ **Rule 6:** For long function signatures, use line breaks:

```python
# ❌ WRONG: Line too long (88 chars)
async def webhook_whatsapp(request: Request, apikey: str | None = Header(default=None)):

# ✅ CORRECT: Broken into multiple lines
async def webhook_whatsapp(
    request: Request,
    apikey: str | None = Header(default=None),
):
```

#### **Whitespace**
- ✅ **Rule 7:** Two blank lines before **top-level function/class definitions**.
- ✅ **Rule 8:** One blank line before **method definitions inside classes**.
- ✅ **Rule 9:** No trailing whitespace at end of lines.

```python
def function_one():
    pass

# Two blank lines here
def function_two():
    pass

class MyClass:
    def method_one(self):
        pass
    # One blank line here
    def method_two(self):
        pass
```

#### **Naming Conventions**
- ✅ **Rule 10:** Variable/function names: `snake_case` (lowercase with underscores).
- ✅ **Rule 11:** Class names: `PascalCase` (capitalized, no underscore).
- ✅ **Rule 12:** Constants: `UPPER_SNAKE_CASE`.

```python
# Snake case for variables and functions
user_id = "12345"
def get_user_data():
    pass

# Pascal case for classes
class UserRepository:
    pass

# Upper snake case for constants
MAX_RETRIES = 5
TIMEZONE = "America/Sao_Paulo"
```

### 6.2 Linting & Enforcement

**Tool:** [Ruff](https://docs.astral.sh/ruff/)  
**Config:** `pyproject.toml`

**Before committing, always run:**
```bash
ruff check src/ --fix  # Auto-fix simple violations
ruff check src/        # Report remaining violations
```

**Common Ruff error codes:**
| Code | Meaning | Example |
|------|---------|---------|
| E501 | Line too long | Line > 79 characters |
| F401 | Unused import | `import os` but never use it |
| E302 | Expected 2 blank lines | Missing blank lines before function |
| W291 | Trailing whitespace | Space at end of line |
| E225 | Missing whitespace | `x=1` should be `x = 1` |

**Pre-commit hook (optional but recommended):**
Add to `.git/hooks/pre-commit`:
```bash
#!/bin/bash
ruff check src/ || exit 1  # Block commit if linting fails
```

### 6.3 When NOT to Break PEP 8

**Exception 1: Long strings in docstrings**
```python
def myfunction():
    """
    This is a very long docstring that explains something complex and goes beyond 79 characters because it's important context.
    """
    pass
```

**Exception 2: URLs in comments**
```python
# See detailed docs at https://example.com/very/long/path/to/documentation/page
```

**Exception 3: Regex patterns (if breaking them makes them unreadable)**
```python
regex = re.compile(r"very_long_and_complex_regex_pattern_that_cannot_be_broken_for_readability")
```

### 6.4 WhatsApp JID vs LID Resolution (Evolution API v2.2.3+)

> [!IMPORTANT]
> **Evolution API v2.2.3 changed the format of user identifiers in webhooks from JID to LID.** DriClaw v4.0+ handles both formats automatically.

**The Problem:**
- **Before (JID)**: `remoteJid = "5511999999999@s.whatsapp.net"`
- **After (LID)**: `remoteJid = "3f8c2ba1c3f@lid"` (Lead ID, not the phone number)

**DriClaw's Solution:**
```
WhatsApp Message Received (with LID)
    ↓
[whatsapp_input.py] Extracts ID from remoteJid (e.g., "3f8c2ba1c3f")
    ↓
Check WHATSAPP_LID_MAPPING in config
    ├─ If LID is mapped: Convert to real number (e.g., "5511999999999")
    └─ If not mapped: Try dynamic resolution via resolve_number()
    ↓
User identified by real phone number → Continue processing
```

**How to Configure:**

**Option 1: Environment Variable (Recommended)**
```bash
# In .env file
WHATSAPP_LID_MAPPING='{"3f8c2ba1c3f": "5511999999999", "a7d9f2e8b1c": "5511987654321"}'
```

**Option 2: Database Tool**
Run the `/gerenciar-usuarios vincular_lid` tool:
```
Max: Dri, vincule o LID 3f8c2ba1c3f ao meu número
Dri: [Execute gerenciar_usuarios com action="vincular_lid", phone_number="5511999999999", whatsapp_lid="3f8c2ba1c3f"]
```

**Fallback (Automatic):**
If the LID is not manually mapped, DriClaw attempts dynamic resolution via `resolve_number()`. This works if your WhatsApp client instance has the contact cached.

**Backward Compatibility:**
If Evolution API reverts to JID or if you're using an older version, the system still works — it extracts the number directly from JID without needing the mapping.

---

## 7. Google Services & Data Isolation (Current Limitation)

> [!WARNING]
> **Google Services are NOT isolated by user in DriClaw v4.0.** This is a known architectural limitation documented here for transparency.

### 7.1 Current State (v4.0 - Shared Account Model)

**Architecture:**
- All Google integrations (Drive, Gmail, Calendar, Contacts) use a **single shared OAuth2 credential** stored in `token.json`
- This credential is configured at **deployment time** and applies to all users
- `user_id` parameter is accepted by Google tools but **NOT used for data isolation**

**Data Flow:**
```
User Input (e.g., "Max")
    ↓
AgentController (checks is_admin)
    ↓
IF is_admin=true:
    ✅ Can call GoogleDriveTool, GoogleGmailTool, etc.
    └→ All access the SAME shared Google account
    
IF is_admin=false (guest):
    ❌ RBAC blocks access at SKILL level
    └→ Skill "gerenciar-drive" has is_public: false
    └→ Never reaches the tool
```

**RBAC Applies to SKILLS, Not to DATA:**
- Max (admin) → Sees MAIN account's Drive, Gmail, Calendar
- João (guest) → Cannot access Google tools (is_public: false)
- If João becomes admin → Would access SAME data as Max

### 7.2 Affected Skills (Shared Account)

| Skill | Tool | Isolation |
|-------|------|-----------|
| gerenciar-drive | GoogleDriveTool | ❌ Shared |
| operar-gmail | GoogleGmailTool | ❌ Shared |
| gerenciar-agenda | GoogleCalendarTool | ❌ Shared |
| gerenciar-contatos | GoogleContactsTool | ❌ Shared |

**NOT Shared (Local/DB-backed):**
| Skill | Tool | Isolation |
|-------|------|-----------|
| gerenciar-tarefas | LocalTasksTool | ✅ Per-user (SQLite) |
| controle_financeiro | ControleFinanceiroTool | ✅ Per-user (SQLite) |

### 7.3 Why This Design?

**Initial Trade-Off (Chosen for v4.0):**
```
Shared Account Model:
├─ ✅ Simplicity: 1 token.json for entire deployment
├─ ✅ No OAuth flow per user: Lower complexity
├─ ✅ Faster development
└─ ❌ Zero data isolation between users
```

**Alternative (Avoided for v4.0):**
```
Multi-Tenant Model (token_max.json, token_joao.json):
├─ ✅ Per-user isolation
├─ ✅ True privacy
├─ ❌ Complex credential management
├─ ❌ OAuth flow per user
├─ ❌ ~2-3 weeks of refactoring  
└─ ❌ Higher operational overhead
```

### 7.4 Roadmap for Isolation

**v4.1 (Next Quarter):** Add Audit Logging
```python
# New table: audit_log
# Records: user_id, action, tool_name, timestamp, data_accessed
# Benefit: Track who accessed what without blocking
```

**v5.0 (Major Version):** Multi-Tenant Google Support
```python
# Each admin user manages their own Google credentials
# token_max.json (Max's personal account)
# token_joao.json (João's personal account if promoted to admin)
# Each user works with THEIR OWN data
```

### 7.5 Security Posture (Current)

**Risk Level:** 🟡 MEDIUM (for shared deployments with admins)

> [!NOTE]
> **DriClaw Deployment Model:** Only the creator/owner (Max) is admin. All other users are guests with restricted access. This significantly simplifies the security model:
> - ✅ Only 1 person (Max) can access Google tools
> - ✅ Guests cannot see or modify Google data
> - ✅ Multi-tenant complexity is NOT a concern
> - ✅ No credential rotation needed between users

**Mitigation:** 
- ✅ Only admins can access Google tools (RBAC)
- ✅ All operations are logged to `main.log`
- ✅ Database operations are isolated per `conversation_id`
- ⚠️ Audit trail needs implementation (v4.1)

**NOT Suitable For:**
- ❌ Multi-tenant SaaS (different companies)
- ❌ High-privacy enterprise scenarios
- ❌ Deployments with multiple admins

**Suitable For:**
- ✅ Personal assistant (Single admin, multiple guests)
- ✅ Private team (trusted single owner)
- ✅ Prototype/MVP phase

## 8. Skill File Structure & Safe Editing Protocol

> [!CRITICAL]
> **SKILL.md files have CRITICAL METADATA that MUST NEVER be lost during edits.**

### 8.1 Anatomy of a SKILL.md File

Every SKILL.md file has **two critical sections** that must survive editing:

```yaml
---
name: skill-name                          # ← CRITICAL: Unique identifier
description: Brief description             # ← CRITICAL: Indexing & discovery
metadata:
  keywords: [list, of, index, words]      # ← CRITICAL: LLM skill selection
allowed-tools:                             # ← CRITICAL: Tool access control
  - tool_1
  - tool_2
metadata:
  author: DriClaw                          # ← CRITICAL: Accountability
  version: "X.Y"                           # ← CRITICAL: Change tracking
is_public: true|false                     # ← CRITICAL: RBAC enforcement
---

# Instructional Content Below
# This is where personality, rules, and examples live
```

**Why This Matters:**
- **name:** Identifies the skill uniquely in the system
- **keywords:** Enables LLM to SELECT this skill for user requests
- **allowed-tools:** Prevents unauthorized tool execution
- **is_public:** Controls who can use the skill (RBAC)
- **version:** Tracks changes and regressions
- **author:** Accountability for decision-making

**If ANY of this is lost:** Skill becomes invisible, broken, or insecure.

### 8.2 Safe Editing Checklist (MANDATORY)

**BEFORE editing a SKILL.md:**

1. ✅ **Read entire file** (all lines, top to bottom)
2. ✅ **Copy the metadata block** (everything between `---` markers) to a text buffer
3. ✅ **Make your edits** to the instructional content
4. ✅ **Verify the metadata block** is STILL INTACT (exact match with buffer)
5. ✅ **Increment version** if content is substantive (e.g., "3.1" → "3.2")
6. ✅ **Test the skill** by asking it to respond (if possible)

**AFTER editing, ALWAYS:**
- Read the edited file TOP TO BOTTOM
- Confirm no metadata was lost
- Confirm keywords/allowed-tools still match the new content
- If you removed keywords, add them back

### 8.3 Common "Gotchas" When Editing SKILL.md

**❌ Mistake 1: Restructuring without checking metadata**
```yaml
# ❌ WRONG: Metadata got corrupted
---
name: operar-gmail
description: ...
# Content starts, no metadata closing!
# Leads to missing allowed-tools section
```

**✅ CORRECT: Always preserve the YAML block**
```yaml
---
name: operar-gmail
description: ...
metadata:
  keywords: [...]
allowed-tools: [...]
metadata:
  author: DriClaw
  version: "3.2"
is_public: false
---

# THEN instructional content
```

**❌ Mistake 2: Removing keywords because they "seem redundant"**
```yaml
# ❌ WRONG: Removed "enviar" because it seemed implied
metadata:
  keywords: [email, gmail, procura, busca]  # Missing "enviar"!
  
# Result: User says "Envia um email" and Dri doesn't even SELECT this skill
```

**✅ CORRECT: Keep all keywords that describe what the skill does**
```yaml
metadata:
  keywords: [email, gmail, procura, busca, enviar, responder, marcar, lido]
```

**❌ Mistake 3: Accidentally removing an allowed-tool**
```yaml
# ❌ WRONG: Removed web_search by accident
allowed-tools:
  - google_gmail
  - script_executor
  - reset_memory
  # web_reader, web_search removed!
```

**✅ CORRECT: Only remove tools if they're truly unused**
```yaml
allowed-tools:
  - google_gmail
  - script_executor
  - reset_memory
  - web_reader
  - web_search
  - vision_analysis
  - file_generator
```

### 8.4 Version Bumping Rules

- **Patch bump (3.1 → 3.1.1):** Minor wording fixes, typos, clarifications
- **Minor bump (3.1 → 3.2):** Substantive instruction changes, new examples, reorganization
- **Major bump (3.x → 4.0):** Complete rewrite, behavior change, tool changes

**Example:** Reorganizing email instructions = **3.1 → 3.2** ✅

### 8.5 Validation Script (Optional but Recommended)

Before committing SKILL.md changes:

```bash
# Check YAML syntax
python -c "
import yaml
with open('.agents/skills/skill-name/SKILL.md') as f:
    content = f.read()
    yaml_block = content.split('---')[1]
    yaml.safe_load(yaml_block)
    print('✅ YAML metadata is valid')
"

# Check that critical fields exist
python -c "
import yaml
with open('.agents/skills/skill-name/SKILL.md') as f:
    content = f.read()
    yaml_block = content.split('---')[1]
    data = yaml.safe_load(yaml_block)
    assert data.get('name'), 'Missing name!'
    assert data.get('allowed-tools'), 'Missing allowed-tools!'
    assert 'version' in str(data), 'Missing version!'
    print('✅ All critical metadata fields present')
"
```

---

## Contribution Rules
Review `.antigravityrules/SKILL.md` for SDD (Spec-Driven Development) methodology. This `ARCHITECTURE.md` file guarantees existing structural knowledge is not lost when initializing a new LLM conversation context.
