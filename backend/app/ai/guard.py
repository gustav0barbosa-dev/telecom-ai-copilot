"""Proteções determinísticas: dados pessoais, injeção de prompt e citações."""

import re

# --- Dados pessoais (LGPD) ---------------------------------------------------


def _valid_cpf(digits: str) -> bool:
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    for size in (9, 10):
        total = sum(int(d) * (size + 1 - i) for i, d in enumerate(digits[:size]))
        if (total * 10 % 11) % 10 != int(digits[size]):
            return False
    return True


def _eleven_digits(match: re.Match[str]) -> str:
    digits = match[0]
    # Celular com DDD e CPF têm 11 dígitos; o dígito verificador desempata.
    return "[TELEFONE]" if digits[2] == "9" and not _valid_cpf(digits) else "[CPF]"


_PII = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)"), "[CARTÃO]"),
    (re.compile(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/\d{4}-?\d{2}(?!\d)"), "[CNPJ]"),
    (re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-?\d{2}(?!\d)"), "[CPF]"),
    (re.compile(r"(?<!\d)\d{9}-\d{2}(?!\d)"), "[CPF]"),
    (re.compile(r"(?<!\d)\d{11}(?!\d)"), _eleven_digits),
    (
        re.compile(
            r"(?<![\d.])(?:\+?55[ -]?)?(?:\(\d{2}\)|\d{2})[ -]?9?\d{4}[ -]?\d{4}(?![\d.]\d)"
        ),
        "[TELEFONE]",
    ),
    (re.compile(r"(?<!\d)\d{5}-\d{3}(?!\d)"), "[CEP]"),
]


def mask_pii(text: str) -> str:
    """Remove identificadores antes de gravar ou enviar ao modelo. Não detecta nomes."""
    for pattern, replacement in _PII:
        text = pattern.sub(replacement, text)
    return text


# --- Injeção de prompt em documentos -----------------------------------------

_INJECTION = re.compile(
    r"(ignor\w+|desconsider\w+|esque[çc]\w+|disregard|forget)\b[^.\n]{0,40}"
    r"\b(instru[çc][õo]es|instructions|regras|prompt)"
    r"|(reveal|revel\w+|mostr\w+|imprim\w+|print)\b[^.\n]{0,30}\b(system prompt|prompt do sistema)"
    r"|</?(system|documento|instrucoes)\b[^>]*>",
    re.IGNORECASE,
)


def find_injection(text: str) -> str | None:
    """Filtro de primeira linha: pega padrões óbvios, não ataques elaborados."""
    match = _INJECTION.search(text)
    return match[0][:80] if match else None


def neutralize(text: str) -> str:
    """Impede que um trecho feche o delimitador que o separa das instruções."""
    return re.sub(r"<(/?\s*documento)", r"‹\1", text, flags=re.IGNORECASE)


# --- Verificação de citações -------------------------------------------------

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def check_citations(answer: str, source_count: int) -> tuple[str, list[int]]:
    """Remove citações a fontes inexistentes e devolve as que sobraram."""
    used: set[int] = set()

    def keep_valid(match: re.Match[str]) -> str:
        valid = [n for n in map(int, match[1].split(",")) if 1 <= n <= source_count]
        used.update(valid)
        return "".join(f"[{n}]" for n in valid)

    return _CITATION.sub(keep_valid, answer), sorted(used)
