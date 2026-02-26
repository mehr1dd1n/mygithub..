from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.conf import settings
import datetime


class ExpiringTokenAuthentication(TokenAuthentication):
    """Muddati cheklangan token"""

    def authenticate_credentials(self, key):
        model = self.get_model()
        try:
            token = model.objects.select_related('user').get(key=key)
        except model.DoesNotExist:
            raise AuthenticationFailed('Invalid token')

        if not token.user.is_active:
            raise AuthenticationFailed('User inactive or deleted')

        # Token muddatini tekshirish
        time_elapsed = datetime.datetime.now(datetime.timezone.utc) - token.created
        if time_elapsed > datetime.timedelta(seconds=settings.TOKEN_EXPIRED_AFTER_SECONDS):
            raise AuthenticationFailed('Token has expired')

        return (token.user, token)