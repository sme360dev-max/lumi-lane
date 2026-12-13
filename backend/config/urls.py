from django.contrib import admin
from django.http import HttpResponsePermanentRedirect
from django.templatetags.static import static
from django.urls import path
from django.views.generic import RedirectView

from bookings.views import booking_create, health
from content.views import content_all, content_photo, loyalty_detail, news_cover, news_list
from menu.views import menu_list
from accounts import views as accounts
from loyalty.views import card as club_card, register
from orders.views import order_create

admin.site.site_header = "Lumi Lane"
admin.site.site_title = "Lumi Lane Admin"
admin.site.index_title = "Operations"
admin.site.index_template = "admin/index.html"



def favicon(request):
    """Browsers ask for /favicon.ico on every page, including the JSON API."""
    return HttpResponsePermanentRedirect(static("admin_ui/img/favicon.ico"))


urlpatterns = [
    path("", RedirectView.as_view(url="/admin/", permanent=False), name="home"),
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/bookings/", booking_create, name="booking-create"),
    path("api/menu/", menu_list, name="menu-list"),
    path("api/content/", content_all, name="content-all"),
    path("api/content/photos/<slug:digest>/", content_photo, name="content-photo"),
    path("api/news/", news_list, name="news-list"),
    path("api/news/<slug:slug>/cover/", news_cover, name="news-cover"),
    path("api/loyalty/", loyalty_detail, name="loyalty-detail"),
    path("api/loyalty/register/", register, name="loyalty-register"),
    path("api/loyalty/card/", club_card, name="loyalty-card"),
    path("api/account/register/", accounts.register, name="account-register"),
    path("api/account/login/", accounts.login, name="account-login"),
    path("api/account/logout/", accounts.logout, name="account-logout"),
    path("api/account/me/", accounts.me, name="account-me"),
    path("api/orders/", order_create, name="order-create"),
    path("favicon.ico", favicon),
]
