"""Rate limiting for privileged integration operations."""
from __future__ import annotations

from rest_framework.throttling import SimpleRateThrottle


class IntegrationCommandThrottle(SimpleRateThrottle):
    scope = "integration_commands"

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated):
            return None
        return self.cache_format % {"scope": self.scope, "ident": user.pk}
