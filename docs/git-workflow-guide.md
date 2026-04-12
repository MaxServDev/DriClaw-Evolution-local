# Guia de Fluxo de Trabalho Git: DriClaw 🐾🛡️🚀

Este guia estabelece as regras de ouro para o desenvolvimento e manutenção do projeto, garantindo estabilidade e organização.

---

## 🏗️ 1. As 4 Camadas de Branch

| Branch | Função | Estabilidade | Endpoint/Uso |
| :--- | :--- | :--- | :--- |
| **`main`** | **Produção** | 100% Estável | O robô que você usa no dia a dia. |
| **`homolog`**| **Homologação** | Candidato a Release | Onde você testa tudo antes do "Go Live". |
| **`develop`**| **Integração** | Instável | Onde todas as "tasks" se encontram. |
| **`task/*`** | **Funcionalidade** | Experimental | Onde você cria e quebra coisas sem medo. |

---

## 🛠️ 2. Ciclo de Vida de uma Melhoria

Sempre que decidir criar uma funcionalidade nova ou fazer uma manutenção:

### Passo 1: Partir da última versão de desenvolvimento
No terminal:
```powershell
git checkout develop
git pull origin develop
```

### Passo 2: Criar sua branch de trabalho
Escolha um nome descritivo (ex: `task/whatsapp-reactions`):
```powershell
git checkout -b task/nome-da-sua-melhoria
```

### Passo 3: Codar e Comitar (Work in Progress)
Faça suas alterações e salve o progresso:
```powershell
git add .
git commit -m "feat: descrição curta do que foi feito"
```

### Passo 4: Integrar na `develop` (Finalizou?)
```powershell
git checkout develop
git merge task/nome-da-sua-melhoria
git push origin develop
```

---

## 🚢 3. O Caminho para a Produção (`main`)

Deseja que a melhoria vá para o "mundo real"? Siga a "Cascata de Segurança":

1.  **Develop -> Homolog**:
    ```powershell
    git checkout homolog
    git merge develop
    git push origin homolog
    # TESTE TUDO AQUI! Verfique se o bot não quebrou nada.
    ```

2.  **Homolog -> Main** (O Selo de Aprovação Final):
    ```powershell
    git checkout main
    git merge homolog
    git push origin main
    ```

---

## 🛡️ 4. Regras de Ouro (Proteção Anti-Quebra)

1.  **PROIBIDO** comitar diretamente na `main`. A `main` só recebe merges da `homolog`.
2.  **PROIBIDO** comitar diretamente na `homolog`. A `homolog` só recebe merges da `develop`.
3.  **Use Branches de Tarefa**: Nunca trabalhe na `develop`. Crie sempre uma branch separada. Se algo der errado, você pode simplesmente apagar a branch da tarefa e a `develop` continuará limpa.
4.  **Sempre Rode o Bot na `main`**: Para o uso diário, garanta que seu terminal principal esteja na branch `main`. Quando for programar, abra outro terminal ou mude de branch conforme os passos acima.

---

## 🧹 5. Limpando a Casa
Após o merge final, você pode apagar a branch da tarefa para não poluir o repositório:
```powershell
git branch -d task/nome-da-sua-melhoria
git push origin --delete task/nome-da-sua-melhoria
```

---

*Seguindo este guia, a Dri estará sempre segura e você terá total liberdade para inovar!* 🐾🚀✨
