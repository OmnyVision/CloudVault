from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime

from app.repositories.entities.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    secrets = relationship("Secret", back_populates="owner")
    policies = relationship("Policy", back_populates="user")


class Secret(Base):
    __tablename__ = "secrets"

    id = Column(Integer, primary_key=True)
    path = Column(String(500), nullable=False)
    encrypted_value = Column(Text, nullable=False)
    secret_metadata = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = Column(DateTime)
    owner_id = Column(Integer, ForeignKey("users.id"))

    owner = relationship("User", back_populates="secrets")
    versions = relationship("SecretVersion", back_populates="secret")


class SecretVersion(Base):
    __tablename__ = "secret_versions"

    id = Column(Integer, primary_key=True)
    secret_id = Column(Integer, ForeignKey("secrets.id"))
    version = Column(Integer, nullable=False)
    encrypted_value = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    secret = relationship("Secret", back_populates="versions")


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    path = Column(String(500), nullable=False)
    permissions = Column(String(100), nullable=False)

    user = relationship("User", back_populates="policies")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(50), nullable=False)
    path = Column(String(500))
    ip_address = Column(String(45))
    timestamp = Column(DateTime, default=datetime.utcnow)
