import re

def extract_clauses(text):
    """
    Extrai cláusulas comuns que requerem atenção.
    """
    patterns = {
        "multas": r"(?i)(multa|penalidade|indenização).{0,200}",
        "renovacao": r"(?i)(renovação automática|prorrogação|vigência).{0,200}",
        "dados_pessoais": r"(?i)(dados pessoais|privacidade|lgpd|coleta de dados).{0,200}",
        "rescisao": r"(?i)(rescisão|distrato|cancelamento).{0,200}"
    }
    
    findings = {}
    for key, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if matches:
            findings[key] = [m.strip() for m in matches[:3]] # Pega as 3 primeiras ocorrências
            
    return findings

if __name__ == "__main__":
    # Exemplo passivo para uso via terminal ou importação
    pass
