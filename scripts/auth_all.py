import os
import sys
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import config

# Escopos combinados importados do config central
SCOPES = config.GOOGLE_API_SCOPES

def main():
    creds = None
    token_path = os.path.join(config.BASE_DIR, 'token.json')
    creds_path = os.path.join(config.BASE_DIR, 'google_drive_oauth.json')

    if not os.path.exists(creds_path):
        print(f"ERRO: Arquivo não encontrado: {creds_path}")
        print(
            "Por favor, baixe o arquivo de credenciais OAuth no Google Cloud Console "
            "e salve-o como 'google_drive_oauth.json' na raiz do projeto."
        )
        return

    flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
    creds = flow.run_local_server(port=0)

    with open(token_path, 'w') as token:
        token.write(creds.to_json())
    
    print("\n✅ Sucesso! O arquivo 'token.json' foi atualizado com todos os acessos (Gmail, Drive, Agenda, Tarefas e Contatos).")
    print("Agora você pode reiniciar a Dri.")

if __name__ == '__main__':
    main()
