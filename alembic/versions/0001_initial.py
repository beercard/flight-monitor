"""Esquema inicial: flights, daily_best, alerts, settings.

Revision ID: 0001
Revises:
Create Date: 2026-07-14

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "flights",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("search_date", sa.Date(), nullable=False),
        sa.Column("origin", sa.String(length=3), nullable=False),
        sa.Column("destination", sa.String(length=3), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("return_date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("airline", sa.String(length=120), nullable=False),
        sa.Column("stops", sa.Integer(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("baggage", sa.String(length=120), nullable=False),
        sa.Column("baggage_kg", sa.Integer(), nullable=False),
        sa.Column("max_layover_minutes", sa.Integer(), nullable=False),
        sa.Column("booking_url", sa.Text(), nullable=False),
        sa.Column("fare_class", sa.String(length=50), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_flights_combination",
        "flights",
        ["origin", "destination", "departure_date", "return_date"],
    )
    op.create_index("ix_flights_search_date", "flights", ["search_date"])
    op.create_index("ix_flights_provider", "flights", ["provider"])
    op.create_index("ix_flights_price", "flights", ["price"])

    op.create_table(
        "daily_best",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("flight_id", sa.Integer(), nullable=False),
        sa.Column("origin", sa.String(length=3), nullable=False),
        sa.Column("destination", sa.String(length=3), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("return_date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("score", sa.Numeric(5, 2), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["flight_id"], ["flights.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_daily_best_date", "daily_best", ["date"])
    op.create_index("ix_daily_best_rank", "daily_best", ["date", "rank"])

    alert_type = sa.Enum(
        "price_drop", "new_historical_min", "error_fare", name="alert_type"
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("type", alert_type, nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("flight_id", sa.Integer(), nullable=True),
        sa.Column("origin", sa.String(length=3), nullable=False),
        sa.Column("destination", sa.String(length=3), nullable=False),
        sa.Column("departure_date", sa.Date(), nullable=False),
        sa.Column("return_date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("previous_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("notified", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["flight_id"], ["flights.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alerts_created_at", "alerts", ["created_at"])

    op.create_table(
        "settings",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("settings")
    op.drop_index("ix_alerts_created_at", table_name="alerts")
    op.drop_table("alerts")
    sa.Enum(name="alert_type").drop(op.get_bind(), checkfirst=True)
    op.drop_index("ix_daily_best_rank", table_name="daily_best")
    op.drop_index("ix_daily_best_date", table_name="daily_best")
    op.drop_table("daily_best")
    op.drop_index("ix_flights_price", table_name="flights")
    op.drop_index("ix_flights_provider", table_name="flights")
    op.drop_index("ix_flights_search_date", table_name="flights")
    op.drop_index("ix_flights_combination", table_name="flights")
    op.drop_table("flights")
