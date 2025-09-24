# models.py
from typing import List, Optional, Any
from dataclasses import dataclass, field
from pydantic import BaseModel

def parse_as(class_name):
    def decorator(func):
        func._csb_parse_as = class_name
        return func
    return decorator

def db_map(cls=None):
    return field(metadata={"include": True, "cls": cls, 'is_complex': cls is not None})

class DownloadInfo(BaseModel):
    type: str
    name: str
    data: bytes


class ControlEnvironmentInfo(BaseModel):
    id: str
    name: str
    is_public: bool
    user_id: str
    author_username: Optional[str] = None
    author_email: Optional[str] = None
    description: Optional[str] = None
    scenarios: Any = None
    controllers: Any = None
    system: Any = None

    model_config = {
            "from_attributes": True
        }



class ComponentInfo(BaseModel):
    id: str
    name: str
    is_public: bool
    user_id: str
    author_username: Optional[str] = None
    author_email: Optional[str] = None

class LibraryInfo(BaseModel):
    id: str
    name: str
    is_public: bool
    user_id: str
    components: List[Any] = db_map(ComponentInfo)
    author_username: Optional[str] = None
    author_email: Optional[str] = None

    model_config = {
            "from_attributes": True
        }

class ControlEnvironment(BaseModel):
    name: str
    description: Optional[str] = None
    zip_file: bytes = b""
    file_name: Optional[str] = None


class User(BaseModel):
    username: str
    password: str
    email: str
    is_admin: bool

class Library(BaseModel):
    filename: Optional[str] = None
    zip_file: bytes = b""

class Component(BaseModel):
    name: str
    user_id: str
    filename: Optional[str] = None
    zip_file: bytes = b""