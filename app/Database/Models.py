# from __future__ import annotations
# import uuid
# from datetime import UTC, datetime
# from enum import Enum
# from typing import Optional
# from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Enum as SQLEnum, Float, Boolean
# from sqlalchemy.orm import Mapped, mapped_column, relationship
# from app.Database.Database import Base
# from app.core.Config import settings

# class Company(Base):

#     __tablename__ = "companies"
#     id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
#     name: Mapped[str] = mapped_column(String(255), nullable=False)
#     description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
#     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now(UTC))
#     updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now(UTC), onupdate=datetime.now(UTC))
#     email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
#     password: Mapped[str] = mapped_column(String(255), nullable=False)
#     users: Mapped[list["User"]] = relationship("User", back_populates="company")

# class User(Base):
#     __tablename__ = "users"

#     id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
#     company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), nullable=False)
#     username: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
#     email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
#     password: Mapped[str] = mapped_column(String(255), nullable=False)
#     is_root: Mapped[bool] = mapped_column(Boolean, default=False)
#     reports_to: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"), nullable=True)
#     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now(UTC))
#     updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now(UTC), onupdate=datetime.now(UTC))
#     company: Mapped["Company"] = relationship("Company", back_populates="users")
from __future__ import annotations
import uuid
from datetime import UTC, datetime
from typing import Optional
from sqlalchemy import (
    Boolean, DateTime, ForeignKey,
    String, Text, Integer, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.Database.Database import Base


# ─────────────────────────────────────────────
# COMPANY
# Just an org record. No password. No login.
# ─────────────────────────────────────────────
class Company(Base):
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="company")
    roles: Mapped[list["Role"]] = relationship("Role", back_populates="company")


# ─────────────────────────────────────────────
# PERMISSION
# Fixed list. Seeded once. Never changes.
# No company_id — permissions are global.
# ─────────────────────────────────────────────
class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # relationships
    role_permissions: Mapped[list["RolePermission"]] = relationship("RolePermission", back_populates="permission")


# ─────────────────────────────────────────────
# ROLE
# Created per company by root/admin.
# is_template = True means it was seeded at
# company creation (Admin, Manager, Member).
# ─────────────────────────────────────────────
class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    # relationships
    company: Mapped["Company"] = relationship("Company", back_populates="roles")
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])
    role_permissions: Mapped[list["RolePermission"]] = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")
    users: Mapped[list["User"]] = relationship("User", back_populates="role", foreign_keys="User.role_id")

    # same role name cannot exist twice in the same company
    __table_args__ = (
        UniqueConstraint("company_id", "name", name="uq_role_name_per_company"),
    )


# ─────────────────────────────────────────────
# ROLE PERMISSION
# Join table. One row = one permission on a role.
# role_id + permission_id = composite primary key.
# ─────────────────────────────────────────────
class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)

    # relationships
    role: Mapped["Role"] = relationship("Role", back_populates="role_permissions")
    permission: Mapped["Permission"] = relationship("Permission", back_populates="role_permissions")


# ─────────────────────────────────────────────
# USER
# Everyone who logs in is a User.
# Owner = is_root True, no role, no reports_to.
# Everyone else = has a role, reports_to someone.
# ─────────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[Optional[int]] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    reports_to: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # login credentials
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    # profile
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # flags
    is_root: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    # relationships
    company: Mapped["Company"] = relationship("Company", back_populates="users")
    role: Mapped[Optional["Role"]] = relationship("Role", back_populates="users", foreign_keys=[role_id])

    # self referential — who is my manager
    # remote_side tells SQLAlchemy "id is the parent side"
    manager: Mapped[Optional["User"]] = relationship("User", remote_side="User.id", foreign_keys=[reports_to])