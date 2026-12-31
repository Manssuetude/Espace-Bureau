"""Registre des tâches quotidiennes : importer ici le `tasks.py` de chaque module (COM-015).

L'ordre de passage vient de l'`order` donné à chaque tâche, pas de l'ordre des imports.
"""

from app.modules.integration import tasks as integration_tasks  # noqa: F401
from app.modules.seances import tasks as seances_tasks  # noqa: F401
from app.modules.socle import tasks as socle_tasks  # noqa: F401
