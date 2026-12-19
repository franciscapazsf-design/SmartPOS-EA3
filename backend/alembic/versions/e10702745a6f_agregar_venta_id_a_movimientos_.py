
"""agregar venta_id a movimientos inventario

Revision ID: e10702745a6f
Revises: e3945ebd6657
Create Date: 2026-10-24 01:55:09.112130
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Identificadores de la migracion.
revision: str = "e10702745a6f"

down_revision: Union[str, Sequence[str], None] = (
    "e3945ebd6657"
)

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Agregar relacion entre movimientos y ventas."""

    op.add_column(
        "movimientos_inventario",
        sa.Column(
            "venta_id",
            sa.Integer(),
            nullable=True
        )
    )

    op.create_index(
        "ix_movimientos_inventario_venta_id",
        "movimientos_inventario",
        ["venta_id"],
        unique=False
    )

    op.create_foreign_key(
        "fk_movimientos_inventario_venta_id",
        "movimientos_inventario",
        "ventas",
        ["venta_id"],
        ["id"]
    )


def downgrade() -> None:
    """Revertir la relacion entre movimientos y ventas."""

    op.drop_constraint(
        "fk_movimientos_inventario_venta_id",
        "movimientos_inventario",
        type_="foreignkey"
    )

    op.drop_index(
        "ix_movimientos_inventario_venta_id",
        table_name="movimientos_inventario"
    )

    op.drop_column(
        "movimientos_inventario",
        "venta_id"
    )
