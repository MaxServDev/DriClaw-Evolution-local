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
    token_path = 'token.json'
    creds_path = 'google_drive_oauth.json' # O arquivo com o Client Secret do Google

    if not os.path.exists(creds_path):
        print(f"ERRO: Arquivo '{creds_path}' não encontrado!")
        print("Por favor, garanta que o arquivo JSON de credenciais do Google Cloud está na raiz do projeto como 'credentials.json'.")
        return

    flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
    creds = flow.run_local_server(port=0)

    with open(token_path, 'w') as token:
        token.write(creds.to_json())
    
    print("\n✅ Sucesso! O arquivo 'token.json' foi atualizado com todos os acessos (Gmail, Drive, Agenda, Tarefas e Contatos).")
    print("Agora você pode reiniciar a Dri.")

if __name__ == '__main__':
    main()
