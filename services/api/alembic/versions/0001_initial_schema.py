"""initial schema

PostgreSQL + PostGIS in production (geography columns with GIST indexes);
the same migration runs on SQLite for tests (geography stored as WKT text).

Revision ID: 0001
Revises: 
Create Date: 2026-09-30 16:06:28.366469
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.db.types
from sqlalchemy.dialects import postgresql

revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    is_pg = op.get_bind().dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.create_table('alerts',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('external_id', sa.String(length=200), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('source', sa.String(length=200), nullable=False),
    sa.Column('hazard', sa.String(length=16), nullable=False),
    sa.Column('severity', sa.String(length=16), nullable=False),
    sa.Column('urgency', sa.String(length=16), nullable=False),
    sa.Column('certainty', sa.String(length=16), nullable=False),
    sa.Column('effective_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('expires_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('area_desc', sa.String(length=300), nullable=False),
    sa.Column('polygon', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('geometry', app.db.types.Geo('GEOMETRY'), nullable=True),
    sa.Column('instructions', sa.Text(), nullable=False),
    sa.Column('avoid_roads', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('recommended_shelter_id', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('translations', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('created_by', sa.String(length=64), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('external_id')
    )
    op.create_index(op.f('ix_alerts_created_at'), 'alerts', ['created_at'], unique=False)
    op.create_index(op.f('ix_alerts_severity'), 'alerts', ['severity'], unique=False)
    op.create_index(op.f('ix_alerts_status'), 'alerts', ['status'], unique=False)
    op.create_index(op.f('ix_alerts_updated_at'), 'alerts', ['updated_at'], unique=False)
    op.create_table('audit_logs',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('actor_user_id', sa.String(length=64), nullable=True),
    sa.Column('actor_label', sa.String(length=160), nullable=False),
    sa.Column('action', sa.String(length=64), nullable=False),
    sa.Column('entity_type', sa.String(length=40), nullable=False),
    sa.Column('entity_id', sa.String(length=128), nullable=True),
    sa.Column('details', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('request_id', sa.String(length=64), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_audit_logs_action'), 'audit_logs', ['action'], unique=False)
    op.create_index(op.f('ix_audit_logs_actor_user_id'), 'audit_logs', ['actor_user_id'], unique=False)
    op.create_index(op.f('ix_audit_logs_created_at'), 'audit_logs', ['created_at'], unique=False)
    op.create_index(op.f('ix_audit_logs_entity_id'), 'audit_logs', ['entity_id'], unique=False)
    op.create_table('counters',
    sa.Column('name', sa.String(length=32), nullable=False),
    sa.Column('value', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('name')
    )
    op.create_table('evacuation_routes',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('origin_label', sa.String(length=120), nullable=False),
    sa.Column('origin_lat', sa.Float(), nullable=False),
    sa.Column('origin_lng', sa.Float(), nullable=False),
    sa.Column('shelter_id', sa.String(length=64), nullable=False),
    sa.Column('coordinates', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('geometry', app.db.types.Geo('LINESTRING'), nullable=True),
    sa.Column('distance_m', sa.Float(), nullable=False),
    sa.Column('eta_min', sa.Float(), nullable=False),
    sa.Column('via', sa.String(length=300), nullable=False),
    sa.Column('computed_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('facilities',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('short_name', sa.String(length=80), nullable=True),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('location', app.db.types.Geo('POINT'), nullable=True),
    sa.Column('area', sa.String(length=80), nullable=True),
    sa.Column('beds_available', sa.Integer(), nullable=True),
    sa.Column('trauma', sa.Boolean(), nullable=True),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_facilities_kind'), 'facilities', ['kind'], unique=False)
    op.create_table('hazards',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('hazard_type', sa.String(length=16), nullable=False),
    sa.Column('severity', sa.String(length=16), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('geojson', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('geometry', app.db.types.Geo('GEOMETRY'), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('source', sa.String(length=32), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_hazards_active'), 'hazards', ['active'], unique=False)
    op.create_table('incidents',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('seq', sa.Integer(), nullable=False),
    sa.Column('type', sa.String(length=32), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('location', app.db.types.Geo('POINT'), nullable=True),
    sa.Column('area', sa.String(length=80), nullable=True),
    sa.Column('priority', sa.String(length=4), nullable=False),
    sa.Column('priority_score', sa.Integer(), nullable=False),
    sa.Column('priority_factors', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('suggested_priority', sa.String(length=4), nullable=False),
    sa.Column('priority_confirmed', sa.Boolean(), nullable=False),
    sa.Column('priority_confirmed_by', sa.String(length=120), nullable=True),
    sa.Column('priority_confirmed_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('verification_status', sa.String(length=24), nullable=False),
    sa.Column('confidence', sa.Float(), nullable=False),
    sa.Column('report_count', sa.Integer(), nullable=False),
    sa.Column('responder_confirmations', sa.Integer(), nullable=False),
    sa.Column('official_confirmations', sa.Integer(), nullable=False),
    sa.Column('people_affected', sa.Integer(), nullable=False),
    sa.Column('injured', sa.Integer(), nullable=False),
    sa.Column('critical_medical', sa.Boolean(), nullable=False),
    sa.Column('trapped', sa.Boolean(), nullable=False),
    sa.Column('vulnerable', sa.Boolean(), nullable=False),
    sa.Column('isolated', sa.Boolean(), nullable=False),
    sa.Column('is_sos', sa.Boolean(), nullable=False),
    sa.Column('in_hazard_zone', sa.String(length=64), nullable=True),
    sa.Column('hazard_severity', sa.String(length=16), nullable=True),
    sa.Column('conflict', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('road_closure_id', sa.String(length=64), nullable=True),
    sa.Column('summary', sa.Text(), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('last_verified_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('last_report_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('acknowledged_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('resolved_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('seq')
    )
    op.create_index(op.f('ix_incidents_area'), 'incidents', ['area'], unique=False)
    op.create_index(op.f('ix_incidents_created_at'), 'incidents', ['created_at'], unique=False)
    op.create_index('ix_incidents_lat_lng', 'incidents', ['lat', 'lng'], unique=False)
    op.create_index(op.f('ix_incidents_priority'), 'incidents', ['priority'], unique=False)
    op.create_index(op.f('ix_incidents_status'), 'incidents', ['status'], unique=False)
    op.create_index(op.f('ix_incidents_type'), 'incidents', ['type'], unique=False)
    op.create_index(op.f('ix_incidents_updated_at'), 'incidents', ['updated_at'], unique=False)
    op.create_index(op.f('ix_incidents_verification_status'), 'incidents', ['verification_status'], unique=False)
    op.create_table('media',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('owner_user_id', sa.String(length=64), nullable=True),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('mime', sa.String(length=64), nullable=False),
    sa.Column('size', sa.Integer(), nullable=False),
    sa.Column('storage_key', sa.String(length=300), nullable=False),
    sa.Column('report_id', sa.String(length=128), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('messages',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('type', sa.String(length=24), nullable=False),
    sa.Column('priority', sa.String(length=4), nullable=False),
    sa.Column('source_device_id', sa.String(length=128), nullable=False),
    sa.Column('source_user_id', sa.String(length=64), nullable=True),
    sa.Column('uploaded_by_device_id', sa.String(length=128), nullable=True),
    sa.Column('uploaded_by_user_id', sa.String(length=64), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('received_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('hop_count', sa.Integer(), nullable=False),
    sa.Column('ttl', sa.Integer(), nullable=False),
    sa.Column('relay_path', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('via', sa.String(length=16), nullable=False),
    sa.Column('checksum', sa.String(length=64), nullable=False),
    sa.Column('signature_valid', sa.Boolean(), nullable=True),
    sa.Column('payload', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('latitude', sa.Float(), nullable=True),
    sa.Column('longitude', sa.Float(), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('reject_reason', sa.String(length=200), nullable=True),
    sa.Column('duplicate_count', sa.Integer(), nullable=False),
    sa.Column('result_ref', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_messages_received_at'), 'messages', ['received_at'], unique=False)
    op.create_index(op.f('ix_messages_source_device_id'), 'messages', ['source_device_id'], unique=False)
    op.create_index(op.f('ix_messages_type'), 'messages', ['type'], unique=False)
    op.create_table('missing_persons',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('age', sa.Integer(), nullable=True),
    sa.Column('gender', sa.String(length=16), nullable=True),
    sa.Column('photo_media_id', sa.String(length=64), nullable=True),
    sa.Column('last_known_lat', sa.Float(), nullable=True),
    sa.Column('last_known_lng', sa.Float(), nullable=True),
    sa.Column('area', sa.String(length=80), nullable=True),
    sa.Column('last_seen_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('clothing', sa.String(length=300), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('contact', sa.String(length=120), nullable=True),
    sa.Column('reporter_user_id', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('resolution', sa.String(length=32), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_missing_persons_reporter_user_id'), 'missing_persons', ['reporter_user_id'], unique=False)
    op.create_index(op.f('ix_missing_persons_status'), 'missing_persons', ['status'], unique=False)
    op.create_table('needs',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('type', sa.String(length=24), nullable=False),
    sa.Column('quantity', sa.Float(), nullable=False),
    sa.Column('fulfilled_quantity', sa.Float(), nullable=False),
    sa.Column('unit', sa.String(length=24), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('area', sa.String(length=80), nullable=True),
    sa.Column('shelter_id', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('requested_by', sa.String(length=64), nullable=True),
    sa.Column('packet_id', sa.String(length=128), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_needs_area'), 'needs', ['area'], unique=False)
    op.create_index(op.f('ix_needs_status'), 'needs', ['status'], unique=False)
    op.create_index(op.f('ix_needs_type'), 'needs', ['type'], unique=False)
    op.create_table('network_state_log',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('state', sa.String(length=16), nullable=False),
    sa.Column('gateway_available', sa.Boolean(), nullable=False),
    sa.Column('at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('actor_label', sa.String(length=120), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_network_state_log_at'), 'network_state_log', ['at'], unique=False)
    op.create_table('resources',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('type', sa.String(length=24), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('location', app.db.types.Geo('POINT'), nullable=True),
    sa.Column('home_lat', sa.Float(), nullable=False),
    sa.Column('home_lng', sa.Float(), nullable=False),
    sa.Column('base', sa.String(length=160), nullable=True),
    sa.Column('skills', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('equipment', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('quantity', sa.Float(), nullable=True),
    sa.Column('unit', sa.String(length=24), nullable=True),
    sa.Column('crew', sa.Integer(), nullable=True),
    sa.Column('responder_id', sa.String(length=64), nullable=True),
    sa.Column('current_assignment_id', sa.String(length=64), nullable=True),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_resources_status'), 'resources', ['status'], unique=False)
    op.create_index(op.f('ix_resources_type'), 'resources', ['type'], unique=False)
    op.create_index(op.f('ix_resources_updated_at'), 'resources', ['updated_at'], unique=False)
    op.create_table('responders',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('callsign', sa.String(length=80), nullable=False),
    sa.Column('unit_type', sa.String(length=24), nullable=False),
    sa.Column('user_id', sa.String(length=64), nullable=True),
    sa.Column('resource_id', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('skills', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('last_seen_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('current_assignment_id', sa.String(length=64), nullable=True),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_responders_status'), 'responders', ['status'], unique=False)
    op.create_index(op.f('ix_responders_user_id'), 'responders', ['user_id'], unique=False)
    op.create_table('road_closures',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('road_name', sa.String(length=160), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('location', app.db.types.Geo('POINT'), nullable=True),
    sa.Column('radius_m', sa.Float(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('reported_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('verified_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('verified_by', sa.String(length=120), nullable=True),
    sa.Column('incident_id', sa.String(length=32), nullable=True),
    sa.Column('claims', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('edge_ids', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_road_closures_incident_id'), 'road_closures', ['incident_id'], unique=False)
    op.create_index(op.f('ix_road_closures_status'), 'road_closures', ['status'], unique=False)
    op.create_index(op.f('ix_road_closures_updated_at'), 'road_closures', ['updated_at'], unique=False)
    op.create_table('roads',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('road_class', sa.String(length=32), nullable=False),
    sa.Column('length_m', sa.Float(), nullable=False),
    sa.Column('speed_kph', sa.Float(), nullable=False),
    sa.Column('geometry', app.db.types.Geo('LINESTRING'), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_roads_name'), 'roads', ['name'], unique=False)
    op.create_table('roles',
    sa.Column('name', sa.String(length=32), nullable=False),
    sa.Column('description', sa.String(length=200), nullable=False),
    sa.Column('permissions', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.PrimaryKeyConstraint('name')
    )
    op.create_table('shelters',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('location', app.db.types.Geo('POINT'), nullable=True),
    sa.Column('capacity', sa.Integer(), nullable=False),
    sa.Column('current_occupancy', sa.Integer(), nullable=False),
    sa.Column('base_occupancy', sa.Integer(), nullable=False),
    sa.Column('water_level', sa.String(length=8), nullable=False),
    sa.Column('food_level', sa.String(length=8), nullable=False),
    sa.Column('medical_kit_level', sa.String(length=8), nullable=False),
    sa.Column('accessibility', sa.Boolean(), nullable=False),
    sa.Column('medical_support', sa.Boolean(), nullable=False),
    sa.Column('status', sa.String(length=8), nullable=False),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shelters_status'), 'shelters', ['status'], unique=False)
    op.create_index(op.f('ix_shelters_updated_at'), 'shelters', ['updated_at'], unique=False)
    op.create_table('simulation_state',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario', sa.String(length=64), nullable=False),
    sa.Column('network_state', sa.String(length=16), nullable=False),
    sa.Column('gateway_available', sa.Boolean(), nullable=False),
    sa.Column('running', sa.Boolean(), nullable=False),
    sa.Column('step', sa.Integer(), nullable=False),
    sa.Column('tick', sa.Integer(), nullable=False),
    sa.Column('seed', sa.Integer(), nullable=False),
    sa.Column('incident_load', sa.Integer(), nullable=False),
    sa.Column('started_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('network_changed_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('mesh', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('log', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('reset_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('request_counter', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('sync_events',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('device_id', sa.String(length=128), nullable=True),
    sa.Column('user_id', sa.String(length=64), nullable=True),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('packets', sa.Integer(), nullable=False),
    sa.Column('accepted', sa.Integer(), nullable=False),
    sa.Column('duplicates', sa.Integer(), nullable=False),
    sa.Column('rejected', sa.Integer(), nullable=False),
    sa.Column('detail', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_sync_events_created_at'), 'sync_events', ['created_at'], unique=False)
    op.create_index(op.f('ix_sync_events_device_id'), 'sync_events', ['device_id'], unique=False)
    op.create_index(op.f('ix_sync_events_kind'), 'sync_events', ['kind'], unique=False)
    op.create_table('incident_events',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('incident_id', sa.String(length=32), nullable=False),
    sa.Column('type', sa.String(length=32), nullable=False),
    sa.Column('actor_user_id', sa.String(length=64), nullable=True),
    sa.Column('actor_label', sa.String(length=120), nullable=True),
    sa.Column('data', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('occurred_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('recorded_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('packet_id', sa.String(length=128), nullable=True),
    sa.Column('applied', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_incident_events_incident_id'), 'incident_events', ['incident_id'], unique=False)
    op.create_index(op.f('ix_incident_events_occurred_at'), 'incident_events', ['occurred_at'], unique=False)
    op.create_index(op.f('ix_incident_events_type'), 'incident_events', ['type'], unique=False)
    op.create_table('incident_reports',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('incident_id', sa.String(length=32), nullable=True),
    sa.Column('type', sa.String(length=32), nullable=False),
    sa.Column('is_sos', sa.Boolean(), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lng', sa.Float(), nullable=False),
    sa.Column('location', app.db.types.Geo('POINT'), nullable=True),
    sa.Column('severity', sa.Integer(), nullable=True),
    sa.Column('people_affected', sa.Integer(), nullable=False),
    sa.Column('injured', sa.Integer(), nullable=False),
    sa.Column('critical_medical', sa.Boolean(), nullable=False),
    sa.Column('trapped', sa.Boolean(), nullable=False),
    sa.Column('vulnerable', sa.Boolean(), nullable=False),
    sa.Column('isolated', sa.Boolean(), nullable=False),
    sa.Column('road_claim', sa.String(length=8), nullable=True),
    sa.Column('reporter_user_id', sa.String(length=64), nullable=True),
    sa.Column('reporter_label', sa.String(length=120), nullable=True),
    sa.Column('responder_id', sa.String(length=64), nullable=True),
    sa.Column('device_id', sa.String(length=128), nullable=True),
    sa.Column('packet_id', sa.String(length=128), nullable=True),
    sa.Column('via', sa.String(length=16), nullable=False),
    sa.Column('hop_count', sa.Integer(), nullable=False),
    sa.Column('relay_path', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('reported_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('received_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('language', sa.String(length=8), nullable=True),
    sa.Column('media_ids', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('extraction', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('cluster_score', sa.Float(), nullable=True),
    sa.Column('origin_verified', sa.Boolean(), nullable=False),
    sa.Column('late', sa.Boolean(), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('packet_id')
    )
    op.create_index(op.f('ix_incident_reports_incident_id'), 'incident_reports', ['incident_id'], unique=False)
    op.create_index(op.f('ix_incident_reports_reported_at'), 'incident_reports', ['reported_at'], unique=False)
    op.create_index(op.f('ix_incident_reports_reporter_user_id'), 'incident_reports', ['reporter_user_id'], unique=False)
    op.create_table('message_relays',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('message_id', sa.String(length=128), nullable=False),
    sa.Column('hop_index', sa.Integer(), nullable=False),
    sa.Column('device_id', sa.String(length=128), nullable=False),
    sa.Column('transport', sa.String(length=16), nullable=False),
    sa.Column('at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['message_id'], ['messages.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_message_relays_message_id'), 'message_relays', ['message_id'], unique=False)
    op.create_table('missing_person_sightings',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('missing_person_id', sa.String(length=128), nullable=False),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('area', sa.String(length=80), nullable=True),
    sa.Column('seen_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('reporter_user_id', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('verified_by', sa.String(length=120), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['missing_person_id'], ['missing_persons.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_missing_person_sightings_missing_person_id'), 'missing_person_sightings', ['missing_person_id'], unique=False)
    op.create_table('resource_assignments',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('incident_id', sa.String(length=32), nullable=False),
    sa.Column('resource_id', sa.String(length=64), nullable=False),
    sa.Column('responder_id', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('recommended', sa.Boolean(), nullable=False),
    sa.Column('score', sa.Float(), nullable=True),
    sa.Column('score_factors', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('distance_km', sa.Float(), nullable=True),
    sa.Column('eta_min', sa.Float(), nullable=True),
    sa.Column('route', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('assigned_by', sa.String(length=120), nullable=True),
    sa.Column('assigned_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('accepted_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('en_route_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('on_scene_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('resolved_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('ended_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('updated_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['resource_id'], ['resources.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_resource_assignments_incident_id'), 'resource_assignments', ['incident_id'], unique=False)
    op.create_index(op.f('ix_resource_assignments_resource_id'), 'resource_assignments', ['resource_id'], unique=False)
    op.create_index(op.f('ix_resource_assignments_responder_id'), 'resource_assignments', ['responder_id'], unique=False)
    op.create_index(op.f('ix_resource_assignments_status'), 'resource_assignments', ['status'], unique=False)
    op.create_index(op.f('ix_resource_assignments_updated_at'), 'resource_assignments', ['updated_at'], unique=False)
    op.create_table('responder_status',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('responder_id', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('assignment_id', sa.String(length=64), nullable=True),
    sa.Column('incident_id', sa.String(length=32), nullable=True),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('note', sa.String(length=500), nullable=True),
    sa.Column('reported_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('received_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('packet_id', sa.String(length=128), nullable=True),
    sa.Column('applied', sa.Boolean(), nullable=False),
    sa.Column('reason', sa.String(length=200), nullable=True),
    sa.ForeignKeyConstraint(['responder_id'], ['responders.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_responder_status_received_at'), 'responder_status', ['received_at'], unique=False)
    op.create_index(op.f('ix_responder_status_responder_id'), 'responder_status', ['responder_id'], unique=False)
    op.create_table('shelter_checkins',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('shelter_id', sa.String(length=64), nullable=False),
    sa.Column('user_id', sa.String(length=64), nullable=True),
    sa.Column('people_count', sa.Integer(), nullable=False),
    sa.Column('direction', sa.String(length=4), nullable=False),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('packet_id', sa.String(length=128), nullable=True),
    sa.ForeignKeyConstraint(['shelter_id'], ['shelters.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_shelter_checkins_created_at'), 'shelter_checkins', ['created_at'], unique=False)
    op.create_index(op.f('ix_shelter_checkins_shelter_id'), 'shelter_checkins', ['shelter_id'], unique=False)
    op.create_table('users',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=32), nullable=False),
    sa.Column('responder_id', sa.String(length=64), nullable=True),
    sa.Column('language', sa.String(length=8), nullable=False),
    sa.Column('phone', sa.String(length=32), nullable=True),
    sa.Column('home_lat', sa.Float(), nullable=True),
    sa.Column('home_lng', sa.Float(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.Column('token_version', sa.Integer(), nullable=False),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('last_login_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['role'], ['roles.name'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_index(op.f('ix_users_responder_id'), 'users', ['responder_id'], unique=False)
    op.create_index(op.f('ix_users_role'), 'users', ['role'], unique=False)
    op.create_table('devices',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('user_id', sa.String(length=64), nullable=True),
    sa.Column('packet_key', sa.String(length=128), nullable=False),
    sa.Column('platform', sa.String(length=32), nullable=False),
    sa.Column('app_version', sa.String(length=32), nullable=True),
    sa.Column('is_gateway', sa.Boolean(), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('last_seen_at', app.db.types.UTCDateTime(timezone=True), nullable=True),
    sa.Column('last_lat', sa.Float(), nullable=True),
    sa.Column('last_lng', sa.Float(), nullable=True),
    sa.Column('last_stats', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('last_pull_cursor', sa.String(length=64), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_devices_user_id'), 'devices', ['user_id'], unique=False)
    op.create_table('family_contacts',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('owner_user_id', sa.String(length=64), nullable=False),
    sa.Column('contact_user_id', sa.String(length=64), nullable=True),
    sa.Column('contact_email', sa.String(length=254), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('relation', sa.String(length=40), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['contact_user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['owner_user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('owner_user_id', 'contact_email', name='uq_family_owner_contact')
    )
    op.create_index(op.f('ix_family_contacts_owner_user_id'), 'family_contacts', ['owner_user_id'], unique=False)
    op.create_table('incident_clusters',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('incident_id', sa.String(length=32), nullable=False),
    sa.Column('report_id', sa.String(length=128), nullable=False),
    sa.Column('decision', sa.String(length=16), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('factors', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['report_id'], ['incident_reports.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_incident_clusters_incident_id'), 'incident_clusters', ['incident_id'], unique=False)
    op.create_index(op.f('ix_incident_clusters_report_id'), 'incident_clusters', ['report_id'], unique=False)
    op.create_table('safety_checkins',
    sa.Column('id', sa.String(length=128), nullable=False),
    sa.Column('user_id', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('lat', sa.Float(), nullable=True),
    sa.Column('lng', sa.Float(), nullable=True),
    sa.Column('area', sa.String(length=80), nullable=True),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('created_at', app.db.types.UTCDateTime(timezone=True), nullable=False),
    sa.Column('packet_id', sa.String(length=128), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_safety_checkins_created_at'), 'safety_checkins', ['created_at'], unique=False)
    op.create_index(op.f('ix_safety_checkins_user_id'), 'safety_checkins', ['user_id'], unique=False)
    if is_pg:
        op.create_index("gix_alerts_geometry", "alerts", ["geometry"], postgresql_using="gist")
        op.create_index("gix_evacuation_routes_geometry", "evacuation_routes", ["geometry"], postgresql_using="gist")
        op.create_index("gix_facilities_location", "facilities", ["location"], postgresql_using="gist")
        op.create_index("gix_hazards_geometry", "hazards", ["geometry"], postgresql_using="gist")
        op.create_index("gix_incident_reports_location", "incident_reports", ["location"], postgresql_using="gist")
        op.create_index("gix_incidents_location", "incidents", ["location"], postgresql_using="gist")
        op.create_index("gix_resources_location", "resources", ["location"], postgresql_using="gist")
        op.create_index("gix_road_closures_location", "road_closures", ["location"], postgresql_using="gist")
        op.create_index("gix_roads_geometry", "roads", ["geometry"], postgresql_using="gist")
        op.create_index("gix_shelters_location", "shelters", ["location"], postgresql_using="gist")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.drop_index("gix_alerts_geometry", table_name="alerts")
        op.drop_index("gix_evacuation_routes_geometry", table_name="evacuation_routes")
        op.drop_index("gix_facilities_location", table_name="facilities")
        op.drop_index("gix_hazards_geometry", table_name="hazards")
        op.drop_index("gix_incident_reports_location", table_name="incident_reports")
        op.drop_index("gix_incidents_location", table_name="incidents")
        op.drop_index("gix_resources_location", table_name="resources")
        op.drop_index("gix_road_closures_location", table_name="road_closures")
        op.drop_index("gix_roads_geometry", table_name="roads")
        op.drop_index("gix_shelters_location", table_name="shelters")
    op.drop_index(op.f('ix_safety_checkins_user_id'), table_name='safety_checkins')
    op.drop_index(op.f('ix_safety_checkins_created_at'), table_name='safety_checkins')
    op.drop_table('safety_checkins')
    op.drop_index(op.f('ix_incident_clusters_report_id'), table_name='incident_clusters')
    op.drop_index(op.f('ix_incident_clusters_incident_id'), table_name='incident_clusters')
    op.drop_table('incident_clusters')
    op.drop_index(op.f('ix_family_contacts_owner_user_id'), table_name='family_contacts')
    op.drop_table('family_contacts')
    op.drop_index(op.f('ix_devices_user_id'), table_name='devices')
    op.drop_table('devices')
    op.drop_index(op.f('ix_users_role'), table_name='users')
    op.drop_index(op.f('ix_users_responder_id'), table_name='users')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_shelter_checkins_shelter_id'), table_name='shelter_checkins')
    op.drop_index(op.f('ix_shelter_checkins_created_at'), table_name='shelter_checkins')
    op.drop_table('shelter_checkins')
    op.drop_index(op.f('ix_responder_status_responder_id'), table_name='responder_status')
    op.drop_index(op.f('ix_responder_status_received_at'), table_name='responder_status')
    op.drop_table('responder_status')
    op.drop_index(op.f('ix_resource_assignments_updated_at'), table_name='resource_assignments')
    op.drop_index(op.f('ix_resource_assignments_status'), table_name='resource_assignments')
    op.drop_index(op.f('ix_resource_assignments_responder_id'), table_name='resource_assignments')
    op.drop_index(op.f('ix_resource_assignments_resource_id'), table_name='resource_assignments')
    op.drop_index(op.f('ix_resource_assignments_incident_id'), table_name='resource_assignments')
    op.drop_table('resource_assignments')
    op.drop_index(op.f('ix_missing_person_sightings_missing_person_id'), table_name='missing_person_sightings')
    op.drop_table('missing_person_sightings')
    op.drop_index(op.f('ix_message_relays_message_id'), table_name='message_relays')
    op.drop_table('message_relays')
    op.drop_index(op.f('ix_incident_reports_reporter_user_id'), table_name='incident_reports')
    op.drop_index(op.f('ix_incident_reports_reported_at'), table_name='incident_reports')
    op.drop_index(op.f('ix_incident_reports_incident_id'), table_name='incident_reports')
    op.drop_table('incident_reports')
    op.drop_index(op.f('ix_incident_events_type'), table_name='incident_events')
    op.drop_index(op.f('ix_incident_events_occurred_at'), table_name='incident_events')
    op.drop_index(op.f('ix_incident_events_incident_id'), table_name='incident_events')
    op.drop_table('incident_events')
    op.drop_index(op.f('ix_sync_events_kind'), table_name='sync_events')
    op.drop_index(op.f('ix_sync_events_device_id'), table_name='sync_events')
    op.drop_index(op.f('ix_sync_events_created_at'), table_name='sync_events')
    op.drop_table('sync_events')
    op.drop_table('simulation_state')
    op.drop_index(op.f('ix_shelters_updated_at'), table_name='shelters')
    op.drop_index(op.f('ix_shelters_status'), table_name='shelters')
    op.drop_table('shelters')
    op.drop_table('roles')
    op.drop_index(op.f('ix_roads_name'), table_name='roads')
    op.drop_table('roads')
    op.drop_index(op.f('ix_road_closures_updated_at'), table_name='road_closures')
    op.drop_index(op.f('ix_road_closures_status'), table_name='road_closures')
    op.drop_index(op.f('ix_road_closures_incident_id'), table_name='road_closures')
    op.drop_table('road_closures')
    op.drop_index(op.f('ix_responders_user_id'), table_name='responders')
    op.drop_index(op.f('ix_responders_status'), table_name='responders')
    op.drop_table('responders')
    op.drop_index(op.f('ix_resources_updated_at'), table_name='resources')
    op.drop_index(op.f('ix_resources_type'), table_name='resources')
    op.drop_index(op.f('ix_resources_status'), table_name='resources')
    op.drop_table('resources')
    op.drop_index(op.f('ix_network_state_log_at'), table_name='network_state_log')
    op.drop_table('network_state_log')
    op.drop_index(op.f('ix_needs_type'), table_name='needs')
    op.drop_index(op.f('ix_needs_status'), table_name='needs')
    op.drop_index(op.f('ix_needs_area'), table_name='needs')
    op.drop_table('needs')
    op.drop_index(op.f('ix_missing_persons_status'), table_name='missing_persons')
    op.drop_index(op.f('ix_missing_persons_reporter_user_id'), table_name='missing_persons')
    op.drop_table('missing_persons')
    op.drop_index(op.f('ix_messages_type'), table_name='messages')
    op.drop_index(op.f('ix_messages_source_device_id'), table_name='messages')
    op.drop_index(op.f('ix_messages_received_at'), table_name='messages')
    op.drop_table('messages')
    op.drop_table('media')
    op.drop_index(op.f('ix_incidents_verification_status'), table_name='incidents')
    op.drop_index(op.f('ix_incidents_updated_at'), table_name='incidents')
    op.drop_index(op.f('ix_incidents_type'), table_name='incidents')
    op.drop_index(op.f('ix_incidents_status'), table_name='incidents')
    op.drop_index(op.f('ix_incidents_priority'), table_name='incidents')
    op.drop_index('ix_incidents_lat_lng', table_name='incidents')
    op.drop_index(op.f('ix_incidents_created_at'), table_name='incidents')
    op.drop_index(op.f('ix_incidents_area'), table_name='incidents')
    op.drop_table('incidents')
    op.drop_index(op.f('ix_hazards_active'), table_name='hazards')
    op.drop_table('hazards')
    op.drop_index(op.f('ix_facilities_kind'), table_name='facilities')
    op.drop_table('facilities')
    op.drop_table('evacuation_routes')
    op.drop_table('counters')
    op.drop_index(op.f('ix_audit_logs_entity_id'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_created_at'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_actor_user_id'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_action'), table_name='audit_logs')
    op.drop_table('audit_logs')
    op.drop_index(op.f('ix_alerts_updated_at'), table_name='alerts')
    op.drop_index(op.f('ix_alerts_status'), table_name='alerts')
    op.drop_index(op.f('ix_alerts_severity'), table_name='alerts')
    op.drop_index(op.f('ix_alerts_created_at'), table_name='alerts')
    op.drop_table('alerts')
