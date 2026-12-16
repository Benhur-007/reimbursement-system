from django.contrib.auth.views import LogoutView
from django.urls import path

from accounts import views
from ledger import finance, member
from ledger.analysis import suggest
from ledger.payments import payment, payments
from ledger.reports import reports
from ledger.views import download, receipts

from .views import asset, home

urlpatterns = [
    path("finance/reports/", reports, name="reports"),
    path("finance/reports.csv", reports, {"download": True}, name="report-csv"),
    path("finance/requests/<int:pk>/suggest/", suggest, name="suggest"),
    path("finance/payments/", payments, name="payments"),
    path("finance/payments/<int:pk>/", payment, name="payment"),
    path("finance/", finance.queue, name="queue"),
    path("finance/requests/<int:pk>/", finance.verification, name="verification"),
    path("finance/log/", finance.log, name="log"),
    path("finance/budgets/", finance.budgets, name="budgets"),
    path("finance/budgets/<str:kind>/", finance.catalog, name="catalog"),
    path("finance/budgets/<str:kind>/<int:pk>/", finance.catalog, name="edit-catalog"),
    path("assets/portal.css", asset, {"filename": "portal.css"}, name="portal-css"),
    path("assets/portal.js", asset, {"filename": "portal.js"}, name="portal-js"),
    path("receipts/", receipts, name="receipts"),
    path("receipts/images/<int:image_pk>/", download, name="download-image"),
    path("receipts/<int:pk>/", download, name="download"),
    path("", home, name="home"),
    path("login/", views.SignIn.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("account/", member.account, name="account"),
    path("purchases/new/", member.purchase, name="purchase"),
    path("purchases/<int:pk>/", member.tracking, name="tracking"),
    path("purchases/<int:pk>/correct/", member.purchase, name="correction"),
    path("roles/", views.manage_roles, name="roles"),
]
