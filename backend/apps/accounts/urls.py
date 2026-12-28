"""مسارات الحسابات تحت /api/v1/accounts/."""

from django.urls import path

from .views import (
    AddressDetailView,
    AddressListCreateView,
    AdminUsersView,
    AssignRevokeRoleView,
    ChangePasswordView,
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    RegisterView,
    RolesListView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="accounts-register"),
    path("login/", LoginView.as_view(), name="accounts-login"),
    path("refresh/", RefreshView.as_view(), name="accounts-refresh"),
    path("logout/", LogoutView.as_view(), name="accounts-logout"),
    path("me/", MeView.as_view(), name="accounts-me"),
    path("change-password/", ChangePasswordView.as_view(), name="accounts-change-password"),
    path("addresses/", AddressListCreateView.as_view(), name="accounts-addresses"),
    path("addresses/<int:pk>/", AddressDetailView.as_view(), name="accounts-address-detail"),
    path("roles/", RolesListView.as_view(), name="accounts-roles"),
    path("admin/users/", AdminUsersView.as_view(), name="accounts-admin-users"),
    path("admin/users/<int:user_id>/roles/", AssignRevokeRoleView.as_view(), name="accounts-assign-role"),
]
