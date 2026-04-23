"""Analytics middleware — tracks page views and UTM params."""


class AnalyticsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Only track GET requests on HTML pages
        if (request.method == 'GET'
                and response.status_code == 200
                and not request.path.startswith(('/admin/', '/api/', '/static/', '/media/'))
                and 'text/html' in response.get('Content-Type', '')):
            try:
                self._track_pageview(request)
            except Exception:
                pass  # Never break the request

        return response

    def _track_pageview(self, request):
        from .models import PageView
        import threading

        # Extract event from URL
        event = None
        if '/events/' in request.path:
            slug = request.path.split('/events/')[-1].strip('/')
            if slug:
                try:
                    from events.models import Event
                    event = Event.objects.get(slug=slug)
                except Exception:
                    pass

        # Track in background thread to not slow the response
        def _save():
            PageView.objects.create(
                path=request.path,
                event=event,
                user=request.user if request.user.is_authenticated else None,
                session_key=request.session.session_key or '',
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
                referrer=request.META.get('HTTP_REFERER', '')[:200],
                utm_source=request.GET.get('utm_source', '')[:100],
                utm_medium=request.GET.get('utm_medium', '')[:100],
                utm_campaign=request.GET.get('utm_campaign', '')[:100],
            )

        threading.Thread(target=_save, daemon=True).start()
