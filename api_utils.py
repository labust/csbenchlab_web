import dataclasses
import os, io
import shutil
import zipfile

USE_RECYCLE_BIN = False

def class_fields(dataclas):
    return {f.metadata for f in dataclasses.fields(dataclas) if f.metadata.get('include', False)}


def extract_content(zip_bytes: bytes, extract_to: str):
    random_name = f"extracted_{os.urandom(8).hex()}"
    while os.path.isdir(os.path.join(extract_to, random_name)):
        random_name = f"extracted_{os.urandom(8).hex()}"
    path = os.path.join(extract_to, random_name)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zip_ref:
        zip_ref.extractall(path)
    return path

def check_file_type(content_type: str) -> bool:
    allowed_types = ["application/zip", "application/x-zip-compressed",
                     "multipart/x-zip", "application/octet-stream"]
    return content_type in allowed_types

def check_file_size(file_bytes: bytes, max_size_mb: int) -> bool:
    size_mb = len(file_bytes) / (1024 * 1024)
    return size_mb > max_size_mb


def handle_delete(path: str):
    if USE_RECYCLE_BIN:
        try:
            import send2trash
            send2trash.send2trash(path)
        except ImportError:
            shutil.rmtree(path)
    else:
        shutil.rmtree(path)


def zip_content(path: str):
    return create_zip_in_memory(path)




def create_zip_in_memory(folder_path):
    # Create in-memory bytes buffer
    memory_file = io.BytesIO()
    # Create a ZipFile object with the memory buffer
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Walk the directory tree
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                # Full file path
                file_path = os.path.join(root, file)
                # Write the file to the zip archive,
                # arcname removes the folder_path part for relative paths in zip
                zf.write(file_path, arcname=os.path.relpath(file_path, folder_path))

    # Move the cursor of BytesIO to the beginning
    memory_file.seek(0)

    return memory_file.getvalue()