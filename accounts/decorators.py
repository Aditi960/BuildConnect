from functools import wraps
from django.shortcuts import render
from django.contrib.auth.decorators import login_required


def role_required(*roles):
    """Decorator that checks the user is authenticated and has one of the given roles."""
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped_view(request, *args, **kwargs):
            if request.user.role in roles:
                return view_func(request, *args, **kwargs)
            return render(request, '403.html', status=403)
        return _wrapped_view
    return decorator


def seller_required(view_func):
    return role_required('SELLER')(view_func)


def customer_required(view_func):
    return role_required('CUSTOMER')(view_func)


def admin_required(view_func):
    return role_required('ADMIN')(view_func)
