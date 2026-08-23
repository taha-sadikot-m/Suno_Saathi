"""add users.disabled_at

Revision ID: 1b8c4e7a91d2
Revises: 04e678e59413
Create Date: 2026-08-23 16:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "1b8c4e7a91d2"
down_revision = "04e678e59413"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade():
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("disabled_at")
