# main.py
from fastapi import FastAPI
from db import  create_db_and_tables
from env_api import setup_env_api
from contextlib import asynccontextmanager
from tempfile import TemporaryDirectory

from users import setup_users
from ctl_api import setup_ctl_api
from lib_api import setup_lib_api
from init_db import initialize_database




@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup code
    await create_db_and_tables()
    await initialize_database()
    yield
    # Shutdown code (if needed)

app = FastAPI(lifespan=lifespan)

temp_folder = TemporaryDirectory()
app.state.appdata_dir = temp_folder.name

setup_users(app)
setup_env_api(app)
setup_lib_api(app)
setup_ctl_api(app)


