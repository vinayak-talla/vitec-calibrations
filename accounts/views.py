from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.timezone import now

# Every other page requires login via LoginRequiredMiddleware (see settings/base.py),
# so these two views opt out with @login_not_required.


def _render_login(request, status=200):
    return render(request, 'login.html', {'timestamp': now().timestamp()}, status=status)


def _safe_next_url(request):
    """The page the user was sent here from, if it is on this site."""
    next_url = request.GET.get('next', '')
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()},
                                       require_https=request.is_secure()):
        return next_url
    return None


@login_not_required
def login_user(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        # Passing request lets django-axes count failed attempts and lock out the username.
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect(_safe_next_url(request) or 'home')
        messages.error(request, "Username and/or password is invalid. Try again.")

    elif request.GET.get('next') and not request.user.is_authenticated:
        messages.warning(request, 'Restricted Access. You must login before accessing Vitec Admin.')

    return _render_login(request)


@login_not_required
def logout_user(request):
    logout(request)
    messages.success(request, "You have successfully logged out.")
    return redirect('login')


def lockout(request, response=None, credentials=None, *args, **kwargs):
    """django-axes calls this instead of logging in once a username is locked out."""
    minutes = int(settings.AXES_COOLOFF_TIME.total_seconds() // 60)
    messages.error(request, f"Too many failed login attempts. Try again in {minutes} minutes.")
    return _render_login(request, status=429)
