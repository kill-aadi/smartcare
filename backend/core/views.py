from django.shortcuts import redirect, render


def landing(request):
    """Public front page. Logged-in staff go straight to their dashboard."""
    if request.user.is_authenticated:
        return redirect("dashboards:root")
    return render(request, "landing.html")
