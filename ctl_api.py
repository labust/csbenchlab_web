from fastapi import FastAPI, Depends, HTTPException, UploadFile, Form, Query
from sqlmodel import Session, select
from db import get_session
from users import get_current_user
from db_model import ControlEnvironment, ComponentInstance
import os, shutil
from api_utils import (check_file_size,
                       check_file_type, extract_content, handle_delete)

def setup_ctl_api(app: FastAPI):


    @app.get("/controllers")
    async def get_controllers(session: Session = Depends(get_session)):
        controllers = await session.exec(select(ComponentInstance))
        return controllers.all()

    @app.post("/add_controller_to_env")
    async def add_controller_to_env(env_name = Form(...),
                                    override_existing = Form(False),
                                    controller_file: UploadFile = Form(...),
                                    session: Session = Depends(get_session),
                                    user = Depends(get_current_user)):
        # Extract file content
        file_content = await controller_file.read()

        if check_file_size(file_content, max_size_mb=50):
            raise HTTPException(status_code=400, detail="File size exceeds the limit of 50MB")

        if not check_file_type(controller_file.content_type):
            raise HTTPException(status_code=400, detail="Invalid file type")


        # extract zip file content
        # Use appropriate library to extract zip content
        path = extract_content(file_content, os.path.join(app.state.appdata_dir, 'components'))

        try:
            info = get_controller_info(path)
        except Exception as e:
            shutil.rmtree(path)
            raise HTTPException(status_code=400, detail=str(e))


        environment = await session.exec(select(ControlEnvironment).where(
            ControlEnvironment.name == env_name,
            ControlEnvironment.user_id == user.id
        ))
        environment = environment.first()
        if not environment:
            raise HTTPException(status_code=404, detail="Environment not found")

        if not override_existing:
            existing = await session.exec(select(ComponentInstance).where(
                ComponentInstance.name == info.get('Name', 'Unnamed Controller'),
                ComponentInstance.environment_id == environment.id
            ))
            if existing.first():
                shutil.rmtree(path)
                raise HTTPException(status_code=400, detail="Controller with this name already exists in the environment")
        else:
            existing = await session.exec(select(ComponentInstance).where(
                ComponentInstance.name == info.get('Name', 'Unnamed Controller'),
                ComponentInstance.environment_id == environment.id
            ))
            existing = existing.first()
            if existing:
                if existing.path and os.path.isdir(existing.path):
                    shutil.rmtree(existing.path)
                await session.delete(existing)
                await session.commit()

        controller = ComponentInstance(name=info.get('Name', 'Unnamed Controller'),
                                environment=environment,
                                path=get_controller_path(path)
                                )

        session.add(controller)
        await session.commit()
        await session.refresh(controller)
        return controller

    @app.get("/remove_controller")
    async def remove_controller(ctl_name_or_id: str = Query(...) ,
                                session: Session = Depends(get_session),
                                user = Depends(get_current_user)):
        controller = await session.get(ComponentInstance, ctl_name_or_id)
        if not controller:
            controller = await session.exec(select(ComponentInstance).where(
                ComponentInstance.name == ctl_name_or_id,
                ComponentInstance.environment.has(ControlEnvironment.user_id == user.id)
            ))
            controller = controller.first()
            if not controller:
                raise HTTPException(status_code=404, detail="Controller not found")
        environment = await session.get(ControlEnvironment, controller.environment_id)
        if not environment or environment.user_id != user.id:
            raise HTTPException(status_code=404, detail="Controller not found")
        # delete controller
        if controller.path and os.path.isdir(controller.path):
            handle_delete(controller.path)

        await session.delete(controller)
        await session.commit()
        return {"msg": "Controller deleted"}


def get_controller_info(extracted_path: str) -> dict:
    import json
    try:
        ctl_path = get_controller_path(extracted_path)
        name = os.listdir(os.path.join(ctl_path, 'parts', 'controllers'))
        if len(name) != 1:
            raise HTTPException(status_code=400, detail="Invalid controller structure")
        name = name[0]
        with open(os.path.join(ctl_path, 'parts', 'controllers', name), 'r') as f:
            info = json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=400, detail="package.json not found in the library")


def get_controller_path(extracted_path: str) -> str:
    f_name = os.listdir(os.path.join(extracted_path))
    if "parts" not in f_name:
        extracted_path = os.path.join(extracted_path, f_name[0])
        f_name = os.listdir(os.path.join(extracted_path))
        if "parts" not in f_name:
            raise HTTPException(status_code=400, detail="Invalid controller structure")
    return extracted_path
