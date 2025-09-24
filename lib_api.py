from fastapi import FastAPI, Depends, HTTPException, UploadFile, Form, Query, Response
from sqlmodel import Session, select
from sqlalchemy.orm import selectinload
from db import get_session
from users import get_current_user
from db_model import Library, Component
import dto_model as dm
import os, shutil
from csb_common import get_library_plugins, get_plugin_name, get_plugin_type
from api_utils import (check_file_size, extract_content,
                       check_file_type, extract_content, handle_delete, zip_content)


def setup_lib_api(app: FastAPI):

    @app.get("/lib/get", response_model=dm.LibraryInfo)
    async def get_library(lib: str, session: Session = Depends(get_session), user = Depends(get_current_user)):
        library = await session.get(Library, lib)
        if not library:
            library = await session.exec(select(Library)
                                         .options(selectinload(Library.components))
                                         .where(Library.name == lib))
            res_library = None
            for l in library.all():
                if l.is_public or l.user_id == user.id:
                    res_library = l
                    break
            if not res_library:
                raise HTTPException(status_code=404, detail="Library not found")
            library = res_library
        return library

    @app.get("/lib/list", response_model=list[dm.LibraryInfo])
    async def get_libraries(session: Session = Depends(get_session), user = Depends(get_current_user)):
        libraries = await session.exec(select(Library)
                                       .options(selectinload(Library.components))
                                       .where(Library.user_id == user.id))
        return libraries.all()

    @app.get("/lib/list_public", response_model=list[dm.LibraryInfo])
    async def get_public_libraries(session: Session = Depends(get_session)):
        libraries = await session.exec(select(Library)
                                       .options(selectinload(Library.components))
                                       .where(Library.is_public == True))
        return libraries.all()

    @app.post("/lib/add")
    async def add_library(override_existing: bool = Form(False),
                        lib_file: UploadFile = Form(...),
                        is_public: bool = Form(False),
                        session: Session = Depends(get_session),
                        user = Depends(get_current_user)):
        # Extract file content
        file_content = await lib_file.read()

        if check_file_size(file_content, max_size_mb=50):
            raise HTTPException(status_code=400, detail="File size exceeds the limit of 50MB")

        if not check_file_type(lib_file.content_type):
            raise HTTPException(status_code=400, detail="Invalid file type")

        # extract zip file content
        # Use appropriate library to extract zip content
        path = extract_content(file_content, os.path.join(app.state.appdata_dir, 'libraries'))
        try:
            info = get_library_info(path)
        except Exception as e:
            shutil.rmtree(path)
            raise HTTPException(status_code=400, detail=str(e))

        if not override_existing:
            existing = await session.exec(select(Library).where(
                Library.name == info["Name"],
                Library.user_id == user.id
            ))
            if existing.first():
                shutil.rmtree(path)
                raise HTTPException(status_code=400, detail="Library with this name already exists for the user")
        else:
            existing = await session.exec(select(Library).where(
                Library.name == info["Name"],
                Library.user_id == user.id
            ))
            existing = existing.first()
            if existing:
                if existing.path and os.path.isdir(existing.path):
                    shutil.rmtree(existing.path)
                await session.delete(existing)

        # Create Library instance and save to DB
        lib_path = get_library_path(path)
        library = Library(user_id=user.id, user=user, name=info.get('Name', 'Unnamed Library'),
                        path=lib_path, is_public=is_public, description=info.get('Description', ''))

        try:
            plugins = get_library_plugins(lib_path)
        except Exception as e:
            shutil.rmtree(path)
            raise HTTPException(status_code=400, detail="Error reading plugins.json: " + str(e))

        # if plugins dict is empty, or plugins key is missing or empty, raise error
        if not plugins or 'plugins' not in plugins or len(plugins['plugins']) == 0:
            shutil.rmtree(path)
            raise HTTPException(status_code=400, detail="No plugins found in the library")

        for p in plugins["plugins"]:
            c = Component(name=get_plugin_name(p["path"]),
                            user=user,
                            user_id=user.id,
                            lib_id=library.id,
                            library=library,
                            is_public=library.is_public,
                            implementation=get_plugin_type(p["path"])
                            )
            session.add(c)

        session.add(library)
        await session.commit()
        await session.refresh(library)
        return {"msg": "Library added"}

    @app.get("/lib/get_components")
    async def get_library_components(lib: str = Query(...),
                                       session: Session = Depends(get_session),
                                       user = Depends(get_current_user)):
        library = await session.get(Library, lib)
        if not library or library.user_id != user.id:
            library = await session.exec(select(Library).where(
                Library.name == lib,
            ))
            res_library = None
            for l in library.all():
                if l.is_public or l.user_id == user.id:
                    res_library = l
                    break
            if not res_library:
                raise HTTPException(status_code=404, detail="Library not found")

        components = await session.exec(select(Component).where(
            Component.lib_id == library.id
        ))
        return {"components": components}

    @app.get("/lib/remove")
    async def remove_library(lib: str = Query(...),
                                session: Session = Depends(get_session),
                                user = Depends(get_current_user)):
        library = await session.get(Library, lib)
        if not library:
            library = await session.exec(select(Library).where(
                Library.name == lib,
                Library.user_id == user.id
            ))
            library = library.first()
            if not library:
                raise HTTPException(status_code=404, detail="Library not found")
        # delete library
        if library.path and os.path.isdir(library.path):
            handle_delete(library.path)
        await session.delete(library)
        await session.commit()
        return {"msg": "Library deleted"}

    @app.get('/lib/download')
    async def download_lib(lib: str = Query(...),
                           session: Session = Depends(get_session),
                           user = Depends(get_current_user)):
        library = await session.get(Library, lib)
        if not library or library.user_id != user.id:
            library = await session.exec(select(Library).where(
                Library.name == lib,
                Library.user_id == user.id
            ))
            library = library.first()
            if not library:
                raise HTTPException(status_code=404, detail="Library not found")

        # delete environment
        if library.path and os.path.isdir(library.path):
            content = zip_content(library.path)
        headers = {
            "X-Filename": library.name
        }
        return Response(content=content, media_type="application/octet-stream", headers=headers)

    @app.get('/lib/make_public')
    async def make_lib_public(lib: str = Query(...),
                            session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        library = await session.get(Library, lib)
        if not library or library.user_id != user.id:
            library = await session.exec(select(Library).where(
                Library.name == lib,
                Library.user_id == user.id
            ))
            library = library.first()
            if not library:
                raise HTTPException(status_code=404, detail="Library not found")
        library.is_public = True
        session.add(library)
        await session.commit()
        return {"msg": "Library made public"}

    @app.get('/lib/make_private')
    async def make_lib_private(lib: str = Query(...),
                            session: Session = Depends(get_session),
                            user = Depends(get_current_user)):
        library = await session.get(Library, lib)
        if not library or library.user_id != user.id:
            library = await session.exec(select(Library).where(
                Library.name == lib,
                Library.user_id == user.id
            ))
            library = library.first()
            if not library:
                raise HTTPException(status_code=404, detail="Library not found")
        library.is_public = False
        session.add(library)
        await session.commit()
        return {"msg": "Library made private"}

    def get_library_path(extracted_path: str) -> str:
        def check_lib_folder(path: str) -> bool:
            ls = [f for f in os.listdir(path) if f == 'package.json']
            if len(ls) == 0:
                return False
            if len(ls) > 1:
                raise HTTPException(status_code=400, detail="Multiple .cse folders found in the environment")
            return True

        ok = check_lib_folder(extracted_path)
        if not ok:
            f_name = os.listdir(os.path.join(extracted_path))
            extracted_path = os.path.join(extracted_path, f_name[0])
            ok = check_lib_folder(extracted_path)
            if not ok:
                raise HTTPException(status_code=400, detail="package.json not found in the environment")
        return extracted_path



    def get_library_info(extracted_path: str) -> dict:
        import json
        try:
            path = get_library_path(extracted_path)
            with open(os.path.join(path, "package.json"), 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            raise HTTPException(status_code=400, detail="package.json not found in the library")