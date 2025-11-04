from api.main import app
from fastapi.openapi.utils import get_openapi

schema = get_openapi(title='x', version='1', routes=app.routes)
for path, methods in schema['paths'].items():
    for method, op in methods.items():
        m = method.upper()
        if m == 'GET':
            params = [p.get('name') for p in op.get('parameters', [])]
            print(f'GET   {path}    params={params}')
        elif m == 'POST':
            print(f'POST  {path}')
