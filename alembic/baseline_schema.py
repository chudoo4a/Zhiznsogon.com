"""Frozen baseline schema snapshot (do not edit alongside ORM models).

Captured from ORM models at the 0001 baseline; later revisions evolve it.
"""
from __future__ import annotations

import sqlalchemy as sa

metadata = sa.MetaData()

users = sa.Table(
    'users', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('email', sa.String(), nullable=False),
    sa.Column('username', sa.String(), nullable=False),
    sa.Column('password_hash', sa.String(), nullable=False),
    sa.Column('display_name', sa.String(), nullable=False),
    sa.Column('avatar_path', sa.String(), nullable=True),
    sa.Column('home_lat', sa.Float(), nullable=True),
    sa.Column('home_lng', sa.Float(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_users_email', users.c.email, unique=True)
sa.Index('ix_users_username', users.c.username, unique=True)

trips = sa.Table(
    'trips', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('route_json', sa.Text(), nullable=False),
    sa.Column('route_format', sa.String(), nullable=False),
    sa.Column('cover_media_id', sa.String(), nullable=True),
    sa.Column('wall_size', sa.String(), nullable=True),
    sa.Column('wall_opacity', sa.Float(), nullable=True),
    sa.Column('wall_order', sa.Float(), nullable=True),
    sa.Column('wall_w', sa.Float(), nullable=True),
    sa.Column('wall_h', sa.Float(), nullable=True),
    sa.Column('wall_x', sa.Float(), nullable=True),
    sa.Column('wall_y', sa.Float(), nullable=True),
    sa.Column('wall_bg', sa.String(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_trips_user_id', trips.c.user_id)

media = sa.Table(
    'media', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), nullable=True),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
    sa.Column('file_path', sa.String(), nullable=False),
    sa.Column('file_name', sa.String(), nullable=False),
    sa.Column('media_type', sa.String(), nullable=False),
    sa.Column('metadata_json', sa.Text(), nullable=False),
    sa.Column('taken_at', sa.DateTime(), nullable=False),
    sa.Column('coordinate_lat', sa.Float(), nullable=True),
    sa.Column('coordinate_lng', sa.Float(), nullable=True),
    sa.Column('altitude', sa.Float(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_media_trip_id', media.c.trip_id)
sa.Index('ix_media_user_id', media.c.user_id)

trip_chat_messages = sa.Table(
    'trip_chat_messages', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), nullable=False),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_trip_chat_messages_trip_id', trip_chat_messages.c.trip_id)
sa.Index('ix_trip_chat_messages_user_id', trip_chat_messages.c.user_id)

trip_wall_items = sa.Table(
    'trip_wall_items', metadata,
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), primary_key=True, nullable=False),
    sa.Column('cover_media_id', sa.String(), nullable=True),
    sa.Column('wall_size', sa.String(), nullable=True),
    sa.Column('wall_opacity', sa.Float(), nullable=True),
    sa.Column('wall_order', sa.Float(), nullable=True),
    sa.Column('wall_w', sa.Float(), nullable=True),
    sa.Column('wall_h', sa.Float(), nullable=True),
    sa.Column('wall_x', sa.Float(), nullable=True),
    sa.Column('wall_y', sa.Float(), nullable=True),
    sa.Column('wall_bg', sa.String(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
)

trip_events = sa.Table(
    'trip_events', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), nullable=False),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
    sa.Column('event_type', sa.String(), nullable=False),
    sa.Column('trip_name', sa.String(), nullable=False),
    sa.Column('message', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_trip_events_trip_id', trip_events.c.trip_id)
sa.Index('ix_trip_events_user_id', trip_events.c.user_id)

general_chat_messages = sa.Table(
    'general_chat_messages', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_general_chat_messages_user_id', general_chat_messages.c.user_id)

trip_ratings = sa.Table(
    'trip_ratings', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), nullable=False),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
    sa.Column('rating', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_trip_ratings_trip_id', trip_ratings.c.trip_id)
sa.Index('ix_trip_ratings_user_id', trip_ratings.c.user_id)
sa.Index('ix_trip_ratings_user_trip', trip_ratings.c.user_id, trip_ratings.c.trip_id, unique=True)

trip_expense_participants = sa.Table(
    'trip_expense_participants', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), nullable=False),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('user_id', sa.String(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_trip_expense_participants_trip_id', trip_expense_participants.c.trip_id)
sa.Index('ix_trip_expense_participants_user_id', trip_expense_participants.c.user_id)

trip_expenses = sa.Table(
    'trip_expenses', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('trip_id', sa.String(), sa.ForeignKey('trips.id', ondelete='CASCADE'), nullable=False),
    sa.Column('title', sa.String(), nullable=False),
    sa.Column('amount', sa.Float(), nullable=False),
    sa.Column('currency', sa.String(), nullable=False),
    sa.Column('paid_by_participant_id', sa.String(), sa.ForeignKey('trip_expense_participants.id', ondelete='SET NULL'), nullable=True),
    sa.Column('created_by', sa.String(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
)
sa.Index('ix_trip_expenses_paid_by_participant_id', trip_expenses.c.paid_by_participant_id)
sa.Index('ix_trip_expenses_trip_id', trip_expenses.c.trip_id)

trip_expense_shares = sa.Table(
    'trip_expense_shares', metadata,
    sa.Column('id', sa.String(), primary_key=True, nullable=False),
    sa.Column('expense_id', sa.String(), sa.ForeignKey('trip_expenses.id', ondelete='CASCADE'), nullable=False),
    sa.Column('participant_id', sa.String(), sa.ForeignKey('trip_expense_participants.id', ondelete='CASCADE'), nullable=False),
    sa.Column('share_amount', sa.Float(), nullable=False),
)
sa.Index('ix_trip_expense_shares_expense_id', trip_expense_shares.c.expense_id)
sa.Index('ix_trip_expense_shares_participant_id', trip_expense_shares.c.participant_id)

