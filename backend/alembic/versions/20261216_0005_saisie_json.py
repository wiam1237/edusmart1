"""Saisie des prédictions en JSON.

Révision : 0005
Précédente : 0004
Créée le : 2026-12-16

- predictions.saisie : tous les champs du formulaire, en JSON. Remplace les six colonnes
  liées à l'ancien modèle. Les anciennes prédictions sont gardées : leurs valeurs sont
  copiées dans ``saisie``.
- predictions.recommandations : remis à NULL pour ces anciennes prédictions, dont les conseils
  annonçaient des gains calculés par l'ancien modèle.

Retour arrière : les six colonnes sont recréées, à 0 quand la saisie n'a pas la valeur.
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ANCIENNES = (
    "study_hours_per_day", "focus_score", "sleep_hours", "phone_usage_hours", "stress_level", "attendance_percentage",
)


def upgrade() -> None:
    connexion = op.get_bind()
    with op.batch_alter_table("predictions") as batch:
        batch.add_column(sa.Column("saisie", sa.JSON(), nullable=True))
    colonnes = ", ".join(ANCIENNES)
    for ligne in connexion.execute(sa.text(f"SELECT id, {colonnes} FROM predictions")).mappings().all():
        saisie = json.dumps({c: float(ligne[c]) for c in ANCIENNES})
        connexion.execute(
            sa.text("UPDATE predictions SET saisie = :saisie, recommandations = NULL WHERE id = :id"),
            {"saisie": saisie, "id": ligne["id"]},
        )
    with op.batch_alter_table("predictions") as batch:
        batch.alter_column("saisie", existing_type=sa.JSON(), nullable=False)
        for colonne in ANCIENNES:
            batch.drop_column(colonne)


def downgrade() -> None:
    connexion = op.get_bind()
    with op.batch_alter_table("predictions") as batch:
        for colonne in ANCIENNES:
            batch.add_column(sa.Column(colonne, sa.Float(), nullable=False, server_default="0"))
    for identifiant, saisie in connexion.execute(sa.text("SELECT id, saisie FROM predictions")).all():
        valeurs = json.loads(saisie) if isinstance(saisie, str) else saisie
        affectations = ", ".join(f"{c} = :{c}" for c in ANCIENNES)
        connexion.execute(
            sa.text(f"UPDATE predictions SET {affectations}, recommandations = NULL WHERE id = :id"),
            {**{c: float(valeurs.get(c, 0)) for c in ANCIENNES}, "id": identifiant},
        )
    with op.batch_alter_table("predictions") as batch:
        for colonne in ANCIENNES:
            batch.alter_column(colonne, existing_type=sa.Float(), server_default=None)
        batch.drop_column("saisie")
