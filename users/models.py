from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Custom user model.

    Defined at the start of the project so fields (phone, signature, etc.)
    can be added later without a painful migration.
    """

    def __str__(self):
        return self.get_full_name() or self.username
