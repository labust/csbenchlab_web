# crud.py
from db_model import ControlEnvironment, Controller
import dto_model as dm
from sqlmodel import Session, select

async def get_all_environments(session: Session):
    a = await session.exec(select(ControlEnvironment))
    return a.all()

async def get_environment_by_id(session: Session, env_id: int):
    return await session.get(ControlEnvironment, env_id)

async def create_environment(env_data: dm.ControlEnvironment, user, session: Session):
    if not user:
        raise ValueError("User must be provided to create an environment")
    exists = await session.exec(
        select(ControlEnvironment).where(
            ControlEnvironment.name == env_data.name,
            ControlEnvironment.user_id == user.id
        )
    )
    if exists.first():
        raise ValueError("Environment with this name already exists for the user")
    data = ControlEnvironment(name=env_data.name, user=user, description=env_data.description)

