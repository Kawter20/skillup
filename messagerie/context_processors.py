def compteurs(request):
    """Compteurs affichés dans la barre de navigation (cloche et messages)."""
    utilisateur = getattr(request, "user", None)
    if not utilisateur or not utilisateur.is_authenticated:
        return {}
    return {
        "nb_notifications": utilisateur.notifications.filter(lue=False).count(),
        "nb_messages": utilisateur.messages_recus.filter(lu=False).count(),
    }
