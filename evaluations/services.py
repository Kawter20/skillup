from django.db.models import Max

from certificats.services import devoirs_publies, examen_final, quiz_de_module

from .models import Remise, ResultatQuiz


def evaluations_formation(inscription):
    """Quiz, examen et devoirs d'une formation avec l'état de l'apprenant (page de suivi)."""
    a, f = inscription.apprenant, inscription.formation
    meilleurs = dict(ResultatQuiz.objects.filter(apprenant=a, quiz__formation=f).values_list("quiz_id").annotate(m=Max("note")))
    reussis = set(ResultatQuiz.objects.filter(apprenant=a, quiz__formation=f, reussi=True).values_list("quiz_id", flat=True))
    quiz = [{"quiz": q, "note": meilleurs.get(q.id), "reussi": q.id in reussis} for q in quiz_de_module(f).select_related("module")]
    examen = examen_final(f)
    remises = {r.devoir_id: r for r in Remise.objects.filter(apprenant=a, devoir__module__formation=f)}
    devoirs = [{"devoir": d, "remise": remises.get(d.id)} for d in devoirs_publies(f).select_related("module")]
    return {
        "quiz": quiz,
        "examen": ({"quiz": examen, "note": meilleurs.get(examen.id), "reussi": examen.id in reussis,
                    "disponible": inscription.progression >= 100} if examen else None),
        "devoirs": devoirs,
    }
