"""
auth_google.py — DriClaw
Gera um novo token.json via fluxo OAuth2 interativo.
Usa os MESMOS SCOPES definidos em config.py para garantir
que o token tenha todas as permissões necessárias.

Uso:
    python auth_google.py
"""
import os
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

# Importa scopes unificados do config para evitar divergência
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import GOOGLE_API_SCOPES  # noqa: E402


# Caminho do client secret OAuth2 (Desktop App)
CLIENT_SECRET_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "client_secret_972692867603-12u2q3dpg30dqbgjqjtj8e655g9"
    "tlq0f.apps.googleusercontent.com.json",
)

TOKEN_OUTPUT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "token.json",
)


def main():
    if not os.path.exists(CLIENT_SECRET_FILE):
        print(
            f"❌ Arquivo de credenciais não encontrado:\n"
            f"   {CLIENT_SECRET_FILE}\n"
            f"   Baixe-o do Google Cloud Console."
        )
        sys.exit(1)

    print("🔑 Iniciando fluxo OAuth2...")
    print(f"   Client Secret: {os.path.basename(CLIENT_SECRET_FILE)}")
    print(f"   Scopes ({len(GOOGLE_API_SCOPES)}):")
    for scope in GOOGLE_API_SCOPES:
        print(f"     • {scope}")
    print()

    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRET_FILE, GOOGLE_API_SCOPES
    )
    creds = flow.run_local_server(port=0)

    with open(TOKEN_OUTPUT, "w") as token:
        token.write(creds.to_json())

    print(f"\n✅ Novo token.json gerado com sucesso!")
    print(f"   Salvo em: {TOKEN_OUTPUT}")


if __name__ == "__main__":
    main()
