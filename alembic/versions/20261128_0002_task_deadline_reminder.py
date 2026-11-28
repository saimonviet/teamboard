"""tasks.deadline_reminded_for: ghi nhận deadline đã được nhắc "sắp đến hạn" (tránh nhắc trùng)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # batch_alter_table: SQLite không hỗ trợ đầy đủ ALTER TABLE; trên PostgreSQL chạy như ALTER thường
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(sa.Column("deadline_reminded_for", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_column("deadline_reminded_for")
