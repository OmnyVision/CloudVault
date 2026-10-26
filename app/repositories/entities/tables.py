from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.repositories.entities.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    policies = Column(JSON, default=list)


class AppRole(Base):
    __tablename__ = "app_roles"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    role_id = Column(String(36), unique=True, nullable=False)
    secret_id_hash = Column(String(64), nullable=False)
    token_ttl = Column(Integer, default=1800)
    policies = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    rules = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)


class Secret(Base):
    __tablename__ = "secrets"

    id = Column(Integer, primary_key=True)
    path = Column(String(500), unique=True, nullable=False)
    secret_metadata = Column(Text)
    current_version = Column(Integer, nullable=False, default=0)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = Column(DateTime)

    versions = relationship("SecretVersion", back_populates="secret")


class SecretVersion(Base):
    __tablename__ = "secret_versions"
    __table_args__ = (
        UniqueConstraint(
            "secret_id", "version", name="uq__secret_versions__secret_id_version"
        ),
    )

    id = Column(Integer, primary_key=True)
    secret_id = Column(Integer, ForeignKey("secrets.id"))
    version = Column(Integer, nullable=False)
    encrypted_value = Column(Text, nullable=False)
    deleted_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    secret = relationship("Secret", back_populates="versions")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    app_role_id = Column(Integer, ForeignKey("app_roles.id"))
    action = Column(String(50), nullable=False)
    path = Column(String(500))
    ip_address = Column(String(45))
    status_code = Column(Integer)
    timestamp = Column(DateTime, default=datetime.utcnow)


class SystemState(Base):
    __tablename__ = "system_state"

    id = Column(Integer, primary_key=True)
    sealed = Column(Boolean, default=True)
    master_key_hash = Column(String(64))
    root_token_hash = Column(String(64))
    created_at = Column(DateTime, default=datetime.utcnow)
