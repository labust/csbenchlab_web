from fastapi import FastAPI, Depends, \
        HTTPException, UploadFile, Form, Query, Response
from sqlmodel import Session, select
from db import get_session
from users import get_current_user, require_admin
from db_model import ControlEnvironment, User, EnvironmentCategory
import os, shutil
import dto_model as dm
from api_utils import (check_file_size,
                       check_file_type, extract_content, handle_delete,
                       zip_content)


def setup_env_api(app: FastAPI):
    @app.get("/env/get", response_model=dm.ControlEnvironmentInfo)
    async def get_environment(env: str, session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        environment = await session.get(ControlEnvironment, env)
        if not environment or environment.user_id != user.id:
            environment = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == env,
            ))
            res_env = None
            for e in environment.all():
                if e.is_public or e.user_id == user.id:
                    res_env = e
                    break
            if not res_env:
                raise HTTPException(status_code=404, detail="Environment not found")
            environment = res_env
        return await fill_env_data(environment, session)

    @app.get("/env/list", response_model=list[dm.ControlEnvironmentInfo])
    async def get_environments(session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        environments = await session.exec(select(ControlEnvironment)
                                        .where(ControlEnvironment.user_id == user.id))
        return await fill_env_data(environments.all(), session)


    @app.get("/env/list_public", response_model=list[dm.ControlEnvironmentInfo])
    async def get_public_environments(session: Session = Depends(get_session)):
        environments = await session.exec(select(ControlEnvironment).where(ControlEnvironment.is_public == True))
        return await fill_env_data(environments.all(), session)

    @app.post("/env/add")
    async def add_environment(env_file: UploadFile = Form(...),
                            override_existing: bool = Form(False),
                            is_public: bool = Form(False),
                            session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        # Extract file content
        file_content = await env_file.read()

        # check file size
        if check_file_size(file_content, max_size_mb=50):
            raise HTTPException(status_code=400, detail="File size exceeds the limit of 50MB")

        if not check_file_type(env_file.content_type):
            raise HTTPException(status_code=400, detail="Invalid file type")

        # extract zip file content
        path = extract_content(file_content, os.path.join(app.state.appdata_dir, 'environments'))
        try:
            info = get_environment_info(path)
        except Exception as e:
            shutil.rmtree(path)
            raise HTTPException(status_code=400, detail=str(e))


        env_name = info.get('Name', 'Unnamed Environment')
        env = ControlEnvironment(id=info.get('Id', None),
                                name=env_name,
                                user_id=user.id,
                                user=user,
                                path=get_environment_path(path),
                                is_public=is_public,)

        if override_existing:
            existing = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == info['Name'],
                ControlEnvironment.user_id == user.id
            ))
            existing = existing.first()
            if existing:
                if existing.path and os.path.isdir(existing.path):
                    shutil.rmtree(existing.path)
                await session.delete(existing)
                # await session.commit()
        else:
            existing = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == info['Name'],
                ControlEnvironment.user_id == user.id
            ))
            if existing.first():
                shutil.rmtree(path)
                raise HTTPException(status_code=400, detail="Environment with this name already exists for the user")
        session.add(env)
        await session.commit()
        return {"msg": "Environment added"}


    # remove environment
    @app.get("/env/remove")
    async def remove_environment(env: str = Query(...),
                                session: Session = Depends(get_session),
                                user = Depends(get_current_user)):
        environment = await session.get(ControlEnvironment, env)
        if not environment or environment.user_id != user.id:
            environment = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == env,
                ControlEnvironment.user_id == user.id
            ))
            environment = environment.first()
            if not environment:
                raise HTTPException(status_code=404, detail="Environment not found")

        # delete environment
        if environment.path and os.path.isdir(environment.path):
            handle_delete(environment.path)


        await session.delete(environment)
        await session.commit()
        return {"msg": "Environment deleted"}

    @app.get('/env/download')
    async def download_env(env: str = Query(...),
                           session: Session = Depends(get_session),
                           user = Depends(get_current_user)):
        environment = await session.get(ControlEnvironment, env)
        if not environment or environment.user_id != user.id:
            environment = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == env,
                ControlEnvironment.user_id == user.id
            ))
            environment = environment.first()
            if not environment:
                raise HTTPException(status_code=404, detail="Environment not found")

        # delete environment
        if environment.path and os.path.isdir(environment.path):
            content = zip_content(environment.path)
        headers = {
            "X-Filename": environment.name
        }
        return Response(content=content, media_type="application/octet-stream", headers=headers)


    @app.get("/env/get_categories")
    async def get_categories(session: Session = Depends(get_session)):
        categories = await session.exec(select(EnvironmentCategory))
        return categories.all()

    @app.get("/env/create_category")
    async def create_category(category: str = Query(...),
                            session: Session = Depends(get_session),
                            user = Depends(require_admin)):
        existing = await session.exec(select(EnvironmentCategory).where(
            EnvironmentCategory.name == category
        ))
        existing = existing.first()
        if existing:
            raise HTTPException(status_code=400, detail="Category with this name already exists")

        category = EnvironmentCategory(name=category)
        session.add(category)
        await session.commit()
        return {"msg": "Category created"}

    @app.get("/env/remove_category")
    async def remove_category(category: str = Query(...),
                            session: Session = Depends(get_session),
                            user = Depends(require_admin)):
        cat = await session.exec(select(EnvironmentCategory).where(
            EnvironmentCategory.name == category
        ))
        cat = cat.first()
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        await session.delete(cat)
        await session.commit()
        return {"msg": "Category deleted"}


    @app.get("/env/make_public")
    async def make_env_public(env: str = Query(...),
                            session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        environment = await session.get(ControlEnvironment, env)
        if not environment or environment.user_id != user.id:
            environment = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == env,
                ControlEnvironment.user_id == user.id
            ))
            environment = environment.first()
            if not environment:
                raise HTTPException(status_code=404, detail="Environment not found")
        environment.is_public = True
        await session.commit()
        return {"msg": "Environment is now public"}

    @app.get("/env/make_private")
    async def make_env_private(env: str = Query(...),
                            session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        environment = await session.get(ControlEnvironment, env)
        if not environment or environment.user_id != user.id:
            environment = await session.exec(select(ControlEnvironment).where(
                ControlEnvironment.name == env,
                ControlEnvironment.user_id == user.id
            ))
            environment = environment.first()
            if not environment:
                raise HTTPException(status_code=404, detail="Environment not found")
        environment.is_public = False
        await session.commit()
        return {"msg": "Environment is now private"}


def get_environment_path(extracted_path: str) -> str:
    def check_env_folder(path: str) -> bool:
        ls = [f for f in os.listdir(path) if f.endswith('.cse')]
        if len(ls) == 0:
            return (False, "")
        if len(ls) > 1:
            raise HTTPException(status_code=400, detail="Multiple .cse folders found in the environment")
        return (True, ls[0].split('.')[0])

    [ok, env_name] = check_env_folder(extracted_path)
    if not ok:
        f_name = os.listdir(os.path.join(extracted_path))
        extracted_path = os.path.join(extracted_path, f_name[0])
        [ok, env_name] = check_env_folder(extracted_path)
        if not ok:
            raise HTTPException(status_code=400, detail="package.json not found in the environment")
    return extracted_path

def get_environment_info(extracted_path: str) -> dict:
    import json
    try:
        path = get_environment_path(extracted_path)
        with open(os.path.join(path, "config.json"), 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=400, detail="package.json not found in the environment")


async def fill_env_data(data, session: Session):
    if len(data) == 0:
        return data
    if not isinstance(data, list):
        data = [data]
    dtos = []
    for d in data:
        dto = dm.ControlEnvironmentInfo.model_validate(d)
        user = await session.get(User, d.user_id)
        dto.author_username = user.username
        dto.author_email = user.email
        dtos.append(dto)
    return dtos

