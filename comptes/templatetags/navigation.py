from django import template

register = template.Library()


@register.filter
def actif(nom_vue, prefixes):
    """Vrai si le nom de la vue courante (ex. « cours:suivi ») commence par l'un des préfixes (séparés par des virgules)."""
    return any((nom_vue or "").startswith(p.strip()) for p in prefixes.split(","))
