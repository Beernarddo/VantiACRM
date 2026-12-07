"""Listas do relacionamento e do pós-venda (as mesmas do Nexo / CRM de origem)."""
from __future__ import annotations

TIPOS = ["WhatsApp", "E-mail", "Telefone", "Reunião pessoal"]
MOTIVOS = [
    "1-Oferta de Ampliação (Up-selling)", "2-Oferta de Mix de Produtos (Cross-selling)", "3-Renegociação",
    "4-Renovação", "5-Sem novas demandas nos próximos 6 meses", "6-Relacionamento/Rotina",
    "7-Concorrência", "8-Estrutura do cliente",
]
FAROIS = ["Verde", "Amarelo", "Vermelho"]
# Periodicidade de contato -> dias. Passou disso sem contato = fora da periodicidade.
PERIODICIDADES: dict[str, int] = {"Diária": 1, "Semanal": 7, "Quinzenal": 15, "Mensal": 30, "Trimestral": 90}


def todas() -> dict:
    return {"tipos": TIPOS, "motivos": MOTIVOS, "farois": FAROIS, "periodicidades": list(PERIODICIDADES)}
