# db.py
from sqlmodel import SQLModel, create_engine, Session
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.ext.asyncio import create_async_engine
from config import DATABASE_URL
from sqlalchemy.orm import sessionmaker
from contextlib import asynccontextmanager

async_engine = create_async_engine(DATABASE_URL, echo=True, future=True)
init_session = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=True)


@asynccontextmanager
async def get_init_session():
    yield init_session()



async def create_db_and_tables():
    async with async_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

async def get_session() :
    from sqlmodel.ext.asyncio.session import AsyncSession
    async with AsyncSession(async_engine) as session:
        yield session