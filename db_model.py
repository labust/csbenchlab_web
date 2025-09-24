# models.py
from sqlmodel import SQLModel, Field, Relationship, Table
from typing import List, Optional, Dict, Any
from sqlalchemy import Column, JSON
from uuid import uuid4, UUID
import sqlmodel  # Add this import!
import dto_model as dm  # Import the db_model module

class EnvironmentCategory(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    name: str
    description: Optional[str] = None
    environments: List["ControlEnvironment"] = Relationship(back_populates="category")

class ExperimentDescription(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    name: str
    description: Optional[str] = None
    initial_conditions: Optional[str] = None
    params_path: Optional[str] = None
    reference: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    environment_id: Optional[str] = Field(foreign_key="controlenvironment.id")
    environment: "ControlEnvironment" = Relationship(back_populates="experiments")


class ControlEnvironment(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    name: str
    user_id: int = Field(foreign_key="user.id")
    user: "User" = Relationship(back_populates="environments")
    system_id: Optional[str] = Field(foreign_key="componentinstance.id")
    category_id: Optional[str] = Field(foreign_key="environmentcategory.id")
    category: Optional[EnvironmentCategory] = Relationship(back_populates="environments")
    experiments: List["ExperimentDescription"] = Relationship(back_populates="environment")
    controllers: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    path: Optional[str] = None
    is_public: bool = Field(default=False)

class Component(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    name: str
    user: "User" = Relationship(back_populates="components")
    user_id: str = Field(foreign_key="user.id")
    lib_id: Optional[str] = Field(foreign_key="library.id")
    library: Optional["Library"] = Relationship(back_populates="components")
    is_public: bool = Field(default=False)
    implementation: str = Field(default="") # 'm', 'py' or 'slx'


class ComponentInstance(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    name: Optional[str] = None
    component_id: str = Field(foreign_key="component.id")
    config: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    params_path: Optional[str] = None
    environment_id: Optional[str] = Field(foreign_key="controlenvironment.id")

class User(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    username: str = Field(index=True, unique=True)
    email: str = Field(unique=True)
    hashed_password: str
    is_admin: bool = False
    environments: List["ControlEnvironment"] = Relationship(back_populates="user")
    components: List["Component"] = Relationship(back_populates="user")
    libraries: List["Library"] = Relationship(back_populates="user")

class Library(SQLModel, table=True):
    id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))
    name: str
    path: Optional[str] = None
    user_id: int = Field(foreign_key="user.id")
    user: "User" = Relationship(back_populates="libraries")
    is_public: bool = Field(default=False)
    components: List["Component"] = Relationship(back_populates="library")
