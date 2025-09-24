from db_model import EnvironmentCategory
from datetime import datetime as da

env_categiries = {
    "AUV": "Autonomous Underwater Vehicle environments for underwater navigation and tasks.",
    "USV": "Unmanned Surface Vehicle environments for surface water navigation and tasks.",
    "Quadrotor": "Environments for quadrotor drones and UAVs.",
    "Aerial": "Aerial environments including airspace and atmospheric conditions.",
    "Chemical": "Chemical environments involving chemical reactions and processes.",
    "Quadruped": "Environments for quadruped robots and animals.",
    "Humanoid": "Environments for humanoid robots and simulations.",
    "Wheeled": "Environments for wheeled robots and vehicles.",
    "Legged": "Environments for legged robots and creatures.",
    "Underwater": "Underwater environments including oceans, lakes, and rivers.",
    "Space": "Space environments including outer space and planetary surfaces.",
    "Agricultural": "Environments related to farming and agricultural activities.",
    "Industrial": "Industrial environments including factories and manufacturing plants.",
    "Other": "Miscellaneous environments that do not fit into other categories."
}


async def initialize_database():
    import asyncio
    from db import get_init_session
    from sqlmodel import select
    from db_model import User
    from users import hash_password
    async with get_init_session() as session:
        result = await session.exec(select(User).where(User.username == "admin"))
        admin = result.first()
        if not admin:
            admin = User(
                username="admin",
                full_name="Administrator",
                email="admin@example.com",
                hashed_password=hash_password("adminpass"),
                is_admin=True
            )
            session.add(admin)

        for name, description in env_categiries.items():
            result = await session.exec(select(EnvironmentCategory).where(EnvironmentCategory.name == name))
            category = result.first()
            current_datetime = da.now().isoformat()
            if not category:
                category = EnvironmentCategory(name=name,
                                               description=description,
                                               created_at=current_datetime,
                                               updated_at=current_datetime
                                               )
                session.add(category)

        await session.commit()