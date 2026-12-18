from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import _load_active_user


def current_user(request, db):

    return _load_active_user(authenticate(request), db)
