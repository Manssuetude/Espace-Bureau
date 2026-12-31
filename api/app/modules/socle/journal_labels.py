"""Libellés du journal d'audit (EB-012) : modules, tables, champs et valeurs.

Liste blanche : seul un champ décrit ici, et qui n'est pas `masked`, montre sa valeur. Tout le reste
(champ oublié, nouvelle colonne) est masqué par l'API. Une table tracée sans libellé fait échouer
tests/test_journal_db.py. Un fichier par groupe de modules : journal_labels_*.py.
"""

from collections.abc import Mapping

from app.modules.socle.journal_labels_autres import OTHER_TABLES
from app.modules.socle.journal_labels_awards import AWARDS_TABLES
from app.modules.socle.journal_labels_roles import ROLES_TABLES
from app.modules.socle.journal_labels_seances import SEANCES_TABLES
from app.modules.socle.journal_types import COMMON_FIELDS, Field, Table, masked

TABLES: Mapping[str, Table] = {**ROLES_TABLES, **SEANCES_TABLES, **AWARDS_TABLES, **OTHER_TABLES}


def field_of(table: str, name: str) -> Field:
    """Champ inconnu : masqué, avec son nom technique."""
    known = TABLES[table].fields if table in TABLES else {}
    return known.get(name) or COMMON_FIELDS.get(name) or masked(name)


def tables_of(module: str) -> list[str]:
    return [name for name, table in TABLES.items() if table.module == module]
