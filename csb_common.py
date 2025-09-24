import os
import json5


def get_library_plugins(path):
    import json5
    plugin_file = os.path.join(path, 'plugins.json')
    if not os.path.exists(plugin_file):
        return {}
    with open(plugin_file, 'r') as f:
        return json5.load(f)


def get_plugin_name(file_path):
    base = os.path.basename(file_path)
    name, ext = os.path.splitext(base)
    return name

def get_plugin_type(file_path):
    base = os.path.basename(file_path)
    name, ext = os.path.splitext(base)
    if ext == '.m':
        return 'm'
    elif ext == '.py':
        return 'py'
    elif ext == '.slx':
        return 'slx'
    else:
        return ''