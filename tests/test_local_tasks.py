import sys
import os

# Adiciona o diretório raiz ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.tools.tasks.manager import create_task, list_tasks, update_task, delete_task
from database.tasks_db import init_db

def test_tasks():
    print("Iniciando testes de tarefas locais...")
    init_db()

    user_a = "user_a"
    user_b = "user_b"

    # 1. Criar tarefas
    t1 = create_task(user_a, "Tarefa 1 do Usuário A")
    t2 = create_task(user_a, "Tarefa 2 do Usuário A")
    t3 = create_task(user_b, "Tarefa do Usuário B")

    print(f"Tarefas criadas: {t1['id']}, {t2['id']}, {t3['id']}")

    # 2. Listar tarefas (Isolamento)
    list_a = list_tasks(user_a)
    print(f"Usuário A tem {len(list_a)} tarefas (esperado 2)")
    assert len(list_a) == 2

    list_b = list_tasks(user_b)
    print(f"Usuário B tem {len(list_b)} tarefas (esperado 1)")
    assert len(list_b) == 1

    # 3. Atualizar tarefa
    update_res = update_task(user_a, t1['id'], status="completed")
    print(f"Atualização tarefa {t1['id']}: {update_res['status']}")
    assert update_res['status'] == "success"

    # 4. Verificar atualização e filtro
    list_a_done = list_tasks(user_a, status="completed")
    print(f"Usuário A tem {len(list_a_done)} tarefas concluídas (esperado 1)")
    assert len(list_a_done) == 1

    # 5. Tentar atualizar tarefa de outro usuário (Segurança)
    update_fail = update_task(user_b, t1['id'], status="cancelled")
    print(f"Atualização cruzada falhou como esperado: {update_fail['status'] == 'error'}")
    assert update_fail['status'] == "error"

    # 6. Deletar tarefa
    delete_res = delete_task(user_a, t2['id'])
    print(f"Remoção tarefa {t2['id']}: {delete_res['status']}")
    assert delete_res['status'] == "success"

    list_a_final = list_tasks(user_a)
    print(f"Usuário A tem {len(list_a_final)} tarefas no final (esperado 1)")
    assert len(list_a_final) == 1

    print("Todos os testes passaram! ✅")

if __name__ == "__main__":
    try:
        test_tasks()
    except Exception as e:
        print(f"Erro nos testes: {e}")
        sys.exit(1)
