"""Libellés du journal : Awards (EB-036). Jamais les votes ni les nominations, qui ne sont pas journalisés."""

from collections.abc import Mapping

from app.modules.socle.journal_types import HIDDEN, Field, Table

AWARDS_TABLES: Mapping[str, Table] = {
    "public.award_settings": Table(
        "seances",
        "Calendrier des Awards",
        {
            "edition_year": Field("Année"),
            "teasing_start_at": Field("Début de l'annonce", "moment"),
            "nomination_start_at": Field("Début des nominations", "moment"),
            "nomination_end_at": Field("Fin des nominations", "moment"),
            "vote_start_at": Field("Début du vote", "moment"),
            "vote_end_at": Field("Fin du vote", "moment"),
            "email_mode": Field(
                "Mails aux membres", "choice", {"off": "Désactivés", "test": "En test", "on": "Activés"}
            ),
            "ceremony_session_id": HIDDEN,
            "reminder_sent_at": HIDDEN,
            "teasing_email_sent_at": HIDDEN,
            "nominations_open_email_sent_at": HIDDEN,
            "vote_open_email_sent_at": HIDDEN,
        },
        subject=("edition_year",),
        created="Calendrier des Awards créé",
        updated="Calendrier des Awards modifié",
    ),
    "public.award_categories": Table(
        "seances",
        "Prix des Awards",
        {
            "edition_year": Field("Édition"),
            "name": Field("Nom"),
            "description": Field("Description"),
            "icon": Field("Emoji"),
            "target_type": Field("Pour", "choice", {"member": "Un membre", "commission": "Une commission"}),
            "nominations_open": Field("Nominations ouvertes", "flag"),
            "reveal_at": Field("Dévoilé le", "moment"),
            "results_published_at": Field("Résultats publiés le", "moment"),
            "ceremony_order": Field("Ordre de passage"),
            "order_index": HIDDEN,
        },
        subject=("name",),
        created="Prix créé",
        updated="Prix modifié",
        deleted="Prix supprimé",
        filled={"results_published_at": "Résultats d'un prix publiés"},
    ),
    "public.award_candidates": Table(
        "seances",
        "Finalistes des Awards",
        {
            "nominated_user_id": Field("Membre", "person"),
            "nominated_commission_id": Field("Commission", "commission"),
            "category_id": HIDDEN,
            "nomination_count": HIDDEN,
            "votes": HIDDEN,
        },
        subject=("nominated_user_id", "nominated_commission_id"),
        created="Finaliste ajouté",
        updated="Finaliste modifié",
        deleted="Finaliste retiré",
    ),
    "public.award_winners": Table(
        "seances",
        "Lauréats des Awards",
        {"category_id": HIDDEN, "candidate_id": HIDDEN},
        created="Lauréat enregistré",
        updated="Lauréat changé",
        deleted="Lauréat retiré",
    ),
    "public.user_award_wins": Table(
        "seances",
        "Palmarès des Awards",
        {
            "award_name": Field("Prix"),
            "award_icon": HIDDEN,
            "year": Field("Année"),
            "user_id": Field("Membre", "person"),
            "commission_id": Field("Commission", "commission"),
            "is_co_winner": Field("À égalité", "flag"),
            "awarded_at": Field("Remis le", "moment"),
        },
        subject=("award_name", "year"),
        created="Prix remis",
        updated="Prix remis modifié",
        deleted="Prix remis supprimé",
    ),
}
