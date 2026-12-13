from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Project user model.

    Defined before the first migration so fields (e.g. product-family scoping,
    SSO subject id) can be added later without swapping AUTH_USER_MODEL.
    Roles (Admin, Monitor Owner, Analyst, Stakeholder) are modelled as Groups.
    """
