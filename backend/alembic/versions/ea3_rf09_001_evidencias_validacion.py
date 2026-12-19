
"""EA3 RF09 - Registro de evidencias de validacion."""

from alembic import op
import sqlalchemy as sa


revision = "ea3_rf09_001"
down_revision = "80d612d7d8a5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "evidencias_validacion",
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
        ),
        sa.Column(
            "intento_id",
            sa.Integer(),
            sa.ForeignKey("intentos_pago.id"),
            nullable=False,
        ),
        sa.Column(
            "escenario",
            sa.String(length=100),
            nullable=False,
        ),
        sa.Column(
            "resultado",
            sa.String(length=100),
            nullable=False,
        ),
        sa.Column(
            "origen",
            sa.String(length=20),
            nullable=False,
        ),
        sa.Column(
            "observaciones",
            sa.String(length=1000),
            nullable=True,
        ),
        sa.Column(
            "referencia_evidencia",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "fecha_creacion",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "origen IN ('UAT', 'SIMULADO')",
            name="ck_evidencia_origen",
        ),
    )

    op.create_index(
        "ix_evidencias_validacion_intento_id",
        "evidencias_validacion",
        ["intento_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_evidencias_validacion_intento_id",
        table_name="evidencias_validacion",
    )

    op.drop_table("evidencias_validacion")
