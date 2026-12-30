"""Journaux de l'application : jamais de paramètres d'URL (texte cherché, EB-014).

uvicorn écrit l'adresse complète de chaque requête, paramètres compris. Une recherche de membre
y laisserait un nom : la partie après « ? » est retirée avant l'écriture.
"""

import logging


class HideQueryString(logging.Filter):
    """Retire `?…` de l'adresse dans les lignes du journal `uvicorn.access`."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Arguments d'uvicorn : (client, méthode, adresse complète, version HTTP, statut).
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, path, version, status = record.args
            record.args = (client, method, str(path).split("?", 1)[0], version, status)
        return True


def hide_query_strings() -> None:
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(existing, HideQueryString) for existing in access_logger.filters):
        access_logger.addFilter(HideQueryString())
