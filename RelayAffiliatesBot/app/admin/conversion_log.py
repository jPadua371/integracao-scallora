from __future__ import annotations


def conversion_status_display(status: str) -> tuple[str, str]:
    """Mapeia estados persistidos para rótulos claros na aba de conversões.

    TAG_APPLIED é deliberadamente separado: inserir uma tag Amazon não prova
    que o marketplace atribuiu o clique/venda à conta do operador.
    """
    raw = str(status or "").upper()
    if raw == "TAG_APPLIED":
        return "TAG APLICADA — VALIDAR", "pending"
    if raw in {"CONVERTED", "SUCCESS", "GENERATED", "REFERENCE_MATCH"}:
        label = "CONVERTIDO — REFERÊNCIA" if raw == "REFERENCE_MATCH" else "CONVERTIDO"
        return label, "success"
    if raw in {"CONVERSION_DISABLED", "NOT_CONFIGURED"}:
        return "NÃO TENTADO", "pending"
    return "NÃO CONVERTIDO", "failed"
