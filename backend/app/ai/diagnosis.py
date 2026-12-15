"""Extrai fatos do relato e decide o que ainda falta perguntar.

São regras, não IA generativa: o comportamento é previsível, testável e gratuito.
"""

import re
from dataclasses import dataclass, field

OUT_OF_SCOPE = "fora_do_escopo"

CATEGORIES = {
    "lentidao": "Lentidão na internet",
    "sem_conexao": "Sem conexão",
    "quedas": "Quedas e instabilidade",
    "wifi": "Cobertura Wi-Fi",
    "sinal_movel": "Sinal e dados móveis",
    "equipamento": "Configuração de equipamento",
    "planos_fatura": "Planos e fatura",
    OUT_OF_SCOPE: "Fora do escopo",
}

# (fato, rótulo, [(padrão, valor; None = usa o texto encontrado)])
_FACTS = [
    (
        "periodo",
        "Período",
        [
            (r"\b(à|a|de|toda) noite\b|\bnoturno\b", "noite"),
            (r"\b(de|pela) manhã\b", "manhã"),
            (r"\b(à|a|de|pela) tarde\b", "tarde"),
            (r"\bmadrugada\b", "madrugada"),
            (r"\bo dia (todo|inteiro)\b|\b(o tempo todo|sempre)\b", "o tempo todo"),
        ],
    ),
    (
        "dispositivos",
        "Dispositivos afetados",
        [
            (r"\btodos os (dispositivos|aparelhos|celulares|equipamentos)\b|\bem tudo\b", "todos"),
            (
                r"\b(só|somente|apenas) (no|na|em um|em uma|o|a) "
                r"(celular|notebook|computador|tv|televisão|tablet|video ?game|aparelho)\b",
                None,
            ),
        ],
    ),
    (
        "meio",
        "Cabo ou Wi-Fi",
        [
            (
                r"\b(no|via|pelo|com) cabo\b.{0,40}\b(normal|bem|boa|bom|rápid[ao])\b",
                "normal no cabo, ruim no Wi-Fi",
            ),
            (r"\b(no|via|pelo|com) cabo\b", "testado com cabo"),
        ],
    ),
    (
        "reinicio",
        "Reinício do equipamento",
        [
            (r"\b(não|nao|ainda não) (reinici|desligu)\w*", "ainda não reiniciado"),
            (r"\breinici(ei|ou|amos|ado)\b|\bdesligu?(ei|ou) e (liguei|ligou)\b", "já reiniciado"),
        ],
    ),
    (
        "luzes",
        "Luzes do equipamento",
        [
            (
                r"\b(luz|luzes|led|los|pon)\b.{0,30}?\b(vermelh\w+|apagad\w+|piscando|acesa\w*|verdes?)\b",
                None,
            ),
        ],
    ),
    ("velocidade", "Velocidade medida", [(r"\b\d+([.,]\d+)? ?(mega|megas|mbps|mb|kbps)\b", None)]),
    (
        "local",
        "Local",
        [
            (
                r"\b(em casa|na rua|no trabalho|no quarto|na sala|na cozinha|no quintal|"
                r"no andar de (cima|baixo)|em (qualquer|todo) lugar)\b",
                None,
            ),
        ],
    ),
    (
        "inicio",
        "Início do problema",
        [
            (
                r"\bdesde (ontem|hoje|segunda|terça|quarta|quinta|sexta|sábado|domingo|[^\s,.]+ "
                r"(passad\w+|feira))\b|\bh[áa] \w+ (dias?|semanas?|mês|meses|horas?)\b",
                None,
            ),
        ],
    ),
]

_QUESTIONS = {
    "dispositivos": "Acontece em todos os dispositivos ou só em um?",
    "meio": "Ligando um computador por cabo no roteador, o problema continua?",
    "reinicio": "O equipamento já foi desligado da tomada por 30 segundos e religado?",
    "luzes": "Quais luzes do equipamento estão acesas, e em que cor?",
    "velocidade": "Qual velocidade aparece no teste, e qual é a contratada?",
    "periodo": "Acontece o tempo todo ou em um horário específico?",
    "local": "Em quais lugares o problema acontece?",
    "inicio": "Quando começou?",
}

_NEEDED = {
    "lentidao": ["meio", "dispositivos", "velocidade", "periodo", "reinicio"],
    "sem_conexao": ["luzes", "dispositivos", "reinicio", "inicio"],
    "quedas": ["luzes", "meio", "periodo", "inicio"],
    "wifi": ["local", "meio", "dispositivos"],
    "sinal_movel": ["local", "inicio", "reinicio"],
}

_HYPOTHESES = {
    "lentidao": ["Limitação ou interferência no Wi-Fi", "Muitos dispositivos usando a banda"],
    "sem_conexao": ["Interrupção na região", "Falha no cabo de fibra ou no equipamento"],
    "quedas": ["Mau contato em cabo ou conector", "Superaquecimento ou falha do equipamento"],
    "wifi": ["Distância ou obstáculos até o roteador", "Canal congestionado por redes vizinhas"],
    "sinal_movel": ["Cobertura fraca no local", "Configuração do aparelho ou do chip"],
}


@dataclass
class Diagnosis:
    category: str
    facts: dict[str, str] = field(default_factory=dict)
    hypotheses: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)


def extract_facts(text: str) -> dict[str, str]:
    facts = {}
    for key, _, patterns in _FACTS:
        for pattern, value in patterns:
            if match := re.search(pattern, text, re.IGNORECASE):
                facts[key] = value or match[0].lower()
                break
    return facts


def answers_question(category: str, text: str) -> bool:
    """Mensagem curta que traz um fato que a categoria precisava saber."""
    return len(text.split()) <= 8 and any(
        k in _NEEDED.get(category, []) for k in extract_facts(text)
    )


def diagnose(category: str, text: str) -> Diagnosis:
    facts = extract_facts(text)
    hypotheses = list(_HYPOTHESES.get(category, []))
    if category == "lentidao" and facts.get("periodo") == "noite":
        hypotheses.insert(0, "Congestionamento no horário de pico")
    if category in ("sem_conexao", "quedas") and "vermelh" in facts.get("luzes", ""):
        hypotheses.insert(0, "Perda de sinal óptico (luz vermelha)")
    if "normal no cabo" in facts.get("meio", ""):
        hypotheses = ["Problema restrito ao Wi-Fi, não à conexão contratada"]
    labels = {key: label for key, label, _ in _FACTS}
    return Diagnosis(
        category=category,
        facts={labels[k]: v for k, v in facts.items()},
        hypotheses=hypotheses[:3],
        questions=[_QUESTIONS[k] for k in _NEEDED.get(category, []) if k not in facts][:3],
    )
